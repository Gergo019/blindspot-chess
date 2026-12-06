"""The pure parts of the hand labels (ADR 0009, test set 2). Run with the README's command; not part of CI,
like tools/demo-data and tools/detector-eval."""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from lablib import (  # noqa: E402
    ORDER_SEED,
    PLAN,
    SAMPLE_SEED,
    SPLIT_KEY,
    blind_positions,
    draw,
    label_file,
    leaks,
    markdown,
    over_unsure_share,
    population,
    recall,
    score,
    split,
    split_of,
    validate,
    verdict_file,
)

FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
HEAD = {"set": "s", "sampleSeed": "a", "splitKey": "b", "orderSeed": "c"}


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
        assert all(p["split"] == split(p["id"]) for p in first)

    def test_this_set_splits_half_and_half_the_puzzles_keep_20_percent(self):
        # ADR 0009, third amendment: a per-set share with the same key.
        ids = [f"g{i:05d}:{i % 90}" for i in range(2000)]
        assert 0.45 < sum(split(i) == "development" for i in ids) / 2000 < 0.55
        assert 0.15 < sum(split_of(i) == "development" for i in ids) / 2000 < 0.25
        # Same key: every position that is development at 20% stays development at 50%.
        assert all(split(i) == "development" for i in ids if split_of(i) == "development")

    def test_the_share_changes_the_split_but_not_which_positions_are_drawn(self):
        pop = population(GAMES)
        drawn = draw(pop, "seed")
        assert {p["id"] for p in drawn} == {p["id"] for p in draw(pop, "seed")}
        assert [p["split"] for p in drawn] == [split_of(p["id"], 0.5) for p in drawn]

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


class TestLabelFile:
    def test_the_export_names_all_three_seeds_with_the_real_values(self):
        blind = blind_positions(draw(population(GAMES), SAMPLE_SEED))
        first = blind["positions"][0]
        saved = {first["id"]: {"answers": {"hangingPiece": "no", "knightFork": "unsure"},
                               "reasons": {"knightFork": ["beyondCap"]}, "labelledAt": "2026-12-06T12:00:00Z"}}
        out = label_file(blind, saved, "gergo")
        assert out["sampleSeed"] == SAMPLE_SEED == "blindspot-labels-sample-v1"
        assert out["splitKey"] == SPLIT_KEY == "blindspot-eval-v1"
        assert out["orderSeed"] == ORDER_SEED == "blindspot-labels-order-v1"
        assert "seed" not in out
        assert out["positions"][0]["label"]["labeller"] == {"type": "human", "id": "gergo"}
        assert out["positions"][0]["label"]["order"] == 1
        assert validate(out) == []

    @pytest.mark.parametrize("missing", ["sampleSeed", "splitKey", "orderSeed"])
    def test_a_file_without_one_of_the_seeds_is_invalid(self, missing):
        head = {k: v for k, v in HEAD.items() if k != missing}
        assert f"missing '{missing}'" in validate({**head, "positions": []})


class TestValidation:
    def test_a_valid_file(self):
        assert validate({**HEAD, "positions": [
            label("a:1", "no", "no", reasons={"hangingPiece": ["mate"], "knightFork": []})]}) == []

    @pytest.mark.parametrize(("position", "message"), [
        (label("a:1", "maybe", "no"), "answers.hangingPiece"),
        (label("a:1", "yes", "no", labeller={"type": "robot"}), "labeller.type"),
        (label("a:1", "yes", "no", labeller={"type": "llm", "model": "m"}), "prompt_version"),
        (label("a:1", "yes", "no", reasons={"hangingPiece": ["mate"]}), "only for 'no' or 'unsure'"),
        (label("a:1", "no", "no", reasons={"knightFork": ["guess"]}), "unknown reason"),
    ])
    def test_errors(self, position, message):
        errors = validate({**HEAD, "positions": [position]})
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
        labels = {**HEAD, "positions": [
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
        # 1 of the 3 hanging-piece firings is unsure (33%): flagged.
        assert "| `hanging-0.4` | 1 of 2 (too few to estimate); unsure 1 (more than 10% unsure) |" in text
        assert "f1" in text
        # Recall rests on fewer than 10 labels on both sides here: no estimate, as ADR 0009 says.
        assert text.count("| too few to estimate |") == 2


def unsure_cell(n_cell, n_unsure):
    """A development split with n_cell hanging-piece firings, n_unsure of them labelled unsure, and as many
    recall positions labelled the same way."""
    positions, labels = [], []
    for stratum in ("HANGING_PIECE", "recall"):
        for i in range(n_cell):
            pid = f"{stratum}{i}"
            positions.append({"id": pid, "stratum": stratum, "split": "development"})
            labels.append(label(pid, "unsure" if i < n_unsure else "no", "no"))
    verdicts = {"set": "s", "detectors": {}, "positions": positions,
                "population": {"games": 1, "mistakes": 1, "fired": {"HANGING_PIECE": 1, "ALLOWED_KNIGHT_FORK": 0},
                               "notFired": 1}}
    return {**HEAD, "positions": labels}, verdicts


class TestUnsureFlag:
    def test_the_threshold_is_more_than_10_percent(self):
        assert not over_unsure_share(0, 0)
        assert not over_unsure_share(1, 10)   # exactly 10%: not more than
        assert over_unsure_share(2, 19)       # 10.5%

    def test_a_cell_just_under_the_threshold_is_not_flagged(self):
        labels, verdicts = unsure_cell(11, 1)  # 9.1% unsure
        m = score(labels, verdicts, "development")["motifs"]["HANGING_PIECE"]
        assert (m["unsureFired"], m["unsureFiredOver10"]) == (1, False)
        assert (m["unsureRecall"], m["unsureRecallOver10"]) == (1, False)
        assert "more than 10% unsure" not in markdown(score(labels, verdicts, "development"), verdicts)

    def test_a_cell_just_over_the_threshold_is_flagged_in_the_output_and_the_report(self):
        labels, verdicts = unsure_cell(9, 1)  # 11.1% unsure
        result = score(labels, verdicts, "development")
        m = result["motifs"]["HANGING_PIECE"]
        assert (m["unsureFired"], m["unsureFiredOver10"]) == (1, True)
        assert (m["unsureRecall"], m["unsureRecallOver10"]) == (1, True)
        row = next(line for line in markdown(result, verdicts).splitlines() if "HANGING_PIECE" in line)
        assert row.count("unsure 1 (more than 10% unsure)") == 2
