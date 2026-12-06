"""Write the markdown report of a puzzle run (ADR 0009, test set 1): agreement with Lichess themes.

The results are never called accuracy, precision or recall: Lichess's themes are rule-based tags, not ground
truth. Every share has its counts and a Wilson 95% interval (below 10: counts only). For the development
split the report also lists the puzzle ids of each disagreement class, for the error analysis; for the test
split it does not (error analysis is done on the development set only).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evallib import CATEGORIES, share  # noqa: E402

FLAGGED = ("MISTAKE", "BLUNDER")
TITLES = {"hangingPiece": "Lichess theme `hangingPiece`",
          "knightFork": "Lichess theme `fork`, forking piece a knight",
          "neither": "Neither `hangingPiece` nor `fork`"}


def motifs(entry: dict) -> set[str]:
    return {f["motif"] for f in entry.get("findings", [])}


def classes(entries: list[dict], category: str) -> dict[str, list[dict]]:
    """Every analysed puzzle of a category in exactly one class (the rows of the table)."""
    out: dict[str, list[dict]] = {}

    def add(name: str, e: dict) -> None:
        out.setdefault(name, []).append(e)

    for e in entries:
        if "error" in e:
            add("failed", e)
        elif e["classification"] not in FLAGGED:
            add("notAMistake", e)
        elif category == "knightFork" and "HANGING_PIECE" in motifs(e) and e["forkCapturesPiece"]:
            add("hangingByRule2", e)
        elif "ALLOWED_KNIGHT_FORK" in motifs(e):
            add("knightFork", e)
        elif "HANGING_PIECE" in motifs(e):
            add("hangingPiece", e)
        else:
            add("none", e)
    return out


ROWS = {
    "hangingPiece": [("hangingPiece", "`HANGING_PIECE`: **agreement with the theme**"),
                     ("knightFork", "`ALLOWED_KNIGHT_FORK`"), ("none", "no finding")],
    "knightFork": [("knightFork", "`ALLOWED_KNIGHT_FORK`: **agreement with the theme**"),
                   ("hangingByRule2", "`HANGING_PIECE`, the forking move takes a piece: expected difference (rule 2)"),
                   ("hangingPiece", "`HANGING_PIECE`, other"), ("none", "no finding")],
    "neither": [("none", "no finding: **agreement with the themes**"),
                ("hangingPiece", "`HANGING_PIECE`"), ("knightFork", "`ALLOWED_KNIGHT_FORK`")],
}
DISAGREEMENTS = {"hangingPiece": ("knightFork", "none"),
                 "knightFork": ("hangingPiece", "none"),
                 "neither": ("hangingPiece", "knightFork")}


def table(category: str, entries: list[dict]) -> list[str]:
    c = classes(entries, category)
    n = len(entries)
    analysed = n - len(c.get("failed", []))
    mistakes = analysed - len(c.get("notAMistake", []))
    lines = [f"### {TITLES[category]}", "", "| Row | Puzzles |", "|---|---|",
             f"| Sampled | {n} |",
             f"| Analysis failed | {share(len(c.get('failed', [])), n)} |",
             f"| M is not a mistake or blunder for our engine (rule 1: no detector looks at it) | "
             f"{share(len(c.get('notAMistake', [])), analysed)} |",
             f"| M is a mistake or blunder | {mistakes} |"]
    for key, label in ROWS[category]:
        lines.append(f"| of those: {label} | {share(len(c.get(key, [])), mistakes)} |")
    if category == "knightFork":
        both = len(c.get("knightFork", [])) + len(c.get("hangingByRule2", []))
        lines.append(f"| of those: agreement counting the expected difference | {share(both, mistakes)} |")
    return lines + [""]


def build_report(record: dict, results: list[dict]) -> str:
    split = record["split"]
    lines = [
        f"# Detector evaluation on Lichess puzzles: {split} split",
        "",
        "**Agreement with Lichess themes**, not accuracy, precision or recall: the themes are rule-based tags, "
        "not ground truth, and they differ from our rules on purpose (ADR 0009). Shares are of the puzzles "
        "where M is a mistake or blunder for our engine, with Wilson 95% intervals.",
        "",
        f"- Detectors: `{record['detectors']['HANGING_PIECE']}`, `{record['detectors']['ALLOWED_KNIGHT_FORK']}`",
        f"- Engine: {record['engine']['name']} {record['engine']['version']}, depth {record['engine']['depth']}, "
        f"{record['engine']['threads']} thread, {record['engine']['hashMb']} MB hash",
        f"- Sample: seed `{record['sampleSeed']}`, {record['perCategory']} per category before the split; "
        f"split {record['splitKey']}",
        f"- Puzzle file SHA-256: `{record['puzzleFileSha256']}`",
        f"- Run: {record['date']}, commit `{record['commit'][:12]}`{' (with local changes)' if record['dirty'] else ''}, "
        f"{record['seconds']} s ({record['secondsPerPosition']} s per position), {record['errors']} failed",
        "",
    ]
    for category in CATEGORIES:
        lines += table(category, [r for r in results if r["category"] == category])
    if split == "development":
        lines += ["## Disagreements (development split only)", ""]
        for category in CATEGORIES:
            c = classes([r for r in results if r["category"] == category], category)
            for key in DISAGREEMENTS[category] + ("failed",):
                ids = sorted(e["id"] for e in c.get(key, []))
                if ids:
                    lines.append(f"- {TITLES[category]}, {key} ({len(ids)}): " + ", ".join(ids))
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.results.read_text(encoding="utf-8"))
    args.output.write_text(build_report(data["record"], data["results"]), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
