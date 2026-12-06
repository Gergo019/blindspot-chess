"""Draw the puzzle sample for the detector evaluation (ADR 0009, test set 1).

Reads the decompressed Lichess puzzle CSV (untrusted data: parsed, never executed; run with python -I) and
keeps, per category (hangingPiece, knightFork, neither), the --per-category puzzles with the smallest
sha256(seed + ":" + id). Each puzzle is then assigned to the development or the test split by ADR 0009's
hash. Same file, same seed: the same sample. Writes JSON into the git-ignored cache.
"""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import sys
from pathlib import Path

# python -I leaves the script's directory off sys.path; this tool's own modules live there.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evallib import (  # noqa: E402
    CATEGORIES,
    DEFAULT_PER_CATEGORY,
    DEFAULT_SAMPLE_SEED,
    classify_puzzle,
    sample_key,
    split_of,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--csv", type=Path, required=True, help="the decompressed lichess_db_puzzle.csv")
    parser.add_argument("--seed", default=DEFAULT_SAMPLE_SEED)
    parser.add_argument("--per-category", type=int, default=DEFAULT_PER_CATEGORY)
    parser.add_argument("--output", type=Path, required=True, help="sample JSON (git-ignored)")
    args = parser.parse_args()

    # A max-heap of the smallest keys per category: (negated key, puzzle) keeps memory bounded.
    heaps: dict[str, list] = {c: [] for c in CATEGORIES}
    puzzles = 0
    with args.csv.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            puzzles += 1
            key = sample_key(args.seed, row["PuzzleId"])
            # Cheap check first: only classify a puzzle (which replays a fork line) if it could be drawn.
            themes = set(row["Themes"].split())
            rough = ("knightFork" if "fork" in themes and "hangingPiece" not in themes
                     else "hangingPiece" if "hangingPiece" in themes and "fork" not in themes
                     else "neither" if "fork" not in themes and "hangingPiece" not in themes else None)
            if rough is None:
                continue
            heap = heaps[rough]
            if len(heap) >= args.per_category and key >= _largest(heap):
                continue
            kind = classify_puzzle(row["FEN"], row["Moves"], row["Themes"])
            if kind is None:
                continue
            entry = {"id": row["PuzzleId"], "category": kind["category"], "split": split_of(row["PuzzleId"]),
                     "fen": row["FEN"], "moves": row["Moves"], "themes": row["Themes"],
                     "forkCapturesPiece": kind["forkCapturesPiece"], "key": key}
            heapq.heappush(heap, (_negate(key), entry["id"], entry))
            if len(heap) > args.per_category:
                heapq.heappop(heap)

    sample = []
    for category in CATEGORIES:
        if len(heaps[category]) < args.per_category:
            print(f"Only {len(heaps[category])} puzzles in {category}", file=sys.stderr)
            return 1
        sample += sorted((e for _, _, e in heaps[category]), key=lambda e: e["key"])
    counts = {c: {s: sum(1 for e in sample if e["category"] == c and e["split"] == s)
                  for s in ("development", "test")} for c in CATEGORIES}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"seed": args.seed, "perCategory": args.per_category,
                                       "puzzlesInFile": puzzles, "counts": counts, "puzzles": sample},
                                      indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"puzzlesInFile": puzzles, "counts": counts}))
    return 0


def _negate(key: str) -> str:
    """A string that sorts in the reverse order of the hex ``key`` (for a max-heap with heapq)."""
    return "".join("0123456789abcdef"[15 - int(ch, 16)] for ch in key)


def _largest(heap: list) -> str:
    return _negate(heap[0][0])


if __name__ == "__main__":
    sys.exit(main())
