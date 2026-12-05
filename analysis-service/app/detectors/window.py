"""What the detectors share: piece values, material, mate scores, and the window over a line. Pure.

The window is rule 3 of ADR 0004: at least BASE_WINDOW_PLIES plies, extended one ply at a time while
the last ply of either line was forcing (a capture, a check, or the reply to a check), up to
MAX_WINDOW_PLIES. A window that still ends on a forcing ply is unfinished. The knight-fork detector
uses the same window with a floor: it always reaches the knight's capture (ADR 0006, rule 5).
"""

from dataclasses import dataclass

import chess

from app.models import Score

BASE_WINDOW_PLIES = 4
MAX_WINDOW_PLIES = 8
MIN_MATERIAL_LOSS = 2

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}
# The pieces whose capture by the opponent's first reply makes a hanging piece (ADR 0004, rule 2). The
# knight-fork detector's rule 2 is the exact complement (ADR 0006), through captures_a_piece below.
CAPTURABLE = (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)


def captures_a_piece(after: chess.Board, reply: chess.Move, user: chess.Color) -> bool:
    """True if ``reply``, played in ``after``, captures one of the user's knights, bishops, rooks or queens.

    HANGING_PIECE needs this of the opponent's first reply, ALLOWED_KNIGHT_FORK needs its negation, so
    a user move can never meet both rule 2s.
    """
    target = after.piece_at(reply.to_square)
    return (
        after.is_capture(reply)
        and target is not None
        and target.color == user
        and target.piece_type in CAPTURABLE
    )


def material_balance(board: chess.Board, color: chess.Color) -> int:
    """Material of ``color`` minus the opponent's, kings counted as 0."""
    balance = 0
    for piece in board.piece_map().values():
        value = PIECE_VALUES[piece.piece_type]
        balance += value if piece.color == color else -value
    return balance


def is_mate_against(score: Score | None, user: chess.Color) -> bool:
    """True if ``score`` (White's point of view, position after M) is a forced mate against the user.

    After M the opponent is to move, so ``mate == 0`` (side to move is mated)
    would be the user mating, never a mate against them.
    """
    if score is None or score.mate is None or score.mate == 0:
        return False
    return score.mate < 0 if user == chess.WHITE else score.mate > 0


@dataclass(frozen=True)
class Window:
    """A line cut to the window: the position at its end and whether it stops mid-sequence."""

    board: chess.Board
    plies: tuple[chess.Move, ...]
    unfinished: bool  # the last ply is forcing (capture, check or check reply): the sequence goes on
    mated: bool  # a checkmate occurred inside the window


def replay(start: chess.Board, line: list[chess.Move], what: str) -> list[tuple[bool, chess.Board]]:
    """Plays ``line`` from ``start``; for each ply, whether it was forcing, and the board after it.

    Forcing: a capture, a check, or the reply to a check. A check and its
    reply are one unit, and what the check set up (often a recapture) comes
    after the reply, so the window must not stop there.
    """
    board = start.copy(stack=False)
    plies = []
    for move in line:
        if move not in board.legal_moves:
            raise ValueError(f"{what} move {move.uci()} is not legal in {board.fen()}")
        forcing = board.is_capture(move) or board.gives_check(move) or board.is_check()
        board.push(move)
        plies.append((forcing, board.copy(stack=False)))
    return plies


def window_length(*lines: list[tuple[bool, chess.Board]], floor: int = BASE_WINDOW_PLIES) -> int:
    """At least BASE_WINDOW_PLIES (and at least ``floor``); one more while the last ply of either line was
    forcing; capped at MAX_WINDOW_PLIES. ``floor`` is only raised by the knight-fork detector."""
    length = min(max(BASE_WINDOW_PLIES, floor), MAX_WINDOW_PLIES)
    while length < MAX_WINDOW_PLIES and any(
        len(line) >= length and line[length - 1][0] for line in lines
    ):
        length += 1
    return length


def cut(start: chess.Board, line: list[chess.Move], replayed, length: int) -> Window:
    plies = replayed[:length]
    if not plies:
        return Window(start, (), False, False)
    forcing, end = plies[-1]
    # A finished game (checkmate, stalemate) is not an unfinished exchange.
    unfinished = forcing and not end.is_game_over(claim_draw=False)
    mated = any(board.is_checkmate() for _, board in plies)
    return Window(end, tuple(line[:length]), unfinished, mated)


def captured_value(board: chess.Board, move: chess.Move) -> int:
    if board.is_en_passant(move):
        return PIECE_VALUES[chess.PAWN]
    return PIECE_VALUES[board.piece_type_at(move.to_square)]
