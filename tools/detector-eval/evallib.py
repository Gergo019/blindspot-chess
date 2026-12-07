"""The pure parts of the detector evaluation (ADR 0009): split, sampling key, categories, forking piece,
one-move games, Wilson intervals. No I/O, so they are unit-tested (tests/test_evallib.py).
"""

from __future__ import annotations

import hashlib
import math

import chess

# ADR 0009, "Development and test split": the seed string is fixed, so the split never changes.
SPLIT_KEY = "blindspot-eval-v1"
DEVELOPMENT_SHARE = 0.20
# The sample order uses its own seed. With the split's hash, the first puzzles drawn would all be in
# the development set (their hashes are the smallest).
DEFAULT_SAMPLE_SEED = "blindspot-eval-sample-v1"
# ADR 0009, amendment of 2026-12-06: 2000 puzzles per category, drawn before the split.
DEFAULT_PER_CATEGORY = 2000

CATEGORIES = ("hangingPiece", "knightFork", "neither")
VALUABLE = (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)
CAPTURABLE = (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)  # as rule 2 of ADR 0004 and ADR 0006


def _hash_fraction(text: str) -> float:
    """sha256 of ``text`` as a number in [0, 1)."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return int.from_bytes(digest, "big") / 2 ** 256


def split_of(position_id: str, development_share: float = DEVELOPMENT_SHARE) -> str:
    """ADR 0009: "development" if sha256("blindspot-eval-v1:" + id) is below the set's development share of its
    range, else "test". The share is a per-set setting: 20% for the puzzles (the default), 50% for the hand-labelled
    real games (third amendment). Same key, so a position that is development at 20% is development at 50% too."""
    return "development" if _hash_fraction(f"{SPLIT_KEY}:{position_id}") < development_share else "test"


def sample_key(seed: str, position_id: str) -> str:
    """The order in which puzzles are drawn: smallest key first."""
    return hashlib.sha256(f"{seed}:{position_id}".encode("utf-8")).hexdigest()


def forking_piece(board: chess.Board, solution: list[chess.Move]) -> tuple[str, chess.Move] | None:
    """The forking piece of a puzzle, and the move that forks (ADR 0009, "Test set 1").

    ``board`` is the solver's position: the puzzle FEN after Moves[0]. ``solution`` is Moves[1:]. The
    forking move is the first of the solver's moves (Moves[1], Moves[3], ...) after which the moved piece
    attacks two or more of the opponent's king, queen, rook, bishop or knight, counted with python-chess
    ``attacks`` from its new square (pins are ignored). None if no solver move does, or the line is illegal.
    """
    b = board.copy(stack=False)
    for index, move in enumerate(solution):
        if move not in b.legal_moves:
            return None
        if index % 2 == 0:
            piece = b.piece_at(move.from_square)
            b.push(move)
            attacked = [
                square
                for square in b.attacks(move.to_square)
                if (p := b.piece_at(square)) is not None and p.color != piece.color and p.piece_type in VALUABLE
            ]
            if len(attacked) >= 2:
                return chess.piece_name(piece.piece_type), move
        else:
            b.push(move)
    return None


def theme_category(themes: set[str]) -> str | None:
    """ADR 0009's categories by theme alone; a fork still needs a knight as the forking piece."""
    fork, hanging = "fork" in themes, "hangingPiece" in themes
    if hanging and not fork:
        return "hangingPiece"
    if fork and not hanging:
        return "fork"
    if not fork and not hanging:
        return "neither"
    return None  # both themes: left out


def classify_puzzle(fen: str, moves_uci: str, themes: str) -> dict | None:
    """The category of a puzzle, or None if it is in none. For knight forks, also whether the forking move
    itself captures a knight, bishop, rook or queen: then our rule 2 makes it a hanging piece."""
    category = theme_category(set(themes.split()))
    if category is None:
        return None
    if category != "fork":
        return {"category": category, "forkCapturesPiece": False}
    board = chess.Board(fen)
    moves = [chess.Move.from_uci(m) for m in moves_uci.split()]
    if not moves or moves[0] not in board.legal_moves:
        return None
    board.push(moves[0])
    found = forking_piece(board, moves[1:])
    if found is None or found[0] != "knight":
        return None
    _, fork_move = found
    # The position before the forking move, to see what it captures.
    before = board.copy(stack=False)
    for m in moves[1:]:
        if m == fork_move:
            break
        before.push(m)
    captured = before.piece_at(fork_move.to_square)
    captures = captured is not None and captured.piece_type in CAPTURABLE
    return {"category": "knightFork", "forkCapturesPiece": captures}


def first_solution_move_captures(fen: str, moves_uci: str) -> bool:
    """Whether the puzzle's first solution move (Moves[1]) captures a knight, bishop, rook or queen.

    ADR 0009, amendment of 2026-12-07 (#141): on a knight-fork puzzle, a `HANGING_PIECE` finding is the
    expected difference (rule 2) when the first solution move already captures such a piece, whether or not
    it is the forking move. False if the line is too short or illegal.
    """
    board = chess.Board(fen)
    moves = [chess.Move.from_uci(m) for m in moves_uci.split()]
    if len(moves) < 2 or moves[0] not in board.legal_moves:
        return False
    board.push(moves[0])
    if moves[1] not in board.legal_moves:
        return False
    captured = board.piece_at(moves[1].to_square)
    return captured is not None and captured.color != board.turn and captured.piece_type in CAPTURABLE


def one_move_game(fen: str, move_uci: str) -> tuple[str, str]:
    """A finished one-move game from ``fen`` with M = ``move_uci``, and the user's colour (the side playing M).

    A finished game needs a result; the analysis does not use it. After a mate it must match the mate.
    """
    board = chess.Board(fen)
    move = chess.Move.from_uci(move_uci)
    user = "WHITE" if board.turn == chess.WHITE else "BLACK"
    prefix = f"{board.fullmove_number}." if board.turn == chess.WHITE else f"{board.fullmove_number}..."
    san = board.san(move)
    board.push(move)
    result = ("1-0" if board.turn == chess.BLACK else "0-1") if board.is_checkmate() else "1/2-1/2"
    pgn = f'[SetUp "1"]\n[FEN "{fen}"]\n[Result "{result}"]\n\n{prefix} {san} {result}'
    return pgn, user


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials (95% by default). (0, 0) for n = 0."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def share(k: int, n: int) -> str:
    """"31 of 50 (62%, 95% CI 48–74%)"; below 10, only the counts (ADR 0009, "Metrics")."""
    if n < 10:
        return f"{k} of {n} (too few to estimate)"
    low, high = wilson(k, n)
    return f"{k} of {n} ({100 * k / n:.0f}%, 95% CI {100 * low:.0f}–{100 * high:.0f}%)"
