"""The pure parts of the detector evaluation (ADR 0009). Run with the README's command; not part of CI,
like tools/demo-data."""

import sys
from pathlib import Path

import chess
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evallib import (  # noqa: E402
    classify_puzzle,
    first_solution_move_captures,
    forking_piece,
    one_move_game,
    sample_key,
    share,
    split_of,
    theme_category,
    wilson,
)
from report import build_report, classes, with_first_move_captures  # noqa: E402

# Three knight-fork puzzles (ADR 0009, amendment of 2026-12-07): in each, Moves[0] ...h6 is the mistake and
# the solver's Nb5-c7+ forks the king on e8 and the rook on a8.
FORK_TAKES = ("r3k3/2b4p/8/1N6/8/8/6P1/6K1 b - - 0 1", "h7h6 b5c7")  # the forking move takes the bishop on c7
EARLIER_TAKES = ("r3k3/p6p/8/1N6/8/7b/6P1/6K1 b - - 0 1", "h7h6 g2h3 a7a6 b5c7")  # gxh3 takes a bishop first
NEITHER = ("r3k3/p6p/8/1N6/8/8/6P1/6K1 b - - 0 1", "h7h6 b5c7")  # a quiet fork, nothing taken
EARLIER_TAKES_PAWN = ("r3k3/p6p/8/1N6/8/7p/6P1/6K1 b - - 0 1", "h7h6 g2h3 a7a6 b5c7")  # gxh3 takes a pawn


class TestExpectedDifference:
    @pytest.mark.parametrize(("puzzle", "fork_takes", "first_takes"), [
        (FORK_TAKES, True, True),       # the forking move is the first solution move and takes a piece
        (EARLIER_TAKES, False, True),   # a piece is taken before the fork: newly counted by the amendment
        (NEITHER, False, False),
        (EARLIER_TAKES_PAWN, False, False),  # a pawn is not a piece for rule 2
    ])
    def test_the_forking_move_and_the_first_solution_move(self, puzzle, fork_takes, first_takes):
        fen, moves = puzzle
        assert classify_puzzle(fen, moves, "fork") == {"category": "knightFork", "forkCapturesPiece": fork_takes}
        assert first_solution_move_captures(fen, moves) is first_takes

    def test_a_short_or_illegal_line_takes_nothing(self):
        assert not first_solution_move_captures(NEITHER[0], "h7h6")
        assert not first_solution_move_captures(NEITHER[0], "h7h6 b5b8")

    @pytest.mark.parametrize(("puzzle", "row"), [
        (FORK_TAKES, "hangingByRule2"), (EARLIER_TAKES, "hangingByRule2"), (NEITHER, "hangingPiece"),
        (EARLIER_TAKES_PAWN, "hangingPiece")])
    def test_a_hanging_piece_finding_is_the_expected_difference_in_both_capture_cases(self, puzzle, row):
        fen, moves = puzzle
        sample = {"puzzles": [{"id": "p", "fen": fen, "moves": moves}]}
        result = {"id": "p", "category": "knightFork", "classification": "BLUNDER",
                  "forkCapturesPiece": classify_puzzle(fen, moves, "fork")["forkCapturesPiece"],
                  "findings": [{"motif": "HANGING_PIECE"}]}
        assert list(classes(with_first_move_captures([result], sample), "knightFork")) == [row]


class TestWilson:
    @pytest.mark.parametrize(
        ("k", "n", "low", "high"),
        [
            # Reference values (statsmodels proportion_confint(method="wilson"), rounded to 4 places).
            (31, 50, 0.4815, 0.7414),
            (0, 10, 0.0, 0.2775),
            (10, 10, 0.7225, 1.0),
            (1, 2, 0.0945, 0.9055),
            (400, 400, 0.9905, 1.0),
        ],
    )
    def test_known_values(self, k, n, low, high):
        got = wilson(k, n)
        assert got[0] == pytest.approx(low, abs=1e-4)
        assert got[1] == pytest.approx(high, abs=1e-4)

    def test_no_trials(self):
        assert wilson(0, 0) == (0.0, 0.0)

    def test_share_gives_counts_and_the_interval_and_only_counts_below_10(self):
        assert share(31, 50) == "31 of 50 (62%, 95% CI 48–74%)"
        assert share(3, 9) == "3 of 9 (too few to estimate)"


class TestSplit:
    def test_the_split_is_stable_and_has_about_20_percent_development(self):
        ids = [f"p{i:05d}" for i in range(20_000)]
        first = [split_of(i) for i in ids]
        assert first == [split_of(i) for i in ids]
        share_dev = first.count("development") / len(ids)
        assert 0.19 < share_dev < 0.21

    def test_known_assignments_never_change(self):
        # Pinned real puzzle ids: a change of the split key or the share would move them and fail here.
        ids = ("00008", "0000D", "00AEM", "00AVR", "00BKa", "00Ahb", "00B0E", "00Bxo")
        assert [split_of(i) for i in ids] == [
            "test", "development", "development", "test", "test", "development", "development", "test"]

    def test_the_sample_order_does_not_depend_on_the_split(self):
        # The sample uses its own seed: drawing the smallest sample keys must not pick only development ids.
        ids = [f"p{i:05d}" for i in range(5_000)]
        first = sorted(ids, key=lambda i: sample_key("blindspot-eval-sample-v1", i))[:1000]
        assert 0.15 < sum(split_of(i) == "development" for i in first) / 1000 < 0.25

    def test_same_seed_same_order(self):
        assert sample_key("s", "abc") == sample_key("s", "abc") != sample_key("t", "abc")


class TestForkingPiece:
    def test_a_knight_fork_of_king_and_rook(self):
        # Black to solve: ...Nc2+ forks the king on e1 and the rook on a1.
        board = chess.Board("4k3/8/8/8/3n4/8/8/R3K3 b - - 0 1")
        assert forking_piece(board, [chess.Move.from_uci("d4c2")]) == ("knight", chess.Move.from_uci("d4c2"))

    def test_a_queen_fork(self):
        # ...Qd4+ attacks the king on g1 and the rook on a1 along the two diagonals.
        board = chess.Board("3qk3/8/8/8/8/8/8/R5K1 b - - 0 1")
        assert forking_piece(board, [chess.Move.from_uci("d8d4")]) == ("queen", chess.Move.from_uci("d8d4"))

    def test_a_single_attack_is_no_fork(self):
        board = chess.Board("4k3/8/8/8/3n4/8/8/4K3 b - - 0 1")
        assert forking_piece(board, [chess.Move.from_uci("d4c2")]) is None

    def test_only_the_solvers_moves_count(self):
        # The second move (White's reply) would fork, but it is not the solver's.
        board = chess.Board("4k3/8/8/8/8/8/8/R3K3 b - - 0 1")
        assert forking_piece(board, [chess.Move.from_uci("e8d8"), chess.Move.from_uci("a1a8")]) is None


class TestCategories:
    def test_by_theme(self):
        assert theme_category({"hangingPiece", "short"}) == "hangingPiece"
        assert theme_category({"fork", "middlegame"}) == "fork"
        assert theme_category({"mate"}) == "neither"
        assert theme_category({"fork", "hangingPiece"}) is None

    def test_a_knight_fork_puzzle_and_whether_the_forking_move_takes_a_piece(self):
        # Moves[0] ...h6 (the mistake), then the solver's Nc7+ forks the king on e8 and the rook on a8.
        quiet = classify_puzzle("r3k3/7p/8/3N4/8/8/8/4K3 b - - 0 1", "h7h6 d5c7", "fork")
        assert quiet == {"category": "knightFork", "forkCapturesPiece": False}
        # The same fork taking a bishop on c7: a hanging piece by our rule 2, an expected difference.
        takes = classify_puzzle("r3k3/2b4p/8/3N4/8/8/8/4K3 b - - 0 1", "h7h6 d5c7", "fork")
        assert takes == {"category": "knightFork", "forkCapturesPiece": True}

    def test_a_fork_by_another_piece_is_not_a_knight_fork(self):
        # Qa4+ forks the king and the rook: a queen fork.
        assert classify_puzzle("r3k3/7p/8/8/8/8/8/3QK3 b - - 0 1", "h7h6 d1a4", "fork") is None


def test_one_move_game_from_the_fen_with_the_mover_as_the_user():
    pgn, user = one_move_game("r6k/pp2r2p/4Rp1Q/3p4/8/1N1P2R1/PqP2bPP/7K b - - 0 24", "f2g3")
    assert user == "BLACK"
    assert '[FEN "r6k/pp2r2p/4Rp1Q/3p4/8/1N1P2R1/PqP2bPP/7K b - - 0 24"]' in pgn
    assert pgn.endswith("24... Bxg3 1/2-1/2")


def _entry(i, category, classification="BLUNDER", motif=None, rule2=False, error=None):
    e = {"id": f"x{i}", "category": category, "forkCapturesPiece": rule2}
    if error:
        e["error"] = error
    else:
        e["classification"] = classification
        e["findings"] = [{"motif": motif}] if motif else []
    return e


RECORD = {"split": "development", "date": "2026-12-06T12:00:00+00:00", "commit": "abc123def4567890", "dirty": False,
          "detectors": {"HANGING_PIECE": "hanging-0.4", "ALLOWED_KNIGHT_FORK": "knight-fork-0.1"},
          "engine": {"name": "Stockfish", "version": "19", "depth": 16, "threads": 1, "hashMb": 64},
          "sampleSeed": "s", "perCategory": 2000, "splitKey": "k", "puzzleFileSha256": "f",
          "seconds": 1.0, "secondsPerPosition": 0.1, "errors": 1}


class TestReport:
    def test_classes_put_rule_2_and_rule_1_in_their_own_rows(self):
        entries = [_entry(1, "knightFork", motif="HANGING_PIECE", rule2=True),
                   _entry(2, "knightFork", motif="HANGING_PIECE"),
                   _entry(3, "knightFork", classification="GOOD"),
                   _entry(4, "knightFork", motif="ALLOWED_KNIGHT_FORK"),
                   _entry(5, "knightFork", error="URLError: down")]
        c = classes(entries, "knightFork")
        assert {k: [e["id"] for e in v] for k, v in c.items()} == {
            "hangingByRule2": ["x1"], "hangingPiece": ["x2"], "notAMistake": ["x3"], "knightFork": ["x4"],
            "failed": ["x5"]}

    def test_wording_counts_and_disagreement_ids(self):
        results = ([_entry(i, "hangingPiece", motif="HANGING_PIECE") for i in range(12)]
                   + [_entry(12, "hangingPiece"), _entry(13, "hangingPiece", error="HTTPError: 422")]
                   + [_entry(20 + i, "neither") for i in range(10)]
                   + [_entry(40 + i, "knightFork", motif="ALLOWED_KNIGHT_FORK") for i in range(10)])
        text = build_report(RECORD, results)
        assert "Agreement with Lichess themes" in text
        lowered = text.lower()
        for word in ("accuracy", "precision", "recall"):
            assert lowered.count(word) == 1  # only in "not accuracy, precision or recall"
        assert "| of those: `HANGING_PIECE`: **agreement with the theme** | 12 of 13 (92%, 95% CI 67–99%) |" in text
        assert "| Analysis failed | 1 of 14 (7%, 95% CI 1–31%) |" in text
        assert "none (1): x12" in text and "failed (1): x13" in text

    def test_the_test_split_lists_no_ids(self):
        record = {**RECORD, "split": "test"}
        assert "Disagreements" not in build_report(record, [_entry(1, "neither")])
