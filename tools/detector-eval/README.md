# Detector evaluation on Lichess puzzles

The harness for [ADR 0009](../../docs/decisions/0009-detector-evaluation.md), test set 1 (#139). It measures how often `hanging-0.4` and `knight-fork-0.1` agree with the themes of the Lichess puzzle database.

The results are **agreement with Lichess themes**, never accuracy, precision or recall: the themes are rule-based tags, not ground truth (ADR 0009). Precision and recall come from hand-labelled real-game positions (slice C, #140).

The detectors are not changed by this tool. It sends each position through the analysis service's real `POST /analyze`, so it measures exactly what production does. It is run by hand, never in CI.

## Source and licence

- **File:** `lichess_db_puzzle.csv.zst` from the [Lichess open database](https://database.lichess.org/#puzzles), CC0.
- **Pinned:**
  - 311,006,374 bytes;
  - SHA-256 `5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a` (as in Lichess's `sha256sums.txt`, export of 2026-12-01);
  - 6,217,718 puzzles.
- **A new export** changes these values. `download.py` then fails on purpose; pin the new values in it and here.
- **The file is never committed.** It goes into `tools/detector-eval/cache/`, which git ignores.

## What a puzzle is, and how it becomes a detector input

- **`FEN`** is the position before the opponent's last move. **`Moves[0]`** is that move: our user's move M, played by the side to move in `FEN`. The rest of `Moves` is the solution. This was verified on 62,214 puzzles; see ADR 0009, "Feasibility pilot".
- **`run.py`** posts a one-move game from `FEN` with M (a `SetUp`/`FEN` PGN with a result) to `POST /analyze`, with `userColor` the side that plays M. The service classifies M and runs both detectors as for any game.

## Categories

| Category | Themes | Compared with |
|---|---|---|
| `hangingPiece` | `hangingPiece`, not `fork` | `HANGING_PIECE` |
| `knightFork` | `fork`, not `hangingPiece`, and the forking piece is a knight | `ALLOWED_KNIGHT_FORK` |
| `neither` | neither theme | no finding |

Puzzles with both themes are left out.

**The forking piece** (`evallib.forking_piece`):
- **The forking move** is the first of the solver's moves (`Moves[1]`, `Moves[3]`, …) after which the moved piece attacks two or more of the opponent's king, queen, rook, bishop or knight, counted with python-chess `attacks` from its new square (pins ignored).
- **The forking piece** is the piece that made that move.
- **Rule 2:** if the puzzle's first solution move, or the forking move itself, captures a knight, bishop, rook or queen, our rule 2 makes the case a hanging piece. A `HANGING_PIECE` finding on such a puzzle is an expected difference, not a miss (ADR 0009, amendment of 2026-12-07). `report.py` reads the first solution move from the sample, so it needs `--sample`.

## Sample, split and the test-split ledger

ADR 0009 and its amendment of 2026-12-06:
- **Sample:** 2,000 puzzles per category, the ones with the smallest `sha256("blindspot-eval-sample-v1:" + id)`.
- **Split:** each puzzle is in the development set if `sha256("blindspot-eval-v1:" + id)` is below 20% of its range, and in the test set otherwise. Same file and seed: the same sample and the same split.
- **Error analysis** happens only on the development split.
- **The test split is looked at once per detector version.**
  - `run.py --split test` refuses a pair of detector versions already in `test-runs.json`, and adds the pair before it starts.
  - There is no override; a rerun means editing the ledger in a reviewed pull request.

## Steps

From the repository root, with Docker and [uv](https://docs.astral.sh/uv/):

```bash
# 1. Download, verify and decompress (fails on a size or checksum mismatch)
uv run --no-project --with-requirements tools/detector-eval/requirements.txt python -I \
  tools/detector-eval/download.py --dir tools/detector-eval/cache

# 2. Draw the sample (the CSV is untrusted data: python -I, scripts and data in different directories)
uv run --no-project --with-requirements tools/detector-eval/requirements.txt python -I \
  tools/detector-eval/sample.py --csv tools/detector-eval/cache/lichess_db_puzzle.csv \
  --output tools/detector-eval/cache/sample.json

# 3. Start the analysis service from its Dockerfile (the runtime image of the commit being measured)
docker build --target runtime -t blindspot-analysis-eval analysis-service
docker run -d --rm --name blindspot-analysis-eval -p 127.0.0.1:58000:8000 blindspot-analysis-eval

# 4. Run the development split and write the report
RUN=tools/detector-eval/results/$(date +%Y-%m-%d)-development
uv run --no-project --with-requirements tools/detector-eval/requirements.txt python -I \
  tools/detector-eval/run.py --sample tools/detector-eval/cache/sample.json --split development \
  --service-url http://localhost:58000 \
  --puzzle-sha256 5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a \
  --results tools/detector-eval/cache/results-development.json --record "$RUN/run.json"
uv run --no-project --with-requirements tools/detector-eval/requirements.txt python -I \
  tools/detector-eval/report.py --results tools/detector-eval/cache/results-development.json \
  --sample tools/detector-eval/cache/sample.json --output "$RUN/report.md"

docker stop blindspot-analysis-eval
```

The test split works the same way with `--split test`: once per detector version (above), and its report lists no puzzle ids.

**Committed per run:** `results/<date>-<split>/report.md` and `run.json`, the run record. The run record holds:
- the detector versions, read from the running service by two probe positions;
- Stockfish's version, depth, threads and hash;
- the puzzle file's SHA-256, the sample seed and size, the split;
- the date, the git commit (and whether the tree had local changes);
- the errors and the time.

The per-position results stay in the cache.

**Failures:** a request is retried three times on connection errors, timeouts and 5xx. A position that still fails, or is rejected (4xx), is reported in its own row, never dropped.

## Tests

The pure parts (split, sample order, forking piece, categories, one-move games, Wilson intervals, the report's rows and wording) are unit-tested:

```bash
uv run --no-project --with-requirements tools/detector-eval/requirements.txt python -m pytest tools/detector-eval/tests
```

Like `tools/demo-data`, the tool is not part of CI.
