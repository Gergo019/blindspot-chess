# Detector card: `knight-fork-0.1`

- **Motif:** `ALLOWED_KNIGHT_FORK`, shown as "Allowed knight fork"
- **Rules:** [ADR 0006](../decisions/0006-knight-fork-detector.md)
- **Code:** `analysis-service/app/detectors/knight_fork.py`, a pure function of the engine's output
- **How it was measured:** [ADR 0009](../decisions/0009-detector-evaluation.md), and the [rerun procedure](README.md#rerun-procedure-for-a-new-detector-version)

## What it detects

A move of yours that lets an **opponent knight jump to a square where it attacks two of your valuable pieces at once, and then take one of them**, so that you end at least 2 points worse off than after the engine's best move.

## The rules in plain words

All six must hold ([ADR 0006](../decisions/0006-knight-fork-detector.md#rules)):

1. **Your move is a mistake or a blunder** by the pinned engine's classification, as for hanging pieces.
2. **The opponent's best reply is a knight move that captures none of your knights, bishops, rooks or queens.** Taking a pawn is allowed. A reply that captures a piece is a [hanging piece](hanging-0.4.md) instead, so the two detectors never fire on the same move.
3. **From its new square, the knight attacks at least two targets:**
   - your king, with check from the knight itself;
   - a queen or a rook;
   - a bishop or knight that you could not take back.
4. **The knight cashes in:** within the next two moves of the engine's line, the same knight takes one of the targets.
5. **You end at least 2 points behind the engine's best line,** measured as for hanging pieces, with the line followed at least until the knight's capture (up to 8 half-moves).
6. **No forced mate against you.**

## What it deliberately does not detect

- **Forks that the engine refutes, abandons, or only holds as a threat** (rules 2–4). A finding is a fork the engine plays out and wins material with.
- **A first reply that already captures a piece:** that is a hanging piece by rule 2, even if a fork follows.
- **Forks by other pieces** (queen, bishop, pawn) and **discovered attacks:** only the knight's own attacks count.
- **Mating attacks** (rule 6).

## Known limitations

- **Forks that come after a forcing first move** (a check, a sacrifice or an attraction first, the fork later) are not seen, because rule 2 looks only at the first reply: [#145](https://github.com/Gergo019/blindspot-chess/issues/145).
- **A target taken first by another piece, or the forking knight captured,** stops rule 4: [#146](https://github.com/Gergo019/blindspot-chess/issues/146).
- **Forcing lines longer than 8 half-moves** are not judged, as for hanging pieces: [#41](https://github.com/Gergo019/blindspot-chess/issues/41).
- **Queen forks and other double attacks:** [#35](https://github.com/Gergo019/blindspot-chess/issues/35).
- These are the known misses of [ADR 0006](../decisions/0006-knight-fork-detector.md#known-misses-in-01). The puzzle numbers below show how large they are.

## Results on Lichess puzzles: agreement with Lichess themes

This is **not accuracy, precision or recall.** The Lichess themes are tags from Lichess's own puzzle generator, not ground truth, and they differ from our rules on purpose (ADR 0009). Each row counts puzzles where the puzzle's first move is a mistake or blunder for our engine. Every share has its count and a Wilson 95% interval.

- **Which puzzles:** tagged `fork` (not `hangingPiece`), where the forking piece is a knight.
- **Sample and split:** the same as for hanging pieces: 2,000 puzzles per category, development 20%, test 80%.
- **Expected difference:** when the puzzle's first solution move, or the forking move, captures a knight, bishop, rook or queen, our rule 2 calls the case a hanging piece. A `HANGING_PIECE` finding there is the expected difference, not a miss. This definition was widened after the development-split analysis and before the test run ([ADR 0009, fourth amendment](../decisions/0009-detector-evaluation.md#amendment-2026-12-07-141-the-expected-difference-for-knight-fork-puzzles)).

| | Development split | Test split |
|---|---|---|
| Knight-fork puzzles, first move a mistake or blunder for our engine | 403 | 1585 |
| **`ALLOWED_KNIGHT_FORK` fired: agreement with the theme** | **203 of 403 (50%, 95% CI 46–55%)** | **786 of 1585 (50%, 95% CI 47–52%)** |
| `HANGING_PIECE` fired, a piece taken first: expected difference (rule 2) | 26 of 403 (6%, 95% CI 4–9%) | 92 of 1585 (6%, 95% CI 5–7%) |
| `HANGING_PIECE` fired, other | 0 of 403 (0%, 95% CI 0–1%) | 0 of 1585 (0%, 95% CI 0–0%) |
| No finding | 174 of 403 (43%, 95% CI 38–48%) | 707 of 1585 (45%, 95% CI 42–47%) |
| Agreement counting the expected difference | 229 of 403 (57%, 95% CI 52–62%) | 878 of 1585 (55%, 95% CI 53–58%) |
| Puzzles with neither `hangingPiece` nor `fork` where `ALLOWED_KNIGHT_FORK` fired | 1 of 391 (0%, 95% CI 0–1%) | 9 of 1418 (1%, 95% CI 0–1%) |

- **Left out by rule 1, before the table:** 2 of 405 development and 10 of 1,595 test puzzles, where the puzzle's first move is not a mistake or blunder for our engine.
- **Development and test agree** within their intervals (50% and 50% agreement).
- **The wider expected difference holds on the test split:** no `HANGING_PIECE` finding is left outside it ("other": 0 of 1,585), as on the development split.

Run records and full reports: [development](../../tools/detector-eval/results/2026-12-06-development/report.md), [test](../../tools/detector-eval/results/2026-12-07-test/report.md).

### Why the agreement is not higher

From the development split's [error analysis](../../tools/detector-eval/results/2026-12-06-development/error-analysis.md). Of the 174 knight-fork puzzles where nothing fired:

| Count | Cause |
|---|---|
| 55 | The engine's first reply is not the knight move: the fork comes after a check, a sacrifice or an attraction. This is the largest cause (#145). |
| 48 | The line is still forcing at the 8-ply cap (#41). |
| 29 | Rule 4 stops it: a target is taken first by another piece, or the knight is captured (#146). |
| 20 | The knight's first move attacks fewer than two targets of rule 3. The fork is a later knight move, or it attacks defended minor pieces or pawns. |
| 7 | The knight's reply takes a piece, so it is a hanging-piece case, but the hanging-piece rules stop it too. |
| 6 | Less than 2 points behind the engine's best line. |
| 6 | A forced mate. |
| 3 | The played line wins material back. |

The one firing on a puzzle with neither theme (`AYEKg`, Qe4?? Nf6+ Kh8 Nxe4) is a clean knight fork that wins the queen; Lichess tagged it `pin`, not `fork`.

## Hand-label precision and recall: pending phase 2

Precision and recall on blind-labelled real-game positions (ADR 0009, test set 2, [#140](https://github.com/Gergo019/blindspot-chess/issues/140)) are added when the labels are committed. Until then there are no precision or recall numbers for this detector.

## How to re-run

See the [rerun procedure](README.md#rerun-procedure-for-a-new-detector-version). A new version of this detector gets a new card; this one stays as the record for `knight-fork-0.1`.
