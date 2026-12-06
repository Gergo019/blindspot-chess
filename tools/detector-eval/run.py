"""Run the detectors on one split of the puzzle sample through the real POST /analyze (ADR 0009).

Each puzzle becomes a one-move game from its FEN with M = Moves[0], posted with M's side as the user, so
the analysis service classifies M and runs both detectors exactly as in production. Per position it keeps
the classification of M and the findings (motif, version, facts).

Failures are retried (connection errors, timeouts and 5xx, three tries); a position that still fails, or is
rejected (4xx), is recorded with its error, never dropped. Writes the per-position results (git-ignored)
and the run record (committed) for the split.

The test split is guarded (ADR 0009, amendment of 2026-12-06): it runs only for a pair of detector versions
not yet in test-runs.json, and the run adds the pair. There is no override; running it again means editing
the ledger in a reviewed pull request.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evallib import CATEGORIES, one_move_game  # noqa: E402

HERE = Path(__file__).resolve().parent
LEDGER = HERE / "test-runs.json"
SET = "lichess-puzzles"  # this run's name in the ledger
ATTEMPTS = 3

# Two known positions to read the detector versions from the running service (it does not report them
# otherwise): F2 of ADR 0006 (a knight fork) and 2. Qg4?? Bxg4 (a hanging queen).
PROBES = {
    "ALLOWED_KNIGHT_FORK": ('[SetUp "1"]\n[FEN "r2q1rk1/pp3ppp/8/8/3n4/1Q4P1/PP3PBP/R4RK1 w - - 0 1"]\n'
                            '[Result "0-1"]\n\n1. Qc3 Ne2+ 0-1', "WHITE"),
    "HANGING_PIECE": ('[Result "0-1"]\n\n1. e4 d5 2. Qg4 Bxg4 0-1', "WHITE"),
}


def post(service_url: str, pgn: str, user: str) -> dict:
    """POST /analyze; retried on connection errors, timeouts and 5xx. Raises the last error."""
    body = json.dumps({"pgn": pgn, "userColor": user}).encode()
    last: Exception | None = None
    for attempt in range(ATTEMPTS):
        request = urllib.request.Request(f"{service_url}/analyze", body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise  # the service's verdict on the game: no retry
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(2 * (attempt + 1))
    raise last  # type: ignore[misc]


def detector_versions(service_url: str) -> dict[str, str]:
    versions = {}
    for motif, (pgn, user) in PROBES.items():
        findings = [f for f in post(service_url, pgn, user)["findings"] if f["motif"] == motif]
        if not findings:
            raise SystemExit(f"The probe for {motif} found nothing: is this the BlindSpot analysis service?")
        versions[motif] = findings[0]["detectorVersion"]
    return versions


def git_commit() -> dict:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", type=Path, required=True, help="sample JSON from sample.py")
    parser.add_argument("--split", choices=("development", "test"), required=True)
    parser.add_argument("--service-url", default="http://localhost:58000")
    parser.add_argument("--puzzle-sha256", required=True, help="SHA-256 of the puzzle file (download.py)")
    parser.add_argument("--results", type=Path, required=True, help="per-position results JSON (git-ignored)")
    parser.add_argument("--record", type=Path, required=True, help="run record JSON (committed)")
    args = parser.parse_args()

    # Read once, before the ledger is written: the test split's own ledger entry must not mark the run's
    # tree as having local changes.
    source = git_commit()
    versions = detector_versions(args.service_url)
    pair = f"{versions['HANGING_PIECE']}+{versions['ALLOWED_KNIGHT_FORK']}"
    ledger = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {"testRuns": []}
    # The ledger is shared with the hand labels (tools/hand-labels), which write their own set name.
    if args.split == "test" and any(r.get("set", SET) == SET and r["detectors"] == pair for r in ledger["testRuns"]):
        print(f"The test split was already looked at for {pair} (test-runs.json). ADR 0009: once per detector "
              "version. A new run needs a new detector version, or a reviewed edit of the ledger.",
              file=sys.stderr)
        return 2

    if args.split == "test":
        # Recorded before the run starts: a run that stops halfway has still looked at the test set.
        ledger["testRuns"].append({"set": SET, "detectors": pair, "date": dt.date.today().isoformat(), **source})
        LEDGER.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")

    sample = json.loads(args.sample.read_text(encoding="utf-8"))
    puzzles = [p for p in sample["puzzles"] if p["split"] == args.split]
    started = time.monotonic()
    results = []
    engine = None
    for number, puzzle in enumerate(puzzles, start=1):
        move = puzzle["moves"].split()[0]
        entry = {"id": puzzle["id"], "category": puzzle["category"], "forkCapturesPiece": puzzle["forkCapturesPiece"]}
        t = time.monotonic()
        try:
            pgn, user = one_move_game(puzzle["fen"], move)
            answer = post(args.service_url, pgn, user)
            engine = answer["engine"]
            entry["classification"] = answer["moves"][0]["classification"]
            entry["findings"] = [{"motif": f["motif"], "detectorVersion": f["detectorVersion"],
                                  "evidenceLineUci": f["evidenceLineUci"], "facts": f["facts"]}
                                 for f in answer["findings"]]
        except Exception as e:  # recorded, never dropped
            entry["error"] = f"{type(e).__name__}: {e}"[:300]
        entry["seconds"] = round(time.monotonic() - t, 3)
        results.append(entry)
        if number % 100 == 0 or "error" in entry:
            print(f"{number}/{len(puzzles)} {entry['id']} {entry.get('error', '')}", flush=True)
    elapsed = time.monotonic() - started

    record = {
        "split": args.split,
        "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        **source,
        "detectors": versions,
        "engine": engine,
        "puzzleFileSha256": args.puzzle_sha256,
        "sampleSeed": sample["seed"],
        "perCategory": sample["perCategory"],
        "splitKey": "blindspot-eval-v1 (20% development, 80% test)",
        "sampleSizes": {c: sum(1 for p in puzzles if p["category"] == c) for c in CATEGORIES},
        "errors": sum(1 for r in results if "error" in r),
        "seconds": round(elapsed, 1),
        "secondsPerPosition": round(elapsed / max(1, len(puzzles)), 3),
    }
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps({"record": record, "results": results}, indent=1) + "\n", encoding="utf-8")
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record))
    return 0


if __name__ == "__main__":
    sys.exit(main())
