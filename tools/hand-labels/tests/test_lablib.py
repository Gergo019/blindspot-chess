"""The pure parts of the hand labels (ADR 0009, test set 2). Run with the README's command; not part of CI,
like tools/demo-data and tools/detector-eval."""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from lablib import (  # noqa: E402
    PLAN,
    blind_positions,
    draw,
    leaks,
    markdown,
    population,
    recall,
    score,
    split_of,
    validate,
    verdict_file,
)

FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def game(gid, mistakes, findings=()):
    return {"id": gid, "engine": {"name": "Stockfish"},
            "mistakes": [{"ply": p, "fenBefore": FEN, "moveUci": "e2e4", "moveSan": "e4", "classification": "BLUNDER"}
                         for p in mistakes],
            "findings": [{"ply": p, "motif": m, "detectorVersion": v} for p, m, v in findings]}


GAMES = [game(f"g{i:03d}", [5, 9, 13],
              [(5, "HANGING_PIECE", "hanging-0.4")] + ([(9, "ALLOWED_KNIGHT_FORK", "knight-fork-0.1")] if i % 4 == 0 else []))
         for i in range(120)] + [{"id": "bad", "error": "HTTPError: 422"}]


class TestSample:
    def test_population_counts_mistakes_and_firings(self):
        pop = population(GAMES)
        assert pop["games"] == 120 and pop["failedGames"] == 1
        assert pop["counts"] == {"mistakes": 360, "fired": {"HANGING_PIECE": 120, "ALLOWED_KNIGHT_FORK": 30},
                                 "notFired": 210}

    def test_the_draw_is_deterministic_follows_the_plan_and_splits_by_the_adr_hash(self):
        pop = population(GAMES)
        first, again = draw(pop, "seed"), draw(pop, "seed")
        assert first == again
        assert draw(pop, "other seed") != first
        sizes = {s: sum(1 for p in first if p["stratum"] == s) for s in PLAN}
        assert sizes == {"HANGING_PIECE": 40, "ALLOWED_KNIGHT_FORK": 30, "recall": 60}
        assert all(p["split"] == split_of(p["id"]) for p in first)

    def test_a_short_stratum_gives_what_there_is(self):
        pop = population([game("x", [5], [(5, "ALLOWED_KNIGHT_FORK", "knight-fork-0.1")])])
        assert [p["stratum"] for p in draw(pop, "s")] == ["ALLOWED_KNIGHT_FORK"]


class TestBlindness:
    def test_the_blind_file_has_position_move_and_order_only(self):
        blind = blind_positions(draw(population(GAMES), "seed"), "order")
        assert set(blind) == {"set", "orderSeed", "positions"}
        assert {key for p in blind["positions"] for key in p} == {"id", "fen", "moveUci", "moveSan", "order"}
        assert leaks(json.dumps(blind)) == []

    def test_the_order_mixes_the_strata(self):
        drawn = draw(population(GAMES), "seed")
        stratum = {p["id"]: p["stratum"] for p in drawn}
        ordered = [stratum[p["id"]] for p in blind_positions(drawn, "order")["positions"]]
        # Not grouped: the first 30 positions hold more than one stratum.
        assert len(set(ordered[:30])) > 1

    def test_the_page_never_mentions_a_verdict_or_a_stratum(self):
        for name in ("index.html", "app.js", "style.css"):
            assert leaks((HERE / "page" / name).read_text(encoding="utf-8")) == [], name

    def test_the_leak_check_finds_a_planted_field(self):
        assert leaks('{"motif": "HANGING_PIECE"}') == ["motif", "HANGING_PIECE"]

    def test_the_verdict_file_keeps_what_the_scoring_needs(self):
        pop = population(GAMES)
        v = verdict_file(draw(pop, "seed"), pop, "seed", {}, {})
        assert v["population"]["fired"]["HANGING_PIECE"] == 120 and v["population"]["notFired"] == 210
        assert {key for p in v["positions"] for key in p} == {"id", "stratum", "motif", "detectorVersion", "split"}


def label(pid, hanging, fork, labeller=None, reasons=None):
    return {"id": pid, "fen": FEN, "moveUci": "e2e4",
            "label": {"labeller": labeller or {"type": "human", "id": "gergo"},
                      "answers": {"hangingPiece": hanging, "knightFork": fork}, "reasons": reasons or {},
                      "note": "", "order": 1, "labelledAt": "2026-12-06T12:00:00Z"}}


class TestValidation:
    def test_a_valid_file(self):
        assert validate({"set": "s", "seed": "o", "positions": [
            label("a:1", "no", "no", reasons={"hangingPiece": ["mate"], "knightFork": []})]}) == []

    @pytest.mark.parametrize(("position", "message"), [
        (label("a:1", "maybe", "no"), "answers.hangingPiece"),
        (label("a:1", "yes", "no", labeller={"type": "robot"}), "labeller.type"),
        (label("a:1", "yes", "no", labeller={"type": "llm", "model": "m"}), "prompt_version"),
        (label("a:1", "yes", "no", reasons={"hangingPiece": ["mate"]}), "only for 'no' or 'unsure'"),
        (label("a:1", "no", "no", reasons={"knightFork": ["guess"]}), "unknown reason"),
    ])
    def test_errors(self, position, message):
        errors = validate({"set": "s", "seed": "o", "positions": [position]})
        assert any(message in e for e in errors), errors


class TestScoring:
    def test_recall_against_a_hand_computed_example(self):
        # F = 100 fired, U = 900 not; precision 8 of 10; 2 of 40 recall-sample positions are the motif.
        # recall = 100 × 0.8 / (100 × 0.8 + 900 × 0.05) = 80 / 125 = 0.64. Bounds from the Wilson bounds
        # (8/10: 0.4902–0.9433; 2/40: 0.0138–0.1650): low = 100 × 0.4902 / (100 × 0.4902 + 900 × 0.1650),
        # high = 100 × 0.9433 / (100 × 0.9433 + 900 × 0.0138).
        r = recall(100, 900, (8, 10), (2, 40))
        assert r["point"] == pytest.approx(0.64)
        assert r["low"] == pytest.approx(0.2481, abs=1e-4)
        assert r["high"] == pytest.approx(0.8835, abs=1e-4)

    def test_no_labels_no_estimate(self):
        assert recall(10, 10, (0, 0), (1, 5)) == {"point": None, "low": None, "high": None}

    def test_score_counts_per_motif_leaves_out_unsure_both_yes_other_splits_and_llm_labels(self):
        verdicts = {"set": "s", "detectors": {"HANGING_PIECE": "hanging-0.4", "ALLOWED_KNIGHT_FORK": "knight-fork-0.1"},
                    "population": {"games": 10, "mistakes": 30, "fired": {"HANGING_PIECE": 10, "ALLOWED_KNIGHT_FORK": 2},
                                   "notFired": 18},
                    "positions": [{"id": "h1", "stratum": "HANGING_PIECE", "split": "development"},
                                  {"id": "h2", "stratum": "HANGING_PIECE", "split": "development"},
                                  {"id": "h3", "stratum": "HANGING_PIECE", "split": "development"},
                                  {"id": "h4", "stratum": "HANGING_PIECE", "split": "test"},
                                  {"id": "f1", "stratum": "ALLOWED_KNIGHT_FORK", "split": "development"},
                                  {"id": "r1", "stratum": "recall", "split": "development"},
                                  {"id": "r2", "stratum": "recall", "split": "development"},
                                  {"id": "r3", "stratum": "recall", "split": "development"},
                                  {"id": "r4", "stratum": "recall", "split": "development"}]}
        labels = {"set": "s", "seed": "o", "positions": [
            label("h1", "yes", "no"), label("h2", "no", "no"), label("h3", "unsure", "no"),
            label("h4", "no", "no"),                       # test split: not counted
            label("f1", "yes", "yes"),                     # both yes: counted for neither
            label("r1", "yes", "no"), label("r2", "no", "no"), label("r3", "no", "unsure"),
            label("r4", "yes", "yes", labeller={"type": "llm", "model": "m", "prompt_version": "1"}),  # llm: ignored
        ]}
        result = score(labels, verdicts, "development")
        hanging, fork = result["motifs"]["HANGING_PIECE"], result["motifs"]["ALLOWED_KNIGHT_FORK"]
        assert (hanging["tp"], hanging["fp"], hanging["unsureFired"]) == (1, 1, 1)
        assert (hanging["recallYes"], hanging["recallNo"], hanging["unsureRecall"]) == (1, 2, 0)
        assert (fork["tp"], fork["fp"]) == (0, 0)
        assert (fork["recallYes"], fork["recallNo"], fork["unsureRecall"]) == (0, 2, 1)
        assert result["bothYes"] == ["f1"]
        assert result["labelled"] == 7  # human labels on the development split: h1-h3, f1, r1-r3
        text = markdown(result, verdicts)
        assert "| `hanging-0.4` | 1 of 2 (too few to estimate); unsure 1 |" in text
        assert "f1" in text
        # Recall rests on fewer than 10 labels on both sides here: no estimate, as ADR 0009 says.
        assert text.count("| too few to estimate |") == 2
