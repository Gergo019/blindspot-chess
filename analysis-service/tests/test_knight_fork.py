"""Knight-fork detector knight-fork-0.1: pure tests on the position tables of ADR 0006. No engine.

Must fire F1 to F7 and must not fire N1 to N10, as ADR 0006 lists them. The lines marked "Stockfish 19"
are the engine's own lines (depth 16, 1 thread, 64 MB), recorded for the ADR's "Verification" section:
the PV after M and the best line before M. The others are hand-written, as the ADR says.
"""

import chess
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.classify import Classification
from app.detectors import hanging_piece, knight_fork, window
from app.detectors.consequences import mark_consequences
from app.models import (
    ForkCapture,
    ForkTarget,
    HangingPieceFacts,
    HangingPieceFinding,
    KnightForkFacts,
    KnightForkFinding,
    Score,
)

BLUNDER = Classification.BLUNDER


def moves(line: str) -> list[chess.Move]:
    return [chess.Move.from_uci(m) for m in line.split()]


def run(detector, row, classification=BLUNDER, score=None):
    fen, move, pv, best = row
    return detector.detect(chess.Board(fen), chess.Move.from_uci(move), classification, moves(pv), score, moves(best))


# (FEN, M, PV after M, best line before M). Stockfish 19.
F1 = ("r4rk1/pp2qppp/8/4p3/1nB1P3/8/PP3PPP/R2QK2R w - - 0 1", "d1h5",
      "b4c2 e1e2 a8c8 c4b3 c2a1 h1a1 e7b4 h5e5", "e1f1 a8c8 d1e2 b4c6 g2g3 c6d4 e2d3 b7b5")
F2 = ("r2q1rk1/pp3ppp/8/8/3n4/1Q4P1/PP3PBP/R4RK1 w - - 0 1", "b3c3",
      "d4e2 g1h1 e2c3 b2c3 d8f6 a1b1 f6c3 g2d5", "b3b7 d8f6 a1d1 a7a5 f1e1 a8b8 b7e7 d4f3")
F3 = ("r4rk1/pp3ppp/8/8/1n6/5N2/PP3PPP/R4RK1 w - - 0 1", "f1e1",
      "b4c2 a1d1 c2e1 d1e1 a8c8 g2g4 f8e8 e1d1", "f1d1 a8d8 g1f1 f7f6 a2a3 b4c6 a1c1 g8f7")
F4 = ("r4rk1/pp3pbp/1q4p1/3N4/8/8/PP3PPP/R2Q1RK1 b - - 0 1", "b6c6",
      "d5e7 g8h8 e7c6 b7c6 d1c2 a8c8 f1d1 h8g8", "b6b2 d1a4 f8d8 a1d1 a7a5 h2h3 h7h5 a4c4")
F5 = ("r2q1rk1/pp3ppp/8/8/3n4/1Q4P1/PP2PPBP/R4RK1 w - - 0 1", "b3c3",
      "d4e2 g1h1 e2c3 b2c3 d8d3 g3g4 a8e8 f2f4", "b3d1 d4e6 e2e3 g7g6 d1b3 d8e7 h2h4 a8b8")
F6 = ("r4rk1/pp3ppp/8/8/3n4/8/PP3PPP/R1B2RK1 w - - 0 1", "c1f4",
      "d4e2 g1h1 e2f4 f1d1 f8d8 g2g3 f4e6 h1g2", "c1e3 f8d8 e3d4 d8d4 f1d1 d4d1 a1d1 a8c8")
F7 = ("r2q1rk1/pp3ppp/8/8/3n4/6P1/PPQ2PBP/R4RK1 w - - 0 1", "c2c3",
      "d4e2 g1h1 e2c3 b2c3 d8f6 a1b1 f6c3 g2d5", "c2e4 d8b6 b2b3 a8b8 a1d1 f8d8 d1d3 d8d6")
N4 = ("r2q1rk1/pp3ppp/8/8/3n4/6P1/PP3PBP/R1Q1R1K1 w - - 0 1", "e1e2",
      "d4e2 g1h1 e2c1 a1c1 f8e8 g2b7 d8d2 c1f1", "g2b7 a8b8 b7e4 d8f6 b2b3 f8e8 c1c7 b8c8")
N8 = ("rnbqkbnr/pp1p1ppp/8/4p3/3pP3/5N2/PPP2PPP/RNBQKB1R w KQkq - 0 4", "f3e5",
      "d8a5 c2c3 a5e5 f1d3 b8c6 f2f4 e5f6 e1g1", "c2c3 b8c6 c3d4 e5d4 f3d4 g8f6 b1c3 f8b4")
N10 = ("5rk1/pb4pp/8/3n4/8/8/PP4PP/3Q1RK1 w - - 0 1", "d1c2",
       "f8f1 g1f1 d5e3 f1e2 e3c2 e2d3 c2e1 d3d2", "f1f8 g8f8 d1g4 d5e7 g4f4 f8e8 f4b8 b7c8")
# Hand-written PVs (and best lines that are only there to be legal).
N1 = (F7[0], F7[1], "d4e2 g1h1 e2g3 h2g3", F7[3])
N2 = ("r1bq1rk1/ppp2ppp/5n2/8/8/2N5/PPPB1PPP/R2Q1RK1 w - - 0 1", "h2h3", "f6e4 a2a3 e4d2 d1d2", "a2a3 a7a6")
N5 = ("r2qr1k1/pp3ppp/8/8/4n3/8/PP2BPPP/R2QK2R w KQ - 0 1", "e2c4", "e4c3 c4e2 c3d1 a1d1", "e1g1 a7a6")
N6 = ("6k1/pp3p1p/6p1/8/1n6/3r4/PP3PPP/R4RK1 w - - 0 1", "f1e1", "b4c2 e1e8 g8g7 a1c1 c2b4", "a2a3 b4c6")
N9 = ("r2q1rk1/pp3ppp/8/3N4/8/6P1/PP3PBP/R2Q1RK1 w - - 0 1", "h2h3", "d8d6 d5e7 g8h8 e7c8", "d5e3 a7a6")


def t(piece, square, defended):
    return knight_fork.Target(piece, square, defended)


# id: (row, fork square, knight from, gives check, targets, captured, capture ply, loss, fork type,
#      moved piece/from/to, cause, evidence line)
MUST_FIRE = {
    "F1": (F1, "c2", "b4", True, (t("rook", "a1", False), t("king", "e1", False)), ("rook", "a1"), 5, 2,
           "KING_AND_PIECE", ("queen", "d1", "h5"), "REMOVED_GUARD", "b4c2 e1e2 a8c8 c4b3 c2a1 h1a1 e7b4"),
    "F2": (F2, "e2", "d4", True, (t("king", "g1", False), t("queen", "c3", True)), ("queen", "c3"), 3, 7,
           "ROYAL", ("queen", "b3", "c3"), "WALKED_INTO", "d4e2 g1h1 e2c3 b2c3 d8f6"),
    "F3": (F3, "c2", "b4", False, (t("rook", "a1", True), t("rook", "e1", True)), ("rook", "e1"), 3, 2,
           "TWO_PIECES", ("rook", "f1", "e1"), "WALKED_INTO", "b4c2 a1d1 c2e1 d1e1 a8c8"),
    "F4": (F4, "e7", "d5", True, (t("queen", "c6", True), t("king", "g8", False)), ("queen", "c6"), 3, 7,
           "ROYAL", ("queen", "b6", "c6"), "WALKED_INTO", "d5e7 g8h8 e7c6 b7c6 d1c2"),
    "F5": (F5, "e2", "d4", True, (t("king", "g1", False), t("queen", "c3", True)), ("queen", "c3"), 3, 7,
           "ROYAL", ("queen", "b3", "c3"), "WALKED_INTO", "d4e2 g1h1 e2c3 b2c3 d8d3"),
    "F6": (F6, "e2", "d4", True, (t("king", "g1", False), t("bishop", "f4", False)), ("bishop", "f4"), 3, 3,
           "KING_AND_PIECE", ("bishop", "c1", "f4"), "WALKED_INTO", "d4e2 g1h1 e2f4 f1d1"),
    "F7": (F7, "e2", "d4", True, (t("king", "g1", False), t("queen", "c3", True)), ("queen", "c3"), 3, 6,
           "ROYAL", ("queen", "c2", "c3"), "WALKED_INTO", "d4e2 g1h1 e2c3 b2c3 d8f6"),
}


class TestMustFire:
    @pytest.mark.parametrize("row_id", sorted(MUST_FIRE))
    def test_the_fork_is_found_with_the_facts_of_adr_0006(self, row_id):
        (row, fork_square, knight_from, check, targets, captured, ply, lost, fork_type, moved, cause,
         evidence) = MUST_FIRE[row_id]
        finding = run(knight_fork, row)
        assert finding is not None
        assert (finding.fork_square, finding.knight_from, finding.gives_check) == (fork_square, knight_from, check)
        assert finding.targets == targets
        assert (finding.captured_piece, finding.captured_square, finding.capture_ply) == (*captured, ply)
        assert finding.material_lost == lost
        assert finding.fork_type == fork_type
        assert (finding.moved_piece, finding.moved_from, finding.moved_to) == moved
        assert finding.cause == cause
        # The evidence line is the played window without M: it starts with the forking move.
        assert finding.evidence_line_uci == evidence
        assert finding.evidence_line_uci.split()[0] == row[2].split()[0]
        assert (finding.motif, finding.detector_version) == ("ALLOWED_KNIGHT_FORK", "knight-fork-0.1")

    def test_f2_and_f4_lose_7_against_the_best_line_not_6(self):
        # ADR 0006, "Verification": the best line wins a pawn (Qxb7, Qxb2) on top of the queen.
        assert run(knight_fork, F2).material_lost == 7
        assert run(knight_fork, F4).material_lost == 7

    def test_f1_needs_the_window_to_reach_the_knights_capture(self, monkeypatch):
        # hanging-0.4's window alone stops at Rac8 (window ply 4), before Nxa1 at window ply 6: loss 0.
        monkeypatch.setattr(knight_fork, "window_length", lambda *lines, floor=0: window.window_length(*lines))
        assert run(knight_fork, F1) is None

    def test_a_mistake_fires_like_a_blunder(self):
        assert run(knight_fork, F2, Classification.MISTAKE) is not None


class TestMustNotFire:
    def test_n1_the_knight_leaves_the_fork_square_without_taking_a_target(self):
        assert run(knight_fork, N1) is None

    def test_n2_both_minor_pieces_can_be_taken_back_so_there_is_no_target(self):
        assert run(knight_fork, N2) is None

    @pytest.mark.parametrize("classification", [Classification.INACCURACY, Classification.GOOD, Classification.BEST])
    def test_n3_only_mistakes_and_blunders(self, classification):
        assert run(knight_fork, F2, classification) is None

    def test_n4_the_first_reply_takes_a_rook_so_it_is_a_hanging_piece_only(self):
        assert run(knight_fork, N4) is None
        hanging = run(hanging_piece, N4)
        assert (hanging.piece, hanging.square, hanging.material_lost) == ("rook", "e2", 12)

    def test_n5_a_discovered_check_does_not_make_the_king_a_target(self):
        assert run(knight_fork, N5) is None

    def test_n6_a_fork_refuted_by_a_check(self):
        assert run(knight_fork, N6) is None

    def test_n7_no_forced_mate_against_the_user(self):
        assert run(knight_fork, F2, score=Score(mate=-6)) is None
        # A mate for the user is not a mate against them.
        assert run(knight_fork, F2, score=Score(mate=6)) is not None

    def test_n8_a_queen_fork_is_not_a_knight_fork(self):
        assert run(knight_fork, N8) is None

    def test_n9_the_users_own_knight_fork_is_never_looked_at(self):
        assert run(knight_fork, N9) is None

    def test_n10_a_fork_after_a_capture_belongs_to_the_hanging_piece_motif(self):
        # p1 Rxf1+ takes a rook (rule 2); hanging-0.4 misses it too (ADR 0004 and 0006, #41).
        assert run(knight_fork, N10) is None
        assert run(hanging_piece, N10) is None


class TestOneFindingPerMove:
    @pytest.mark.parametrize("row", [F1, F2, F3, F4, F5, F6, F7, N4, N8, N10], ids=lambda r: r[1])
    def test_never_both_motifs(self, row):
        assert run(hanging_piece, row) is None or run(knight_fork, row) is None

    def test_f2_is_a_fork_only_and_n4_a_hanging_piece_only(self):
        assert run(knight_fork, F2) is not None and run(hanging_piece, F2) is None
        assert run(hanging_piece, N4) is not None and run(knight_fork, N4) is None


# ---- property: on random legal positions and lines, the detectors never raise and never both fire ----


@st.composite
def random_case(draw):
    """A random legal position (random moves from the start), a legal M, a legal PV and best line."""
    board = chess.Board()
    for _ in range(draw(st.integers(0, 40))):
        legal = list(board.legal_moves)
        if not legal:
            break
        board.push(legal[draw(st.integers(0, len(legal) - 1))])
    before = board.copy(stack=False)
    legal = list(before.legal_moves)
    if not legal:
        return None
    move = legal[draw(st.integers(0, len(legal) - 1))]

    def line(start):
        played, b = [], start.copy(stack=False)
        for _ in range(draw(st.integers(1, 8))):
            options = list(b.legal_moves)
            if not options:
                break
            choice = options[draw(st.integers(0, len(options) - 1))]
            played.append(choice)
            b.push(choice)
        return played

    after = before.copy(stack=False)
    after.push(move)
    return before, move, line(after), line(before)


@settings(max_examples=300, deadline=None, derandomize=True, suppress_health_check=[HealthCheck.too_slow])
@given(random_case())
def test_random_positions_never_raise_and_never_give_both_motifs(case):
    if case is None:
        return
    before, move, pv, best = case
    hanging = hanging_piece.detect(before, move, BLUNDER, pv, None, best)
    fork = knight_fork.detect(before, move, BLUNDER, pv, None, best)
    assert hanging is None or fork is None
    if fork is not None:
        assert len(fork.targets) >= 2 and fork.material_lost >= 2 and fork.capture_ply in (3, 5)


# ---- the game-level double-counting rule (ADR 0006, "Double counting") ----


def fork_finding(ply: int) -> KnightForkFinding:
    """F2's fork as a finding at ``ply``."""
    return KnightForkFinding(
        ply=ply, motif="ALLOWED_KNIGHT_FORK", evidence_line_uci="d4e2 g1h1 e2c3 b2c3 d8f6",
        detector_version="knight-fork-0.1",
        facts=KnightForkFacts(
            fork_square="e2", knight_from="d4", gives_check=True,
            targets=[ForkTarget(piece="king", square="g1", defended=False),
                     ForkTarget(piece="queen", square="c3", defended=True)],
            captured=ForkCapture(piece="queen", square="c3"), capture_ply=3, material_lost=7, fork_type="ROYAL",
            moved_piece="queen", moved_from="b3", moved_to="c3", cause="WALKED_INTO",
        ),
    )


def hanging_finding(ply: int, piece: str = "queen", square: str = "c3") -> HangingPieceFinding:
    return HangingPieceFinding(
        ply=ply, motif="HANGING_PIECE", evidence_line_uci="e2c3 b2c3", detector_version="hanging-0.4",
        facts=HangingPieceFacts(piece=piece, square=square, captured_by="knight", material_lost=6,
                                moved_piece="king", moved_from="g1", moved_to="h1"),
    )


# The game as plies 1.. : 1. Qc3 Ne2+ 2. Kh1 Nxc3 (the fork played at ply 2).
PLAYED = moves("b3c3 d4e2 g1h1 e2c3")


class TestConsequences:
    def test_a_hanging_piece_that_is_a_target_of_the_fork_played_is_marked(self):
        [fork, hanging] = mark_consequences([fork_finding(1), hanging_finding(3)], PLAYED)
        assert hanging.facts.consequence_of_ply == 1
        assert hanging.detector_version == "hanging-0.4"  # decision (b)
        assert fork == fork_finding(1)

    def test_not_when_the_opponent_did_not_play_the_fork(self):
        other = moves("b3c3 a7a6 g1h1 e2c3")
        [_, hanging] = mark_consequences([fork_finding(1), hanging_finding(3)], other)
        assert hanging.facts.consequence_of_ply is None

    def test_not_for_a_piece_on_another_square(self):
        [_, hanging] = mark_consequences([fork_finding(1), hanging_finding(3, "rook", "a1")], PLAYED)
        assert hanging.facts.consequence_of_ply is None

    def test_only_the_users_next_move(self):
        [_, hanging] = mark_consequences([fork_finding(1), hanging_finding(5)], PLAYED + moves("b2c3 d8f6"))
        assert hanging.facts.consequence_of_ply is None

    def test_left_out_of_the_json_when_not_set(self):
        assert "consequenceOfPly" not in hanging_finding(3).model_dump(by_alias=True, exclude_none=True)["facts"]
        [_, marked] = mark_consequences([fork_finding(1), hanging_finding(3)], PLAYED)
        assert marked.model_dump(by_alias=True, exclude_none=True)["facts"]["consequenceOfPly"] == 1
