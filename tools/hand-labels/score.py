"""Score the hand labels against the detector verdicts (ADR 0009, test set 2): precision and recall.

Joins the label file with the verdicts file (which the labelling page never sees). Human labels only: LLM
labels are never mixed into these numbers. By default the development split. The test split is looked at
once per detector version: it is guarded by the same committed ledger as the puzzle runs
(tools/detector-eval/test-runs.json), under this set's name, and there is no override.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lablib import markdown, score, validate  # noqa: E402

LEDGER = HERE.parent / "detector-eval" / "test-runs.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--verdicts", type=Path, required=True)
    parser.add_argument("--split", choices=("development", "test"), default="development")
    parser.add_argument("--output", type=Path, required=True, help="the markdown report")
    args = parser.parse_args()

    labels = json.loads(args.labels.read_text(encoding="utf-8"))
    errors = validate(labels)
    if errors:
        print("The label file is not valid:\n" + "\n".join(errors[:20]), file=sys.stderr)
        return 1
    verdicts = json.loads(args.verdicts.read_text(encoding="utf-8"))
    detectors = verdicts["detectors"]
    pair = f"{detectors.get('HANGING_PIECE')}+{detectors.get('ALLOWED_KNIGHT_FORK')}"
    if args.split == "test":
        ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
        if any(r.get("set") == verdicts["set"] and r["detectors"] == pair for r in ledger["testRuns"]):
            print(f"The test split of {verdicts['set']} was already scored for {pair}: ADR 0009, once per "
                  "detector version.", file=sys.stderr)
            return 2
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()
        ledger["testRuns"].append({"set": verdicts["set"], "detectors": pair, "date": dt.date.today().isoformat(),
                                   "commit": commit})
        LEDGER.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")

    result = score(labels, verdicts, args.split)
    args.output.write_text(markdown(result, verdicts), encoding="utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
