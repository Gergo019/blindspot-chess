# 0009: Detector evaluation method

- Status: accepted (merged in #143)
- Date: 2026-12-06, amended the same day (#139: sample size, test-split ledger, committed files; see the [amendment](#amendment-2026-12-06-139-sample-size-test-split-ledger-committed-files)), and again for the hand labels (#140: reason tags, the shared ledger, the files; see the [second amendment](#amendment-2026-12-06-140-reason-tags-shared-ledger-hand-label-files)), and a third time before any labelling (#140: the hand-labelled set's development share, the seeds in the label file; see the [third amendment](#amendment-2026-12-06-140-development-share-of-the-hand-labelled-set-seeds-in-the-label-file)); amended on 2026-12-07 before the puzzle test split was run (#141: the expected difference for knight-fork puzzles; see the [fourth amendment](#amendment-2026-12-07-141-the-expected-difference-for-knight-fork-puzzles))
- Issue: [#138](https://github.com/Gergo019/blindspot-chess/issues/138), part of [#124](https://github.com/Gergo019/blindspot-chess/issues/124)

## Context

BlindSpot reports a pattern only when a detector finds it. Nothing so far says how often `hanging-0.4` ([ADR 0004](0004-hanging-piece-detector.md)) and `knight-fork-0.1` ([ADR 0006](0006-knight-fork-detector.md)) are right. Their tests check hand-picked positions, which shows that the rules are implemented as written, not how often the rules agree with a chess player. The README should give measured numbers with their limits, and later work reuses the same machinery: the evaluation set of the verified explanations ([#123](https://github.com/Gergo019/blindspot-chess/issues/123)).

## Decision

### Goal and non-goals

- **Goal:** measure each detector version with numbers that say what they are and how sure they are, and publish them with their limits.
- **What is measured** is the detector decision for one user move M, obtained exactly as production obtains it: through `POST /analyze` of the analysis service, unchanged. The decision is: fires or not, which motif, which version.
- **Non-goals:**
  - **No detector changes.** A weakness found here becomes its own issue and a new detector version, measured again by the rerun procedure.
  - **No CI run.** Evaluations are run by hand, because they need large downloads and engine time.
  - **The puzzle database is never committed,** only a download script with its URL and checksum.

### Test set 1: Lichess puzzles, "agreement with Lichess themes"

- **Source:** the [Lichess puzzle database](https://database.lichess.org/#puzzles) (CC0), downloaded by the harness (slice B, [#139](https://github.com/Gergo019/blindspot-chess/issues/139)) and checked against the checksum Lichess publishes.
- **What a puzzle means** (verified in the pilot below): `FEN` is the position **before** the opponent's last move. `Moves[0]` is that move: in our terms the **user's move M**, played by the side to move in `FEN`. The rest of `Moves` is the solution, the punishment.
- **Input to the detectors:** a one-move game from `FEN` with M, posted to `POST /analyze` with `userColor` set to the side that plays M. The service classifies M and runs both detectors as for any game.
- **Categories,** by the `Themes` field:

  | Category | Lichess themes | What it is compared with |
  |---|---|---|
  | `hangingPiece` | has `hangingPiece`, not `fork` | `HANGING_PIECE` |
  | knight fork | has `fork`, not `hangingPiece`, and the forking piece is a knight | `ALLOWED_KNIGHT_FORK` |
  | neither | neither theme | no finding |

  Puzzles with both themes are left out. The forking piece is the piece of the first solution move after which that piece attacks two or more of the opponent's king, queen, rook, bishop or knight.
- **Reported strictly as "agreement with Lichess themes", never as precision or recall.** The themes are rule-based tags from Lichess's own generator, not ground truth, and they differ from our rules on purpose:
  - **Rule 1:** our detectors look only at a move the pinned engine classifies `MISTAKE` or `BLUNDER`.
  - **Rule 2 of both detectors:** a knight fork whose first move captures a knight, bishop, rook or queen is a hanging-piece case. On a knight-fork puzzle, "first move" means the first solution move, whether or not it is the forking move ([fourth amendment](#amendment-2026-12-07-141-the-expected-difference-for-knight-fork-puzzles)).
  - **Gaps in the themes:** they are incomplete, and a "neither" puzzle can contain a hanging piece.

  Each of these is a separate row of the report, not hidden in the agreement figure: puzzles where M is not a mistake or blunder for our engine, and fork puzzles that end as `HANGING_PIECE`.

### Test set 2: hand-labelled positions from real games, precision and recall

- **Source:** finished rated rapid games from a month of the Lichess open database (CC0) other than the demo's (January 2013). February 2013 by default; slice C ([#140](https://github.com/Gergo019/blindspot-chess/issues/140)) records the month it uses. The user's side alternates by game, as in `tools/demo-data`.
- **Population:** the user's moves that the pinned engine classifies `MISTAKE` or `BLUNDER`. Rule 1 is shared by both detectors, so precision and recall are measured within that population. How many moves rule 1 removes is reported from the puzzle set.
- **Two samples,** drawn with a recorded seed and mixed into one blind labelling queue:
  - **Precision sample:** moves where a detector fired, per motif.
  - **Recall sample:** mistakes and blunders where no detector fired.
- **Estimates:**
  - **Precision** of a motif = labelled TP / (TP + FP) in its precision sample.
  - **Recall** combines both samples with the population counts. With F the number of moves where the motif fired and U the number of mistakes where nothing fired:

    > recall = F × precision / (F × precision + U × q)

    where q is the share of the recall sample labelled as that motif. Its interval comes from the Wilson bounds of precision and q (the low bound of recall uses precision's low bound and q's high bound, and the other way round), so it is conservative.

### True and false positives and negatives

The label questions use the wording of ADR 0004 and ADR 0006. Per motif, on a move M:

| | The labeller answers "yes" | The labeller answers "no" |
|---|---|---|
| **The detector fired this motif** | true positive | false positive |
| **No detector fired** | false negative | true negative (not counted) |

- **Hanging piece, "yes":** after M, the opponent's best reply captures one of the user's knights, bishops, rooks or queens (pawns are out of scope), and the user ends at least 2 points worse (P=1, N=B=3, R=5, Q=9) than after the best move. A sound sacrifice, an even trade, and a line that ends in mate do not count.
- **Knight fork, "yes":** after M, an opponent knight moves to a square without capturing a knight, bishop, rook or queen (that is a hanging piece). From there it attacks at least two targets:
  - the king, if the knight itself gives check;
  - a queen or rook;
  - a bishop or knight that cannot be taken back.

  The knight then wins one of them, and the user ends at least 2 points worse than after the best move.
- **One motif per move:** the two definitions exclude each other by rule 2, as the detectors do. If the labeller answers "yes" to both, the position is counted for neither and listed for review.

### Development and test split

- **Split:** every position (a puzzle id, or game id plus ply) is in the **development** set if `sha256("blindspot-eval-v1:" + id)` taken as a number is below 20% of its range, and in the **test** set otherwise. The seed string is fixed, so the split never changes between runs. The hand-labelled real-game set uses 50% instead of 20% (third amendment); the puzzle sets keep 20%.
- **Error analysis** (why a position disagrees) is done **only on the development set**.
- **The test set is looked at once per detector version,** for the reported numbers. Nothing is tuned on it.

### Metrics

- **Precision and recall** for the hand-labelled set; **agreement per category** for the puzzles.
- **Every percentage comes with its counts**, for example "31 of 50 (62%)", and a **Wilson 95% interval**.
- **Small samples:** below 10 positions in a cell, only the counts are given, with "too few to estimate".
- **Labelling budget:** a cell is never made bigger by labelling more of the same stratum after looking at the numbers.

### Labelling protocol

- **A blind local page,** one position at a time, in an order shuffled with a recorded seed.
- **What the page shows:**
  - the position before M, with the user to move;
  - M as an arrow;
  - a board on which the labeller can try moves.
- **Never shown:** the detector verdict, the engine's evaluation or lines, the game's continuation, or any finding.
- **The questions,** each answered yes, no or unsure:
  1. "After this move, can the opponent win one of the mover's knights, bishops, rooks or queens, so that the mover ends at least 2 points worse than after a good move?"
  2. "After this move, can an opponent knight go, without capturing a piece other than a pawn, to a square where it attacks two targets (the king with check, a queen or rook, or a minor piece that cannot be taken back) and win one of them, leaving the mover at least 2 points worse than after a good move?"
  3. An optional free-text note.
- **Unsure answers** are left out of TP, FP and FN, counted, and reported per cell. If more than 10% of a cell is unsure, the report says so.
- **Budget:** about 100 to 150 positions, about 1.5 hours, by Gergo, in one or two sittings. The planned mix:
  - about 40 hanging-piece positions where the detector fired;
  - about 30 knight-fork positions where it fired;
  - about 60 mistakes where nothing fired.

  Knight forks are rare in real games (1 in the 20 demo games), so finding 30 may need about a thousand analysed games.

### Label file format

One JSON file per labelled set, in the repository (the positions come from CC0 games):

```json
{
  "set": "real-games-2013-02",
  "sampleSeed": "blindspot-labels-sample-v1",
  "splitKey": "blindspot-eval-v1",
  "orderSeed": "blindspot-labels-order-v1",
  "positions": [
    {
      "id": "abcd1234:23",
      "fen": "…",
      "moveUci": "f1e2",
      "label": {
        "labeller": { "type": "human", "id": "gergo" },
        "answers": { "hangingPiece": "no", "knightFork": "yes" },
        "note": "",
        "order": 17,
        "labelledAt": "2026-12-20T10:15:00Z"
      }
    }
  ]
}
```

- **The three seeds are named separately** (third amendment):
  - `sampleSeed`: which positions were drawn;
  - `splitKey`: the key of the development/test split;
  - `orderSeed`: the order in which the page showed them.

  A label file without all three is invalid.
- **`labeller.type`** is `"human"` or `"llm"`. For `"llm"`, the labeller also has `model` (the exact model id) and `prompt_version`.
- **LLM labels are never mixed into the human reference numbers.** An LLM result (slice E, [#142](https://github.com/Gergo019/blindspot-chess/issues/142)) is reported separately, as agreement and Cohen's kappa against the human labels, with counts.
- **Detector decisions are stored in a separate run file,** never in the label file, so a label is always given blind.

### Rerun procedure and run record

For a new detector version:
1. Run the harness on the same puzzle sample (same seed) and the same labelled positions.
2. Look at the test set once.
3. Report the numbers next to the previous version's.

New labels are only needed if the version changes which positions fire, and then only for the positions that newly fire.

**Every run records:**
- the detector versions;
- the Stockfish version and settings (depth, threads, hash);
- the sample seed;
- the date;
- the repository commit;
- the puzzle file's SHA-256;
- the counts per cell.

## Consequences

- The numbers mean what they say. Puzzle agreement shows how close our rules are to Lichess's tags; only the hand labels give precision and recall.
- Measuring is cheap in engine time: about 0.4 s per puzzle position on an Apple M4, so 2,000 positions take about 15 minutes. Labelling is the expensive part, about 1.5 hours per set.
- The harness, the labelled sets and the split are meant to be reused by the evaluation set of the verified explanations ([#123](https://github.com/Gergo019/blindspot-chess/issues/123)).
- Slice E (an LLM as a second labeller) is optional, and starts only after the human labels exist.
- Each detector version gets numbers. A change in the numbers without a version change points to the engine or the data, and the run record says which.

## Feasibility pilot (not a result)

Run on 2026-12-06 to check that the method works and to give this ADR real numbers. **These are not evaluation results:** the sample is small and was not split, and nothing was tuned on it.

- **The puzzle file:** `https://database.lichess.org/lichess_db_puzzle.csv.zst`.
  - 311,006,374 bytes, last modified 2026-12-01.
  - SHA-256 `5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a`, the same as in Lichess's published `sha256sums.txt`.
  - 6,217,718 puzzles.
- **The field meaning is confirmed** on a fixed 1% sample (62,214 puzzles, chosen by a hash of the id). In every one:
  - the side to move in `FEN` plays `Moves[0]`;
  - `Moves[0]` is legal;
  - the anchor of `GameUrl` (`#44`) is the half-move number of `Moves[0]`;
  - the whole line is legal.

  Example: puzzle `00AEM`, `FEN` with Black to move at move 22. `Moves[0]` is 22… Qd8 (half-move 44, the URL's anchor), and the solution starts 23. Re7.
- **Theme counts:**
  - `fork` 798,143;
  - `hangingPiece` 226,454;
  - both 10,999;
  - neither 5,204,120.
- **Forking piece of the `fork` puzzles,** by the rule above:

  | Piece | Puzzles |
  |---|---|
  | knight | 327,496 (41%) |
  | queen | 261,486 |
  | rook | 86,691 |
  | bishop | 79,201 |
  | pawn | 41,607 |
  | king | 1,612 |
  | undetermined | 50 |
- **Throughput:** 150 positions through `POST /analyze` (Stockfish 19, depth 16, 1 thread, 64 MB, the runtime image of `main` at v0.3.0, Apple M4).
  - Median 0.38 s per position (mean 0.43 s, 0.17 to 3.24 s); 64 s in total; no errors.
  - Estimated: about 3.5 minutes for 500 positions and about 15 minutes for 2,000, on one engine.
- **Decisions in the pilot,** 50 positions per category, seeded by a hash of the id:

  | Category | M is `MISTAKE` or `BLUNDER` for our engine | `HANGING_PIECE` | `ALLOWED_KNIGHT_FORK` | No finding |
  |---|---|---|---|---|
  | `hangingPiece` | 46 of 50 | 31 | 0 | 19 |
  | knight fork | 50 of 50 | 4 | 27 | 19 |
  | neither | 43 of 50 | 2 | 0 | 48 |

  What this shows for the method:
  - The pipeline works unchanged.
  - Rule 1 removes some puzzles (4 of the 50 `hangingPiece` puzzles are not mistakes for our engine).
  - Some Lichess forks are hanging pieces by our rule 2 (4 of 50).
  - The themes miss some hanging pieces (2 of 50 "neither").

  All three are reported as their own rows in slice B.

## Amendment 2026-12-06 (#139): sample size, test-split ledger, committed files

Building the harness (slice B) needed three things this ADR left open. Gergo decided them:

- **Sample size: 2,000 puzzles per category, drawn before the split.** The harness draws the 2,000 puzzles per category with the smallest `sha256(sample seed + ":" + id)` and then splits them by the hash above. That puts about 400 per category in the development set (Wilson intervals about ±5 points) and about 1,600 in the test set. The sample seed (`blindspot-eval-sample-v1`) differs from the split key on purpose: with the split's own hash, the smallest keys would all be in the development set.
- **The test split is guarded by a committed ledger,** `tools/detector-eval/test-runs.json`.
  - The harness refuses to run the test split for a pair of detector versions already in the ledger.
  - It adds the pair before the run starts, so a run that stops halfway still counts as having looked.
  - There is no override flag: a rerun means editing the ledger in a reviewed pull request.
  - The analysis service does not report its detector versions, so the harness reads them from two probe positions (ADR 0006's F2 and a hanging queen) before every run.
- **Committed files:** the report (markdown) and the run record (JSON) of each run are committed under `tools/detector-eval/results/`. The per-position results stay in the git-ignored cache, like the puzzle database. Anyone with the same file, seed and versions can recreate them.

## Amendment 2026-12-06 (#140): reason tags, shared ledger, hand-label files

Building the labelling tool (slice C, `tools/hand-labels/`) settled four points this ADR left open:

- **Reason tags in the label format.**
  - For a "no" or "unsure" answer, the labeller can tick reasons that name the classes the puzzles' development-split error analysis found (#144): `mate`, `laterInForcingLine`, `beyondCap`, `smallLoss` and `other`. This lets a label tell "the detector is wrong" from "the rule leaves this out on purpose".
  - The label record gets an optional `reasons` object, one list per question, for example `{"hangingPiece": ["mate"], "knightFork": []}`. Reasons are only allowed for "no" or "unsure".
  - Everything else in the format is unchanged.
- **The page shows what the labelling protocol says, and no more:**
  - the position before M, with M marked;
  - a board on which the labeller can play M and try any other moves.

  No engine line is shown, not even the best move. The protocol forbids it, so the labeller's judgement is their own.
- **The test-split ledger is shared** (`tools/detector-eval/test-runs.json`). Each entry names its set: `lichess-puzzles` for the puzzle runs, `real-games-2013-02` for these labels. Each set is scored on its test split once per pair of detector versions.
- **Files:**
  - **Git-ignored cache:** the game month, the per-game analyses, the blind positions file, the verdicts file and the labelling progress all stay in `tools/hand-labels/cache/`. The blind file and the verdicts file are separate files, and the page never reads the verdicts.
  - **Committed in phase 2:** the label file (this ADR's format) and the verdicts file, so the scoring can be repeated from the repository. Both hold only positions from CC0 games and detector outputs, no personal data.

## Amendment 2026-12-06 (#140): development share of the hand-labelled set, seeds in the label file

Decided by Gergo after phase 1 of #140 and before any label existed:

- **Development share of the hand-labelled real-game set: 50% instead of 20%.**
  - **Why:** with 130 positions, 20% left 6 hanging-piece, 4 knight-fork and 14 recall positions on the development side. That is below the 10-label rule in every precision cell, so no error analysis of the hand labels would be possible.
  - **When:** decided before any label existed and before any hand-label result was looked at. Only the firing counts of the analysed games had been seen, and the test-split ledger had no entry for this set.
  - **A per-set setting, not a global change.** The puzzle sets keep 20%, and the split key (`blindspot-eval-v1`) stays the same. So every position that was development at 20% is still development at 50%.
  - **Which positions are drawn does not change.** The sample is drawn by its own seed before the split, so the same 130 positions stay in the sample. Only their split assignment changes: 18 hanging piece, 17 knight fork and 33 recall on the development side; 22, 13 and 27 on the test side.
- **The label file names its three seeds** (`sampleSeed`, `splitKey`, `orderSeed`) instead of one `seed` field.

## Amendment 2026-12-07 (#141): the expected difference for knight-fork puzzles

An evaluation definition, decided after the development-split error analysis (#144) only, and before the puzzle test split was run. The detectors are not changed.

- **Before:** on a knight-fork puzzle, a `HANGING_PIECE` finding counted as the expected difference (rule 2) only when the forking move itself captured a knight, bishop, rook or queen. That was 2 development puzzles.
- **Now:** it counts when the puzzle's first solution move already captures such a piece, or the forking move does. In those puzzles the solver wins a piece before the fork, and by rule 2 of ADR 0004 and ADR 0006 our rules call that a hanging piece, not an allowed fork.
- **Why:** the error analysis found 24 more development puzzles of this kind, all in the row "`HANGING_PIECE`, other". Counting them as misses would report our own rule as a detector error.
- **What changes in the report:** only the knight-fork table. The expected-difference row is renamed "the first solution move or the forking move takes a piece", and moves from 2 to 26 of 403. "`HANGING_PIECE`, other" goes from 24 to 0, and "agreement counting the expected difference" from 205 to 229 of 403. The agreement figure itself (`ALLOWED_KNIGHT_FORK`, 203 of 403) does not change.
- **How:** the report generator reads each puzzle's FEN and moves from the sample (`tools/detector-eval/report.py --sample`). The saved development run was re-reported with this definition; nothing was re-analysed. The single field could not say which of the three seeds it meant. The format section above shows the new form.
