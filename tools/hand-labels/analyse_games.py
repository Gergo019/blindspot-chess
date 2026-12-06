"""Analyse real games for the hand labels (ADR 0009, test set 2) through the real POST /analyze.

The candidates and the user's colour follow tools/demo-data exactly (finished rated standard rapid games
of 20 to 300 half-moves, sorted by Lichess game id, the user White at even and Black at odd positions); its
header scan is reused. The first --games candidates are analysed, a few at a time (--workers).

Results are appended to a JSON-lines file, one line per game, as soon as a game is done: running the same
command again skips the games already in the file, so a stopped run loses nothing. A game the service
rejects is kept as a line with its error. Per game the line holds the user's moves that the engine rates
MISTAKE or BLUNDER (the population of ADR 0009) and the findings.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "demo-data"))
from select_demo_games import MAX_PLIES, MIN_PLIES, movetext, read_game, scan  # noqa: E402

FLAGGED = ("MISTAKE", "BLUNDER")


def analyse(service_url: str, pgn: str, user_color: str) -> dict:
    body = json.dumps({"pgn": pgn, "userColor": user_color}).encode()
    last: Exception | None = None
    for attempt in range(3):
        request = urllib.request.Request(f"{service_url}/analyze", body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=900) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(3 * (attempt + 1))
    raise last  # type: ignore[misc]


def record(game_id: str, index: int, user_color: str, plies: int, result: dict, seconds: float) -> dict:
    by_user = [m for m in result["moves"] if m["byUser"]]
    return {
        "id": game_id,
        "index": index,
        "userColor": user_color,
        "plies": plies,
        "seconds": round(seconds, 1),
        "engine": result["engine"],
        "userMoves": len(by_user),
        "mistakes": [{"ply": m["ply"], "fenBefore": m["fenBefore"], "moveUci": m["moveUci"],
                      "moveSan": m["moveSan"], "classification": m["classification"]}
                     for m in by_user if m["classification"] in FLAGGED],
        "findings": [{"ply": f["ply"], "motif": f["motif"], "detectorVersion": f["detectorVersion"],
                      "evidenceLineUci": f["evidenceLineUci"], "facts": f["facts"]} for f in result["findings"]],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pgn", type=Path, required=True, help="the decompressed monthly PGN")
    parser.add_argument("--games", type=int, required=True, help="analyse the first N candidate games")
    parser.add_argument("--service-url", default="http://localhost:58000")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True, help="JSON lines, appended (git-ignored cache)")
    args = parser.parse_args()

    total, candidates = scan(args.pgn)
    candidates.sort(key=lambda c: c.game_id)
    done = set()
    if args.out.exists():
        done = {json.loads(line)["id"] for line in args.out.read_text(encoding="utf-8").splitlines() if line}
    todo = []
    for index, candidate in enumerate(candidates):
        if len(todo) >= args.games:
            break
        game = read_game(args.pgn, candidate.offset)
        plies = sum(1 for _ in game.mainline_moves())
        if not MIN_PLIES <= plies <= MAX_PLIES:
            continue
        todo.append((index, candidate, game, plies))
    pending = [t for t in todo if t[1].game_id not in done]
    print(f"{total} games in the file, {len(candidates)} candidates; first {len(todo)} usable: "
          f"{len(todo) - len(pending)} already done, {len(pending)} to analyse", flush=True)

    lock = threading.Lock()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    def work(item) -> None:
        index, candidate, game, plies = item
        user_color = "WHITE" if index % 2 == 0 else "BLACK"
        started = time.monotonic()
        try:
            line = record(candidate.game_id, index, user_color, plies,
                          analyse(args.service_url, movetext(game), user_color), time.monotonic() - started)
        except Exception as e:  # kept, never dropped
            line = {"id": candidate.game_id, "index": index, "userColor": user_color, "plies": plies,
                    "error": f"{type(e).__name__}: {e}"[:300]}
        with lock:
            with args.out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(line, separators=(",", ":")) + "\n")
            forks = sum(1 for f in line.get("findings", []) if f["motif"] == "ALLOWED_KNIGHT_FORK")
            print(f"  {candidate.game_id} {user_color:5} {plies:3} plies {line.get('seconds', '-')}s "
                  f"findings={len(line.get('findings', []))} forks={forks} {line.get('error', '')}", flush=True)

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(work, pending))
    print(f"done in {time.monotonic() - started:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
