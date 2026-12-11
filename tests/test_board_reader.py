import random
import time
import unittest

import chess
from PIL import Image, ImageDraw, ImageFont

from sparring.board_reader import BoardReader
from sparring.vision import VisionError


def board_image(board, white_bottom=True, highlights=(), size=512):
    image = Image.new('RGB', (size, size))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype('C:/Windows/Fonts/seguisym.ttf', round(size / 8 * 0.8))
    except OSError:
        font = ImageFont.truetype('DejaVuSans.ttf', round(size / 8 * 0.8))
    cell = size / 8
    for row in range(8):
        for col in range(8):
            file, rank = (col, 7 - row) if white_bottom else (7 - col, row)
            square = chess.square(file, rank)
            x, y = round(col * cell), round(row * cell)
            color = '#e8dfcc' if (row + col) % 2 == 0 else '#779181'
            if square in highlights:
                color = '#e8ce61'
            draw.rectangle((x, y, round((col + 1) * cell), round((row + 1) * cell)), fill=color)
            piece = board.piece_at(square)
            if piece:
                draw.text((x + cell / 2, y + cell / 2), piece.unicode_symbol(), font=font,
                          anchor='mm', fill='#111111')
    return image


class CalibratedBoardTests(unittest.TestCase):
    def test_start_and_both_orientations(self):
        for orientation in (True, False):
            board = chess.Board()
            reader = BoardReader(orientation).fit(board_image(board, orientation))
            board.push_uci('e2e4')
            board.push_uci('c7c5')
            self.assertEqual(reader.read(board_image(board, orientation)), board.board_fen())

    def test_full_game_frames_with_captures_and_square_highlights(self):
        board = chess.Board()
        reader = BoardReader().fit(board_image(board))
        rng = random.Random(24)
        for _ in range(50):
            if board.is_game_over():
                break
            move = rng.choice(list(board.legal_moves))
            board.push(move)
            frame = board_image(board, highlights=(move.from_square, move.to_square))
            self.assertEqual(reader.read(frame), board.board_fen())

    def test_promotions_and_castling_piece_shapes(self):
        reader = BoardReader().fit(board_image(chess.Board()))
        for fen in ('r3k2r/8/8/8/8/8/8/R4RK1 b kq - 1 1',
                    '4N2k/8/8/8/8/8/8/K7 b - - 0 1'):
            board = chess.Board(fen)
            self.assertEqual(reader.read(board_image(board)), board.board_fen())

    def test_resize_and_obstruction_are_rejected(self):
        image = board_image(chess.Board())
        reader = BoardReader().fit(image)
        with self.assertRaises(VisionError):
            reader.read(image.resize((480, 480)))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 256, 256), fill='#202020')
        with self.assertRaises(VisionError):
            reader.read(image)


if __name__ == '__main__':
    unittest.main()
