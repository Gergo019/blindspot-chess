"""Knight-fork detector knight-fork-0.1 (ADR 0006). Pure: no engine calls.

An ALLOWED_KNIGHT_FORK finding is reported for a user move M when all of these hold. PV ply 1 (p1) is
the opponent's first move after M; window ply 1 is M itself, so PV ply k is window ply k + 1.

1. M is classified MISTAKE or BLUNDER (as rule 1 of ADR 0004).
2. p1 is an opponent knight move to a square s that does not capture a user knight, bishop, rook or
   queen: the exact complement of rule 2 of ADR 0004 (window.captures_a_piece), so a move can never be
   both a hanging piece and a knight fork. A pawn capture is allowed.
3. At least two targets are attacked by the knight from s after p1 (see _targets for the precise rule).
4. The fork is cashed in the PV: at PV ply 3 or 5 the same knight, still on s, captures one of the
   targets on its square. If the knight is captured first, or leaves s without taking a target by PV
   ply 5, there is no finding.
5. Net material loss of at least 2 against the engine's best line, with the played-line guard and the
   no-unfinished-window rule of hanging-0.4 (ADR 0004, rules 3 and 4). The one deliberate difference:
   the window always reaches the knight's capture (window ply = capture PV ply + 1), because F1 is
   otherwise judged before the knight takes anything.
6. No forced mate against the user: neither a checkmate inside the played window nor an engine score
   after M that is a mate against the user (as rule 5 of ADR 0004).

The evidence line is the played window without M: it starts with the forking move p1, in UCI.
"""

from dataclasses import dataclass

import chess

from app.classify import Classification
from app.detectors.window import (
    MIN_MATERIAL_LOSS,
    captures_a_piece,
    cut,
    is_mate_against,
    material_balance,
    replay,
    window_length,
)
from app.models import Score

DETECTOR_VERSION = "knight-fork-0.1"
MOTIF = "ALLOWED_KNIGHT_FORK"
FLAGGED = (Classification.MISTAKE, Classification.BLUNDER)
CASH_IN_PLIES = (3, 5)  # PV plies at which the knight may take a target (rule 4)

ROYAL = "ROYAL"
KING_AND_PIECE = "KING_AND_PIECE"
TWO_PIECES = "TWO_PIECES"

WALKED_INTO = "WALKED_INTO"
REMOVED_GUARD = "REMOVED_GUARD"
IGNORED_THREAT = "IGNORED_THREAT"
OTHER = "OTHER"


@dataclass(frozen=True)
class Target:
    piece: str  # "king", "queen", "rook", "bishop" or "knight"
    square: str
    defended: bool  # see _targets


@dataclass(frozen=True)
class KnightForkFinding:
    evidence_line: tuple[chess.Move, ...]
    fork_square: str
    knight_from: str
    gives_check: bool
    targets: tuple[Target, ...]
    captured_piece: str
    captured_square: str
    capture_ply: int  # the PV ply of the capture, also its 1-based position in the evidence line
    material_lost: int
    fork_type: str
    moved_piece: str
    moved_from: str
    moved_to: str
    cause: str
    motif: str = MOTIF
    detector_version: str = DETECTOR_VERSION

    @property
    def evidence_line_uci(self) -> str:
        return " ".join(move.uci() for move in self.evidence_line)


def _has_legal_recapture(board: chess.Board, knight: chess.Square, square: chess.Square, user: chess.Color) -> bool:
    """Whether the user could take back on ``square`` if the knight on ``knight`` took the piece there now.

    ``board`` is the position after p1, the user to move; the capture is played as if it were the
    knight's turn. Every legal user capture onto ``square`` afterwards counts, pins and checks included.
    """
    probe = board.copy(stack=False)
    probe.turn = not user
    probe.ep_square = None
    take = chess.Move(knight, square)
    if not probe.is_legal(take):
        return False
    probe.push(take)
    return any(probe.is_capture(m) and m.to_square == square for m in probe.legal_moves)


def _targets(board: chess.Board, knight: chess.Square, user: chess.Color) -> list[Target]:
    """Rule 3: what the knight on ``knight`` attacks in ``board`` (the position after p1, the user to move).

    Precise rule, in square order (a1 first):
    - the user's king, if the knight attacks its square (the knight itself gives check; a discovered
      check from another piece does not make the king a target); ``defended`` is always False;
    - a user queen or rook, defended or not;
    - a user bishop or knight only if the user has no legal recapture on its square after the knight
      takes it (so its ``defended`` is always False);
    - never a pawn.
    ``defended`` is whether the user has a legal recapture on the target's square if the knight takes it
    there (_has_legal_recapture). ADR 0006 says "a user piece attacks the square"; the two differ only
    for a pinned defender or a defender that cannot leave a check, and the legal recapture is the one
    rule 3 already uses for bishops and knights.
    """
    targets = []
    for square in board.attacks(knight):
        piece = board.piece_at(square)
        if piece is None or piece.color != user or piece.piece_type == chess.PAWN:
            continue
        name = chess.piece_name(piece.piece_type)
        if piece.piece_type == chess.KING:
            targets.append(Target(name, chess.square_name(square), False))
            continue
        defended = _has_legal_recapture(board, knight, square, user)
        if piece.piece_type in (chess.BISHOP, chess.KNIGHT) and defended:
            continue
        targets.append(Target(name, chess.square_name(square), defended))
    return targets


def _fork_after(position: chess.Board, reply: chess.Move, user: chess.Color) -> list[Target] | None:
    """Rules 2 and 3 for ``reply`` played in ``position`` by the opponent: the targets, or None."""
    if reply not in position.legal_moves:
        return None
    knight = position.piece_at(reply.from_square)
    if knight is None or knight.color == user or knight.piece_type != chess.KNIGHT:
        return None
    if captures_a_piece(position, reply, user):
        return None  # rule 2: the opponent's first move wins a piece, a HANGING_PIECE case
    forked = position.copy(stack=False)
    forked.push(reply)
    targets = _targets(forked, reply.to_square, user)
    return targets if len(targets) >= 2 else None


def _cashed(
    after: chess.Board, principal_variation, fork_square: chess.Square, targets: list[Target]
) -> tuple[int, Target] | None:
    """Rule 4: the PV ply at which the knight, still on the fork square, takes a target there, and which."""
    by_square = {target.square: target for target in targets if target.piece != "king"}
    line = after.copy(stack=False)
    for ply, move in enumerate(principal_variation, start=1):
        if move not in line.legal_moves:
            return None
        if ply > 1:
            if move.to_square == fork_square and line.is_capture(move):
                return None  # the knight is taken first
            if move.from_square == fork_square:
                target = by_square.get(chess.square_name(move.to_square))
                piece = line.piece_at(move.to_square)
                if (
                    ply in CASH_IN_PLIES
                    and target is not None
                    and piece is not None
                    and chess.piece_name(piece.piece_type) == target.piece
                ):
                    return ply, target
                return None  # the knight leaves s without taking a target
        if ply >= max(CASH_IN_PLIES):
            return None
        line.push(move)
    return None


def _fork_type(targets: list[Target]) -> str:
    pieces = {target.piece for target in targets}
    if "king" in pieces:
        return ROYAL if "queen" in pieces else KING_AND_PIECE
    return TWO_PIECES


def _cause(board: chess.Board, move: chess.Move, first: chess.Move, targets: list[Target]) -> str:
    """Why M allowed the fork; the first that holds, in this order (ADR 0006, decision (a)).

    - WALKED_INTO: the moved piece is a target (a target stands on M's destination square).
    - REMOVED_GUARD: before M, the moved piece attacked the fork square (python-chess attacks from M's
      origin square in the position before M; pins are ignored, as in "attacks").
    - IGNORED_THREAT: p1 would already have been a fork meeting rules 2 and 3 before M: p1 played in the
      position before M as if it were the opponent's turn.
    - OTHER.
    """
    if any(target.square == chess.square_name(move.to_square) for target in targets):
        return WALKED_INTO
    if first.to_square in board.attacks(move.from_square):
        return REMOVED_GUARD
    before = board.copy(stack=False)
    before.turn = not board.turn
    before.ep_square = None
    if _fork_after(before, first, board.turn) is not None:
        return IGNORED_THREAT
    return OTHER


def detect(
    board: chess.Board,
    move: chess.Move,
    classification: Classification,
    principal_variation: list[chess.Move] | tuple[chess.Move, ...],
    score_after: Score | None,
    best_line: list[chess.Move] | tuple[chess.Move, ...],
) -> KnightForkFinding | None:
    """Check one user move; the inputs are those of hanging_piece.detect.

    ``board`` is the position before ``move`` (the user is to move); ``principal_variation`` and
    ``score_after`` are the engine's PV and score (White's point of view) for the position after it;
    ``best_line`` is the engine's PV for the position before it, starting with its best move.
    Raises ValueError if the move or a move of either line is illegal.
    """
    if classification not in FLAGGED:
        return None
    user = board.turn
    if move not in board.legal_moves:
        raise ValueError(f"{move.uci()} is not legal in {board.fen()}")
    if is_mate_against(score_after, user):
        return None  # rule 6
    if not principal_variation or not best_line:
        return None

    moved = board.piece_at(move.from_square)
    after = board.copy(stack=False)
    after.push(move)
    first = principal_variation[0]
    targets = _fork_after(after, first, user)  # rules 2 and 3
    if targets is None:
        return None
    cashed = _cashed(after, principal_variation, first.to_square, targets)  # rule 4
    if cashed is None:
        return None
    capture_ply, captured = cashed

    # Rule 5, with the window reaching the knight's capture (window ply = PV ply + 1).
    played = [move, *principal_variation]
    best = list(best_line)
    played_plies = replay(board, played, "Played-line")
    best_plies = replay(board, best, "Best-line")
    length = window_length(played_plies, best_plies, floor=capture_ply + 1)
    played_window = cut(board, played, played_plies, length)
    best_window = cut(board, best, best_plies, length)
    if played_window.mated:
        return None  # rule 6
    if played_window.unfinished or best_window.unfinished:
        return None
    played_end = material_balance(played_window.board, user)
    if material_balance(after, user) - played_end < MIN_MATERIAL_LOSS:
        return None  # the played line itself does not lose material
    material_lost = material_balance(best_window.board, user) - played_end
    if material_lost < MIN_MATERIAL_LOSS:
        return None

    return KnightForkFinding(
        evidence_line=played_window.plies[1:],
        fork_square=chess.square_name(first.to_square),
        knight_from=chess.square_name(first.from_square),
        gives_check=any(target.piece == "king" for target in targets),
        targets=tuple(targets),
        captured_piece=captured.piece,
        captured_square=captured.square,
        capture_ply=capture_ply,
        material_lost=material_lost,
        fork_type=_fork_type(targets),
        moved_piece=chess.piece_name(moved.piece_type),
        moved_from=chess.square_name(move.from_square),
        moved_to=chess.square_name(move.to_square),
        cause=_cause(board, move, first, targets),
    )
