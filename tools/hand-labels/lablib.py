"""The pure parts of the hand labels (ADR 0009, test set 2): sample, blind files, label validation, scoring.

The split, the sample key and the Wilson interval are the ones of the puzzle harness (tools/detector-eval),
so both test sets use the same definitions. No I/O here; tests/test_lablib.py tests it.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "detector-eval"))
from evallib import SPLIT_KEY, sample_key, share, split_of, wilson  # noqa: E402,F401

SET = "real-games-2013-02"
# The three seeds of this set, recorded by name in the label file (ADR 0009, third amendment):
SAMPLE_SEED = "blindspot-labels-sample-v1"  # which positions are drawn
ORDER_SEED = "blindspot-labels-order-v1"  # the order the page shows them in
# SPLIT_KEY (from evallib, "blindspot-eval-v1") decides development or test, as for the puzzles.
# ADR 0009, third amendment: this set's development share is 50%, not the puzzles' 20%. With about 130
# positions, 20% left fewer than 10 development positions per precision cell.
DEVELOPMENT_SHARE = 0.50
UNSURE_FLAG_SHARE = 0.10  # ADR 0009, "Labelling protocol": more than 10% unsure in a cell is reported
# ADR 0009, "Labelling protocol": about 40 hanging-piece firings, 30 knight-fork firings, 60 mistakes without.
PLAN = {"HANGING_PIECE": 40, "ALLOWED_KNIGHT_FORK": 30, "recall": 60}
MOTIFS = ("HANGING_PIECE", "ALLOWED_KNIGHT_FORK")
QUESTIONS = {"HANGING_PIECE": "hangingPiece", "ALLOWED_KNIGHT_FORK": "knightFork"}
ANSWERS = ("yes", "no", "unsure")
# Reason tags for "no" and "unsure" (ADR 0009, amendment of 2026-12-06 in #140): the classes the
# development-split error analysis of the puzzles found, so a label tells "the detector is wrong" from
# "the rule leaves this out on purpose".
REASONS = ("mate", "laterInForcingLine", "beyondCap", "smallLoss", "other")
# The blind positions file and the page must never contain any of these (no verdict, no sample membership).
FORBIDDEN = ("motif", "detector", "verdict", "finding", "fired", "sample", "precision", "recall",
             "HANGING_PIECE", "ALLOWED_KNIGHT_FORK", "evidence", "facts", "consequence", "development")


def split(position_id: str) -> str:
    """This set's development or test split: ADR 0009's key, with this set's 50% development share."""
    return split_of(position_id, DEVELOPMENT_SHARE)


def population(games: list[dict]) -> dict:
    """The user's mistakes and blunders in the analysed games, and which of them a detector fired on."""
    positions, fired = [], {}
    analysed = [g for g in games if "error" not in g]
    for game in analysed:
        motif_at = {f["ply"]: f for f in game["findings"]}
        for m in game["mistakes"]:
            pid = f"{game['id']}:{m['ply']}"
            finding = motif_at.get(m["ply"])
            positions.append({"id": pid, "fen": m["fenBefore"], "moveUci": m["moveUci"], "moveSan": m["moveSan"],
                              "motif": finding["motif"] if finding else None,
                              "detectorVersion": finding["detectorVersion"] if finding else None})
            if finding:
                fired[finding["motif"]] = fired.get(finding["motif"], 0) + 1
    return {"games": len(analysed), "failedGames": len(games) - len(analysed), "positions": positions,
            "counts": {"mistakes": len(positions), "fired": {m: fired.get(m, 0) for m in MOTIFS},
                       "notFired": sum(1 for p in positions if p["motif"] is None)}}


def draw(pop: dict, seed: str = SAMPLE_SEED, plan: dict | None = None) -> list[dict]:
    """The labelling sample: per stratum, the positions with the smallest sha256(seed + ":" + id)."""
    plan = plan or PLAN
    strata = {"HANGING_PIECE": [], "ALLOWED_KNIGHT_FORK": [], "recall": []}
    for p in pop["positions"]:
        strata[p["motif"] or "recall"].append(p)
    drawn = []
    for stratum, size in plan.items():
        chosen = sorted(strata[stratum], key=lambda p: sample_key(seed, p["id"]))[:size]
        for p in chosen:
            drawn.append({**p, "stratum": stratum, "split": split(p["id"])})
    return drawn


def blind_positions(drawn: list[dict], order_seed: str = ORDER_SEED) -> dict:
    """What the labelling page loads: position, move and order only. Shuffled across strata by a seeded hash."""
    ordered = sorted(drawn, key=lambda p: sample_key(order_seed, p["id"]))
    return {"set": SET, "orderSeed": order_seed,
            "positions": [{"id": p["id"], "fen": p["fen"], "moveUci": p["moveUci"], "moveSan": p["moveSan"],
                           "order": i + 1} for i, p in enumerate(ordered)]}


def verdict_file(drawn: list[dict], pop: dict, seed: str, detectors: dict, engine: dict) -> dict:
    """What only the scoring script reads: the stratum, the detector verdict and the split of each position."""
    return {"set": SET, "sampleSeed": seed, "splitKey": SPLIT_KEY, "developmentShare": DEVELOPMENT_SHARE,
            "plan": PLAN, "detectors": detectors, "engine": engine,
            "population": {"games": pop["games"], "failedGames": pop["failedGames"], **pop["counts"]},
            "positions": [{"id": p["id"], "stratum": p["stratum"], "motif": p["motif"],
                           "detectorVersion": p["detectorVersion"], "split": p["split"]} for p in drawn]}


def leaks(text: str) -> list[str]:
    """Forbidden words in a blind file or the page's code (case-insensitive)."""
    lowered = text.lower()
    return [word for word in FORBIDDEN if word.lower() in lowered]


def label_file(blind: dict, labels: dict, labeller_id: str) -> dict:
    """The label file in ADR 0009's format, from the blind file and the saved answers, in page order.

    The three seeds are named separately (third amendment). The sample seed and the split key come from this
    module, not from the blind file: the page never sees which sample or split a position is in.
    """
    by_id = {p["id"]: p for p in blind["positions"]}
    out = {"set": SET, "sampleSeed": SAMPLE_SEED, "splitKey": SPLIT_KEY, "orderSeed": blind["orderSeed"],
           "positions": []}
    for pid, label in sorted(labels.items(), key=lambda kv: by_id[kv[0]]["order"]):
        p = by_id[pid]
        out["positions"].append({"id": pid, "fen": p["fen"], "moveUci": p["moveUci"], "label": {
            "labeller": {"type": "human", "id": labeller_id}, "answers": label["answers"],
            "reasons": label.get("reasons", {}), "note": label.get("note", ""), "order": p["order"],
            "labelledAt": label["labelledAt"]}})
    return out


def validate(labels: dict) -> list[str]:
    """Errors in a label file (ADR 0009, "Label file format", with the reason tags); empty when valid."""
    errors = []
    for key in ("set", "sampleSeed", "splitKey", "orderSeed", "positions"):
        if key not in labels:
            errors.append(f"missing '{key}'")
    for i, p in enumerate(labels.get("positions", [])):
        where = f"positions[{i}] ({p.get('id', '?')})"
        for key in ("id", "fen", "moveUci", "label"):
            if key not in p:
                errors.append(f"{where}: missing '{key}'")
        label = p.get("label", {})
        labeller = label.get("labeller", {})
        if labeller.get("type") not in ("human", "llm"):
            errors.append(f"{where}: labeller.type must be 'human' or 'llm'")
        if labeller.get("type") == "llm" and not (labeller.get("model") and labeller.get("prompt_version")):
            errors.append(f"{where}: an llm labeller needs 'model' and 'prompt_version'")
        answers = label.get("answers", {})
        for question in QUESTIONS.values():
            if answers.get(question) not in ANSWERS:
                errors.append(f"{where}: answers.{question} must be one of {', '.join(ANSWERS)}")
        for question, tags in label.get("reasons", {}).items():
            if question not in QUESTIONS.values():
                errors.append(f"{where}: reasons for an unknown question '{question}'")
                continue
            if answers.get(question) == "yes" and tags:
                errors.append(f"{where}: reasons are only for 'no' or 'unsure' ({question})")
            for tag in tags:
                if tag not in REASONS:
                    errors.append(f"{where}: unknown reason '{tag}'")
        for key in ("order", "labelledAt"):
            if key not in label:
                errors.append(f"{where}: label is missing '{key}'")
    return errors


def recall(fired: int, not_fired: int, precision: tuple[int, int], rate: tuple[int, int]) -> dict:
    """ADR 0009: recall = F × p / (F × p + U × q), with the conservative interval from the Wilson bounds.

    ``precision`` and ``rate`` are (k, n): TP of TP + FP, and the share q of the recall sample labelled as
    the motif. The low bound uses p's low and q's high bound, the high bound the other way round.
    """
    (tp, n_p), (k_q, n_q) = precision, rate
    if n_p == 0 or n_q == 0:
        return {"point": None, "low": None, "high": None}

    def value(p: float, q: float) -> float | None:
        denominator = fired * p + not_fired * q
        return None if denominator == 0 else fired * p / denominator

    p_low, p_high = wilson(tp, n_p)
    q_low, q_high = wilson(k_q, n_q)
    return {"point": value(tp / n_p, k_q / n_q), "low": value(p_low, q_high), "high": value(p_high, q_low)}


def over_unsure_share(unsure: int, cell: int) -> bool:
    """ADR 0009: a cell is flagged when more than 10% of its labelled positions are "unsure"."""
    return cell > 0 and unsure / cell > UNSURE_FLAG_SHARE


def unsure_text(unsure: int, flagged: bool) -> str:
    return f"unsure {unsure}" + (" (more than 10% unsure)" if flagged else "")


def score(labels: dict, verdicts: dict, split: str) -> dict:
    """Precision and recall per motif on one split. Human labels only; unsure answers left out and counted."""
    by_id = {p["id"]: p for p in verdicts["positions"]}
    human = [p for p in labels["positions"] if p["label"]["labeller"]["type"] == "human"]
    mine = [p for p in human if by_id.get(p["id"], {}).get("split") == split]
    both_yes = sorted(p["id"] for p in mine
                      if all(p["label"]["answers"][q] == "yes" for q in QUESTIONS.values()))
    out = {"split": split, "labelled": len(mine), "bothYes": both_yes, "motifs": {}}
    pop = verdicts["population"]
    for motif, question in QUESTIONS.items():
        fired = [p for p in mine if by_id[p["id"]]["stratum"] == motif and p["id"] not in both_yes]
        rest = [p for p in mine if by_id[p["id"]]["stratum"] == "recall" and p["id"] not in both_yes]
        tp = sum(1 for p in fired if p["label"]["answers"][question] == "yes")
        fp = sum(1 for p in fired if p["label"]["answers"][question] == "no")
        k_q = sum(1 for p in rest if p["label"]["answers"][question] == "yes")
        n_q = sum(1 for p in rest if p["label"]["answers"][question] in ("yes", "no"))
        out["motifs"][motif] = {
            "tp": tp, "fp": fp, "unsureFired": len(fired) - tp - fp,
            "unsureFiredOver10": over_unsure_share(len(fired) - tp - fp, len(fired)),
            "recallYes": k_q, "recallNo": n_q - k_q, "unsureRecall": len(rest) - n_q,
            "unsureRecallOver10": over_unsure_share(len(rest) - n_q, len(rest)),
            "recall": recall(pop["fired"][motif], pop["notFired"], (tp, tp + fp), (k_q, n_q)),
        }
    return out


def markdown(result: dict, verdicts: dict) -> str:
    """The scoring report, with counts next to every percentage."""
    pop = verdicts["population"]
    lines = [f"# Hand labels, {verdicts['set']}: {result['split']} split", "",
             f"Population: {pop['games']} games, {pop['mistakes']} mistakes and blunders of the user; a detector fired "
             f"on {pop['fired']['HANGING_PIECE']} (hanging piece) and {pop['fired']['ALLOWED_KNIGHT_FORK']} (knight "
             f"fork), on {pop['notFired']} nothing fired.", "",
             f"Labelled on this split: {result['labelled']}. Labelled yes to both questions (counted for neither): "
             f"{len(result['bothYes'])}{': ' + ', '.join(result['bothYes']) if result['bothYes'] else ''}.", "",
             "| Detector | Precision | Share of mistakes without a finding that are this motif | Recall (conservative 95% interval) |",
             "|---|---|---|---|"]
    for motif, m in result["motifs"].items():
        r = m["recall"]
        # ADR 0009, "Metrics": below 10 in a cell, counts only. Recall rests on both precision and q.
        few = m["tp"] + m["fp"] < 10 or m["recallYes"] + m["recallNo"] < 10
        rec = ("too few to estimate" if few or r["point"] is None or r["low"] is None or r["high"] is None
               else f"{100 * r['point']:.0f}% ({100 * r['low']:.0f}–{100 * r['high']:.0f}%)")
        version = verdicts["detectors"].get(motif, motif)
        lines.append(f"| `{version}` | {share(m['tp'], m['tp'] + m['fp'])}; "
                     f"{unsure_text(m['unsureFired'], m['unsureFiredOver10'])} | "
                     f"{share(m['recallYes'], m['recallYes'] + m['recallNo'])}; "
                     f"{unsure_text(m['unsureRecall'], m['unsureRecallOver10'])} | {rec} |")
    return "\n".join(lines) + "\n"
