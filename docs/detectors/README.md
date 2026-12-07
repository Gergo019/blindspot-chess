# Detector cards

One card per detector version: what it detects, its rules in plain words, what it leaves out on purpose, its known limitations, and its measured numbers with their limits.

| Detector | Motif | Card | Rules |
|---|---|---|---|
| `hanging-0.4` | Hanging piece | [hanging-0.4.md](hanging-0.4.md) | [ADR 0004](../decisions/0004-hanging-piece-detector.md) |
| `knight-fork-0.1` | Allowed knight fork | [knight-fork-0.1.md](knight-fork-0.1.md) | [ADR 0006](../decisions/0006-knight-fork-detector.md) |

**How the numbers are measured** is decided in [ADR 0009](../decisions/0009-detector-evaluation.md). Two kinds of numbers:

- **Agreement with Lichess themes** (puzzles): how often a detector fires on puzzles that Lichess tagged with the matching theme. The themes are rule-based tags, not ground truth, so this is never called accuracy, precision or recall.
- **Precision and recall** (hand-labelled real-game positions): pending phase 2 of [#140](https://github.com/Gergo019/blindspot-chess/issues/140).

## Rerun procedure for a new detector version

The method, and why each step is there, is in [ADR 0009, "Rerun procedure and run record"](../decisions/0009-detector-evaluation.md#rerun-procedure-and-run-record). This is the checklist.

**The one-look rule:** the test split is looked at **once per pair of detector versions**. `run.py --split test` refuses a pair that is already in the ledger, [`tools/detector-eval/test-runs.json`](../../tools/detector-eval/test-runs.json), and writes the pair there before it starts, so a run that stops halfway still counts as a look. There is no override; a second look means editing the ledger in a reviewed pull request. Error analysis and any change of definition happen on the development split only, before the test look.

### Checklist

1. **A new version string** in the detector, with its version history in the detector's ADR.
2. **The puzzle file and the sample**, if not in the cache: steps 1 and 2 of [tools/detector-eval](../../tools/detector-eval/README.md#steps). The pinned file and the seed give the same sample and the same split.
3. **Start the analysis service** of the commit being measured, from the repository root:

   ```bash
   docker build --target runtime -t blindspot-analysis-eval analysis-service
   docker run -d --rm --name blindspot-analysis-eval -p 127.0.0.1:58000:8000 blindspot-analysis-eval
   ```

4. **The development split** (1,211 puzzles, about 10 minutes: 588 s for `hanging-0.4` and `knight-fork-0.1`):

   ```bash
   R="--no-project --with-requirements tools/detector-eval/requirements.txt"
   RUN=tools/detector-eval/results/$(date +%Y-%m-%d)-development
   uv run $R python -I tools/detector-eval/run.py --sample tools/detector-eval/cache/sample.json \
     --split development --service-url http://localhost:58000 \
     --puzzle-sha256 5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a \
     --results tools/detector-eval/cache/results-development.json --record "$RUN/run.json"
   uv run $R python -I tools/detector-eval/report.py --results tools/detector-eval/cache/results-development.json \
     --sample tools/detector-eval/cache/sample.json --output "$RUN/report.md"
   ```

5. **Error analysis** of the development disagreements (the report lists their puzzle ids), written next to the report, as in [2026-12-06-development](../../tools/detector-eval/results/2026-12-06-development/error-analysis.md).
6. **The test split, once** (4,789 puzzles, about 35 minutes: 2,050 s for `hanging-0.4` and `knight-fork-0.1`). The same two commands, with `--split test`, `results-test.json`, and a `RUN` directory ending in `-test`. The test report lists no puzzle ids.
7. **Hand labels:** the commands are added in phase 2 of [#140](https://github.com/Gergo019/blindspot-chess/issues/140). ADR 0009: new labels are needed only for positions that newly fire.
8. **Stop the service:** `docker stop blindspot-analysis-eval`.
9. **A new card** for the new version, with its numbers next to the previous version's, and the README's results table updated.

### What is recorded per run

Committed under `tools/detector-eval/results/<date>-<split>/`:

- **`report.md`:** the tables, with counts and Wilson 95% intervals.
- **`run.json`, the run record:**
  - the detector versions, read from the running service;
  - Stockfish's version, depth, threads and hash;
  - the puzzle file's SHA-256, the sample seed and size, and the split;
  - the date, the commit, and whether the tree had local changes;
  - the number of failed positions and the time.
- **For the test split, the ledger entry** in `test-runs.json`.

The per-position results stay in the git-ignored cache; the same file, seed and versions recreate them.
