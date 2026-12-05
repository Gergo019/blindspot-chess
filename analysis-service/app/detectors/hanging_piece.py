"""Hanging-piece detector v0.4. Pure: no engine calls.

A HANGING_PIECE finding is reported for a user move M when all of these hold
(ADR 0004):

1. M is classified MISTAKE or BLUNDER. This excludes sacrifices the engine
   approves of.
2. The engine's principal variation (PV) from the position after M starts
   with the opponent capturing one of the user's pieces: a knight, bishop,
   rook or queen. Pawns are out of scope.

   Exchange on the square: if M is a capture and that first PV move
   recaptures on M's square, only the exchange on that square is judged:
   every capture on it inside the played window (rule 3's window, from the
   played line alone), summed from the user's side. The finding fires if
   the user's net loss on the square is at least 2 (a knight taking a
   defended pawn: 2; Nxd5 exd5 Qxd5 with pawns on d5: 1, no finding), with
   that net loss as the loss. A window that ends unfinished or in mate gives
   no finding. Rules 3 and 4 do not apply; material lost elsewhere in the
   line is not attributed (a documented known miss).
3. Net material loss of at least 2 points (P=1, N=B=3, R=5, Q=9, from the
   user's side), measured against the engine's best line. Two lines start
   from the position before M: the best line (the engine's best move and
   its PV) and the played line (M and the PV after M). Both are cut to the
   same window: at least 4 plies, extended one ply at a time while the last
   ply of either line was forcing (a capture, a check, or the reply to a
   check), up to 8 plies. The loss is the balance at the end of the best
   line minus the balance at the end of the played line. If either window
   still ends on a forcing ply (the PV ran out or the cap was reached), the
   sequence is unfinished and there is no finding.
4. The played line itself loses material: its balance at the end of the
   window is at least 2 points below the balance right after M. Without this
   guard, a quiet move followed by an even trade would count as a loss just
   because the best line wins something: a missed win is not a hung piece.
5. No forced mate against the user: neither a checkmate inside the played
   window nor an engine score after M that is a mate against the user. A
   mating line will be its own motif later.

The evidence line is the played window without M: the opponent's capture and
the moves after it, in UCI.
"""

from dataclasses import dataclass

import chess

from app.classify import Classification
from app.detectors.window import (  # noqa: F401  (re-exported: the tests and the docs refer to them here)
    BASE_WINDOW_PLIES,
    CAPTURABLE,
    MAX_WINDOW_PLIES,
    MIN_MATERIAL_LOSS,
    PIECE_VALUES,
    captured_value,
    captures_a_piece,
    cut,
    is_mate_against,
    material_balance,
    replay,
    window_length,
)
from app.models import Score

DETECTOR_VERSION = "hanging-0.4"
MOTIF = "HANGING_PIECE"
FLAGGED = (Classification.MISTAKE, Classification.BLUNDER)


@dataclass(frozen=True)
class HangingPieceFinding:
    evidence_line: tuple[chess.Move, ...]
    piece: str  # the user's piece that is won, e.g. "knight"
    square: str  # where it is captured, e.g. "d4"
    captured_by: str  # the opponent's capturing piece, e.g. "pawn"
    material_lost: int
    moved_piece: str  # the piece the user moved with M; differs from piece in a discovered loss
    moved_from: str
    moved_to: str
    motif: str = MOTIF
    detector_version: str = DETECTOR_VERSION

    @property
    def evidence_line_uci(self) -> str:
        return " ".join(move.uci() for move in self.evidence_line)


def _exchange_on_the_square(
    board: chess.Board,
    move: chess.Move,
    principal_variation: list[chess.Move] | tuple[chess.Move, ...],
    lost: chess.Piece,
    capturer: chess.Piece,
    moved: chess.Piece,
) -> HangingPieceFinding | None:
    """M captured and the opponent recaptures on the same square: judge only the exchange on that square.

    Every capture on M's square inside the played window counts, from the user's side: what the user
    takes is a gain, what the opponent takes a loss. ``lost`` is the user's piece on the square after M
    (the moved piece, or what a pawn promoted to).
    """
    user = board.turn
    played = [move, *principal_variation]
    plies = replay(board, played, "Played-line")
    window = cut(board, played, plies, window_length(plies))
    if window.mated or window.unfinished:
        return None

    line = board.copy(stack=False)
    net = 0
    for ply in window.plies:
        if line.is_capture(ply) and ply.to_square == move.to_square:
            value = captured_value(line, ply)
            net += value if line.turn == user else -value
        line.push(ply)
    material_lost = -net
    if material_lost < MIN_MATERIAL_LOSS:
        return None
    return HangingPieceFinding(
        evidence_line=window.plies[1:],
        piece=chess.piece_name(lost.piece_type),
        square=chess.square_name(move.to_square),
        captured_by=chess.piece_name(capturer.piece_type),
        material_lost=material_lost,
        moved_piece=chess.piece_name(moved.piece_type),
        moved_from=chess.square_name(move.from_square),
        moved_to=chess.square_name(move.to_square),
    )


def detect(
    board: chess.Board,
    move: chess.Move,
    classification: Classification,
    principal_variation: list[chess.Move] | tuple[chess.Move, ...],
    score_after: Score | None,
    best_line: list[chess.Move] | tuple[chess.Move, ...],
) -> HangingPieceFinding | None:
    """Check one user move.

    ``board`` is the position before ``move`` (the user is to move);
    ``principal_variation`` and ``score_after`` are the engine's PV and score
    (White's point of view) for the position after it; ``best_line`` is the
    engine's PV for the position before it, starting with its best move.
    Raises ValueError if the move or a move of either line is illegal.
    """
    if classification not in FLAGGED:
        return None
    user = board.turn
    if move not in board.legal_moves:
        raise ValueError(f"{move.uci()} is not legal in {board.fen()}")
    if is_mate_against(score_after, user):
        return None

    moved = board.piece_at(move.from_square)
    after = board.copy(stack=False)
    after.push(move)
    if not principal_variation or not best_line:
        return None

    first = principal_variation[0]
    if first not in after.legal_moves or not captures_a_piece(after, first, user):
        return None
    target = after.piece_at(first.to_square)
    capturer = after.piece_at(first.from_square)
    if board.is_capture(move) and first.to_square == move.to_square:
        return _exchange_on_the_square(board, move, principal_variation, target, capturer, moved)

    played = [move, *principal_variation]
    best = list(best_line)
    played_plies = replay(board, played, "Played-line")
    best_plies = replay(board, best, "Best-line")
    length = window_length(played_plies, best_plies)
    played_window = cut(board, played, played_plies, length)
    best_window = cut(board, best, best_plies, length)

    if played_window.mated:
        return None
    if played_window.unfinished or best_window.unfinished:
        # Never judge in the middle of an exchange or a run of checks.
        return None

    played_end = material_balance(played_window.board, user)
    if material_balance(after, user) - played_end < MIN_MATERIAL_LOSS:
        # The played line does not lose material itself (rule 4).
        return None
    material_lost = material_balance(best_window.board, user) - played_end
    if material_lost < MIN_MATERIAL_LOSS:
        return None

    return HangingPieceFinding(
        evidence_line=played_window.plies[1:],
        piece=chess.piece_name(target.piece_type),
        square=chess.square_name(first.to_square),
        captured_by=chess.piece_name(capturer.piece_type),
        material_lost=material_lost,
        moved_piece=chess.piece_name(moved.piece_type),
        moved_from=chess.square_name(move.from_square),
        moved_to=chess.square_name(move.to_square),
    )
