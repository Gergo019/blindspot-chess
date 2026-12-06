"""Draw the labelling sample from the analysed games (ADR 0009, test set 2).

Reads the JSON lines of analyse_games.py and writes two separate files into the git-ignored cache:
- positions.json, the blind file the labelling page loads: position, move and order only;
- verdicts.json, what only score.py reads: each position's stratum, detector verdict and split, and the
  population counts the recall arithmetic needs.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lablib import (  # noqa: E402
    DEFAULT_ORDER_SEED,
    DEFAULT_SAMPLE_SEED,
    PLAN,
    blind_positions,
    draw,
    leaks,
    population,
    verdict_file,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--games", type=Path, required=True, help="JSON lines from analyse_games.py")
    parser.add_argument("--seed", default=DEFAULT_SAMPLE_SEED)
    parser.add_argument("--order-seed", default=DEFAULT_ORDER_SEED)
    parser.add_argument("--positions", type=Path, required=True, help="blind positions file (for the page)")
    parser.add_argument("--verdicts", type=Path, required=True, help="verdicts file (for score.py only)")
    args = parser.parse_args()

    games = [json.loads(line) for line in args.games.read_text(encoding="utf-8").splitlines() if line]
    pop = population(games)
    drawn = draw(pop, args.seed)
    detectors = {}
    for game in games:
        for f in game.get("findings", []):
            detectors.setdefault(f["motif"], f["detectorVersion"])
    engine = next((g["engine"] for g in games if "engine" in g), None)
    blind = blind_positions(drawn, args.order_seed)
    text = json.dumps(blind, indent=1) + "\n"
    if leaks(text):
        print(f"The blind file would contain {leaks(text)}: refusing to write it.", file=sys.stderr)
        return 1
    args.positions.write_text(text, encoding="utf-8")
    args.verdicts.write_text(json.dumps(verdict_file(drawn, pop, args.seed, detectors, engine), indent=1) + "\n",
                             encoding="utf-8")
    sizes = {s: {split: sum(1 for p in drawn if p["stratum"] == s and p["split"] == split)
                 for split in ("development", "test")} for s in PLAN}
    print(json.dumps({"games": pop["games"], "failedGames": pop["failedGames"], "population": pop["counts"],
                      "drawn": sizes, "total": len(drawn)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
