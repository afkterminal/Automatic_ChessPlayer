"""Full-strength coaching and opponent-move review, independent of sparring Elo."""
from dataclasses import dataclass

import chess
import chess.engine

from .core import configure_engine, evaluation_text, engine_manager, Settings, DEFAULT_ANALYSIS_THREADS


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
    winning_ideas: tuple[str, ...] = ()


def move_action(board: chess.Board, move: chess.Move) -> str:
    piece = board.piece_at(move.from_square)
    target = chess.square_name(move.to_square)
    if board.is_castling(move):
        action = 'Castle kingside' if chess.square_file(move.to_square) > 4 else 'Castle queenside'
    elif move.promotion:
        action = f'Promote to {chess.piece_name(move.promotion)} on {target}'
    elif board.is_capture(move):
        captured = board.piece_at(move.to_square)
        name = chess.piece_name(captured.piece_type) if captured else 'pawn en passant'
        action = f'Capture the {name} on {target}'
    else:
        action = f'Move the {chess.piece_name(piece.piece_type)} to {target}'
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        return action + ' — checkmate'
    if after.is_check():
        return action + ' — check'
    return action


def winning_ideas(board: chess.Board, infos: list[dict], user_color: chess.Color) -> tuple[str, ...]:
    if not infos or not infos[0].get('pv'):
        return ()
    main = infos[0]
    pv = main['pv']
    first = pv[0]
    if first not in board.legal_moves:
        return ()
    your_turn = board.turn == user_color
    prefix = 'Your main idea' if your_turn else 'Bot’s likely threat'
    ideas = [f'{prefix}: {board.san(first)} — {move_action(board, first)}.']
    after = board.copy()
    after.push(first)
    if len(pv) > 1 and pv[1] in after.legal_moves:
        reply_prefix = 'Expected bot reply' if your_turn else 'Suggested response'
        ideas.append(f'{reply_prefix}: {after.san(pv[1])} — {move_action(after, pv[1])}.')
    score = main.get('score')
    mate = score.pov(user_color).mate() if score is not None else None
    if mate is not None:
        ideas.append(f'Engine sees a mating line in {mate} for your side.' if mate > 0 else
                     'The engine sees a mating threat against your king; follow the best defense and re-evaluate.')
    else:
        values = {chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3, chess.PAWN: 1}
        attacked = [(values[piece.piece_type], square, piece) for square, piece in board.piece_map().items()
                    if piece.color == user_color and piece.piece_type in values
                    and board.is_attacked_by(not user_color, square)]
        if attacked:
            _, square, piece = max(attacked, key=lambda item: item[0])
            ideas.append(f'Watch your {chess.piece_name(piece.piece_type)} on {chess.square_name(square)}: it is attacked.')
        else:
            ideas.append('Use the candidate lines below and re-evaluate after the bot replies; no win is guaranteed.')
    return tuple(ideas)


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


def analyze_position(board: chess.Board, seconds: float, user_color: chess.Color,
                     threads: int = DEFAULT_ANALYSIS_THREADS, hash_mb: int = 128) -> PositionAnalysis:
    if not 0.05 <= seconds <= 10:
        raise ValueError('Analysis time must be between 0.05 and 10 seconds.')
    Settings(analysis_threads=threads, analysis_hash_mb=hash_mb)
    def search(engine):
        review = 'No observed opponent move yet. Earlier game history is unavailable after a position sync.'
        review_distance = None
        configure_engine(engine, 2000, full_strength=True)
        engine.configure({'Threads': threads, 'Hash': hash_mb})
        candidates = []
        infos = []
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
        return PositionAnalysis(board.fen(), tuple(candidates), review, review_distance,
                                winning_ideas(board, infos, user_color))
    return engine_manager.run(search, channel='analysis')
