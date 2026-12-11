"""Deterministic reader for a calibrated, flat 2D chessboard.

Learns sprites from a verified starting position. It has no network, keyboard,
browser DOM, or language-model dependency. Uncertain tiles are rejected.
"""
from dataclasses import dataclass
from statistics import median

import chess
from PIL import Image, ImageChops, ImageDraw, ImageStat

from .vision import VisionError


@dataclass(frozen=True)
class TileFeature:
    mask: Image.Image
    foreground: Image.Image
    coverage: float
    background: tuple[int, int, int]


def tile_feature(tile: Image.Image) -> TileFeature:
    tile = tile.convert('RGB').resize((64, 64), Image.Resampling.LANCZOS).crop((7, 7, 57, 57))
    width, height = tile.size
    corners = [tile.getpixel((x, y)) for x in (0, 1, width - 2, width - 1)
               for y in (0, 1, height - 2, height - 1)]
    background = tuple(round(median(pixel[channel] for pixel in corners)) for channel in range(3))
    channels = ImageChops.difference(tile, Image.new('RGB', tile.size, background)).split()
    maximum = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    surface = maximum.point(lambda value: 255 if value > 28 else 0)
    mask = surface.copy()
    draw = ImageDraw.Draw(mask)
    # Coordinate labels usually occupy corners. Do not learn them as pieces.
    for x in (0, width - 7):
        for y in (0, height - 7):
            draw.rectangle((x, y, x + 6, y + 6), fill=0)
    # A light piece can resemble a light square internally. Fill its enclosed
    # outline so the silhouette remains useful on both square colors.
    for corner in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        if mask.getpixel(corner) == 0:
            ImageDraw.floodfill(mask, corner, 128)
    mask = mask.point(lambda value: 0 if value == 128 else 255)
    # Outline-only white sprites have transparent interiors. Give those filled
    # interiors a neutral light value instead of learning the square color.
    normalized = Image.composite(tile, Image.new('RGB', tile.size, '#eeeeee'), surface)
    return TileFeature(mask, Image.composite(normalized, Image.new('RGB', tile.size), mask),
                       ImageStat.Stat(mask).mean[0] / 255, background)


def distance(left: TileFeature, right: TileFeature) -> float:
    shape = ImageStat.Stat(ImageChops.difference(left.mask, right.mask)).mean[0] / 255
    color = sum(ImageStat.Stat(ImageChops.difference(left.foreground, right.foreground)).mean) / 765
    color /= max(left.coverage, right.coverage, 0.05)
    return shape * 0.75 + color * 0.25


class BoardReader:
    def __init__(self, white_bottom: bool = True, max_error: float = 0.085, margin: float = 0.008):
        self.white_bottom = white_bottom
        self.max_error = max_error
        self.margin = margin
        self.templates = {}
        self.size = None
        self.backgrounds = set()

    def tiles(self, image):
        width, height = image.size
        for row in range(8):
            for col in range(8):
                file = col if self.white_bottom else 7 - col
                rank = 7 - row if self.white_bottom else row
                bounds = (round(col * width / 8), round(row * height / 8),
                          round((col + 1) * width / 8), round((row + 1) * height / 8))
                yield chess.square(file, rank), tile_feature(image.crop(bounds))

    def fit(self, image: Image.Image, known: chess.Board | None = None):
        known = known if known is not None else chess.Board()
        width, height = image.size
        if min(width, height) < 192 or abs(width / height - 1) > 0.035:
            raise VisionError('Select the exact square 2D board, at least 192×192 pixels, without outer margins.')
        self.size = image.size
        self.templates = {}
        self.backgrounds = set()
        seen = {}
        for square, feature in self.tiles(image):
            self.backgrounds.add(feature.background)
            piece = known.piece_at(square)
            label = piece.symbol() if piece else '.'
            signature = feature.mask.tobytes() + feature.foreground.tobytes()
            if signature not in seen.setdefault(label, set()):
                self.templates.setdefault(label, []).append(feature)
                seen[label].add(signature)
        if set(self.templates) != set('PNBRQKpnbrqk.'):
            raise VisionError('Calibration needs both colors of every piece type plus empty squares. Use the starting position.')
        if self.read(image) != known.board_fen():
            raise VisionError('Calibration could not uniquely recognize the known position. Check board edges and orientation.')
        return self

    def read(self, image: Image.Image) -> str:
        if self.size is None or not self.templates:
            raise VisionError('Calibrate the 2D board first.')
        if image.size != self.size:
            raise VisionError('The board/window size changed. Recalibrate after resizing or changing browser zoom.')
        board = chess.Board.empty()
        unfamiliar_backgrounds = 0
        for square, feature in self.tiles(image):
            if not any(max(abs(a - b) for a, b in zip(feature.background, background)) <= 35
                       for background in self.backgrounds):
                unfamiliar_backgrounds += 1
                if unfamiliar_backgrounds > 8:
                    raise VisionError('Board theme changed or an overlay covers the board. Clear it or recalibrate.')
            if feature.coverage == 0:
                continue
            ranked = sorted((min(distance(feature, template) for template in templates), label)
                            for label, templates in self.templates.items())
            (best, label), (second, _) = ranked[:2]
            if best > self.max_error or second - best < self.margin:
                raise VisionError(f'Unclear square {chess.square_name(square)}. Wait for animations, remove overlays, or recalibrate.')
            if label != '.':
                board.set_piece_at(square, chess.Piece.from_symbol(label))
        if len(board.pieces(chess.KING, chess.WHITE)) != 1 or len(board.pieces(chess.KING, chess.BLACK)) != 1:
            raise VisionError('Board reading does not contain both kings. Wait for a clear board.')
        return board.board_fen()
