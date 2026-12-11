"""Full-strength coaching and opponent-move review, independent of sparring Elo."""
from dataclasses import dataclass

import chess
import chess.engine

from .core import configure_engine, evaluation_text, open_engine


@dataclass(frozen=True)
class Candidate:
    uci: str
    san: str
    evaluation: str
    continuation: str


@dataclass(frozen=True)
class PositionAnalysis:
    fen: str
    candidates: tuple[Candidate, ...]
    opponent_review: str
    review_distance: int | None = None


def validated_fen(text: str) -> chess.Board:
    if len(text.strip().split()) != 6:
        raise ValueError('Use a complete six-field FEN, including side to move and castling rights.')
    try:
        board = chess.Board(text.strip())
    except ValueError as exc:
        raise ValueError(f'Invalid FEN: {exc}') from None
    if not board.is_valid():
        raise ValueError(f'Illegal position or inconsistent history fields (status {board.status()}).')
    return board


def review_text(before: chess.Board, move: chess.Move, best_info: dict, actual_info: dict) -> str:
    san = before.san(move)
    best_pv = best_info.get('pv', [])
    best_move = best_pv[0] if best_pv else None
    alternative = before.san(best_move) if best_move in before.legal_moves else 'unavailable'
    best, actual = best_info.get('score'), actual_info.get('score')
    prefix = f'Opponent played {san} ({move.uci()}). Engine preferred {alternative}.'
    if best is None or actual is None:
        return prefix + ' Evaluation unavailable.'
    if best_move == move:
        return prefix + ' Matches the engine’s top choice.'
    best_score, actual_score = best.pov(before.turn), actual.pov(before.turn)
    if best_score.is_mate() or actual_score.is_mate():
        return prefix + f' Mate-related evaluation: {evaluation_text(actual)}.'
    loss = max(0, best_score.score() - actual_score.score()) / 100
    quality = ('close to best' if loss <= 0.2 else 'inaccuracy' if loss <= 0.6
               else 'mistake' if loss <= 1.2 else 'large mistake')
    return prefix + f' Estimated loss {loss:.2f} pawns for the opponent ({quality}).'


def analyze_position(board: chess.Board, seconds: float, user_color: chess.Color) -> PositionAnalysis:
    if not 0.05 <= seconds <= 10:
        raise ValueError('Analysis time must be between 0.05 and 10 seconds.')
    review = 'No observed opponent move yet. Earlier game history is unavailable after a position sync.'
    review_distance = None
    with open_engine() as engine:
        configure_engine(engine, 2000, full_strength=True)
        candidates = []
        if not board.is_game_over(claim_draw=True):
            infos = engine.analyse(board, chess.engine.Limit(time=seconds),
                                   multipv=min(3, board.legal_moves.count()))
            for info in infos:
                pv = info.get('pv', [])
                if not pv or pv[0] not in board.legal_moves:
                    continue
                candidates.append(Candidate(pv[0].uci(), board.san(pv[0]),
                                            evaluation_text(info.get('score')),
                                            board.variation_san(pv[:6])))
        before = board.copy()
        distance = 0
        while before.move_stack:
            move = before.pop()
            if before.turn != user_color:
                limit = chess.engine.Limit(time=max(0.05, seconds / 2))
                best = engine.analyse(before, limit)
                actual = engine.analyse(before, limit, root_moves=[move])
                review = review_text(before, move, best, actual)
                review_distance = distance
                break
            distance += 1
    return PositionAnalysis(board.fen(), tuple(candidates), review, review_distance)
