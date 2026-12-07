# Detector card: `hanging-0.4`

- **Motif:** `HANGING_PIECE`, shown as "Hanging piece"
- **Rules:** [ADR 0004](../decisions/0004-hanging-piece-detector.md) (this version: `hanging-0.4`, see its version history)
- **Code:** `analysis-service/app/detectors/hanging_piece.py`, a pure function of the engine's output
- **How it was measured:** [ADR 0009](../decisions/0009-detector-evaluation.md), and the [rerun procedure](README.md#rerun-procedure-for-a-new-detector-version)

## What it detects

A move of yours that lets the opponent **capture one of your knights, bishops, rooks or queens on the next move**, so that you end at least 2 points worse off (pawn 1, knight and bishop 3, rook 5, queen 9) than after the engine's best move.

## The rules in plain words

All five must hold ([ADR 0004](../decisions/0004-hanging-piece-detector.md#decision)):

1. **Your move is a mistake or a blunder** by the pinned engine's classification (Stockfish 19, depth 16).
2. **The opponent's best reply captures one of your pieces:** a knight, bishop, rook or queen, not a pawn. If your move was itself a capture and the reply takes back on that square, only the exchange on that square is judged.
3. **You end at least 2 points behind the engine's best line.** Both lines are followed for at least 4 half-moves, and longer while captures, checks or replies to checks continue, up to 8. A line still in the middle of an exchange at the cap is not judged.
4. **The line you played loses material itself.** Missing a win is not hanging a piece.
5. **No forced mate against you.** A mating line is a different blind spot.

## What it deliberately does not detect

- **Lost pawns.** Only knights, bishops, rooks and queens count.
- **Mating attacks** (rule 5). They are left to a future motif on purpose.
- **Sacrifices the engine approves of,** and most moves in positions that are already won or lost: the engine does not call them mistakes (rule 1).
- **Knight forks.** A reply that is a knight move without a capture, followed by the knight winning a piece, is [`knight-fork-0.1`](knight-fork-0.1.md)'s case. The two detectors never fire on the same move.

## Known limitations

- **Forcing lines longer than 8 half-moves are not judged.** The known miss of ADR 0004 (Qc2 losing the queen after Rxf1+ Kxf1 Ne3+ Ke2 Nxc2). Open: [#41](https://github.com/Gergo019/blindspot-chess/issues/41).
- **Material lost later in a line you started with an even trade** is not reported (ADR 0004, "Known gap").
- **Other double attacks** (queen forks and the like) are neither a hanging piece nor a knight fork yet: [#35](https://github.com/Gergo019/blindspot-chess/issues/35).

## Results on Lichess puzzles: agreement with Lichess themes

This is **not accuracy, precision or recall.** The Lichess themes are tags from Lichess's own puzzle generator, not ground truth, and they differ from our rules on purpose (ADR 0009). Each row counts puzzles where the puzzle's first move is a mistake or blunder for our engine. Every share has its count and a Wilson 95% interval.

- **Source:** the Lichess puzzle database (CC0), export of 2026-12-01.
- **Sample:** 2,000 puzzles per category, then split by a fixed hash into development (20%) and test (80%).
- **Development and test:** the error analysis below was done on the development split only. The test split was run once, after that analysis, for these numbers.

| | Development split | Test split |
|---|---|---|
| Puzzles tagged `hangingPiece` (not `fork`), first move a mistake or blunder for our engine | 338 | 1443 |
| **`HANGING_PIECE` fired: agreement with the theme** | **192 of 338 (57%, 95% CI 51–62%)** | **771 of 1443 (53%, 95% CI 51–56%)** |
| No finding | 146 of 338 (43%, 95% CI 38–49%) | 672 of 1443 (47%, 95% CI 44–49%) |
| Puzzles with neither `hangingPiece` nor `fork` where `HANGING_PIECE` fired | 27 of 391 (7%, 95% CI 5–10%) | 100 of 1418 (7%, 95% CI 6–9%) |

- **Left out by rule 1, before the table:** 44 of 382 development and 175 of 1,618 test `hangingPiece` puzzles, where the puzzle's first move is not a mistake or blunder for our engine.
- **Development and test agree** within their intervals (57% and 53% agreement), so the development figure was not a lucky draw.

Run records and full reports: [development](../../tools/detector-eval/results/2026-12-06-development/report.md), [test](../../tools/detector-eval/results/2026-12-07-test/report.md).

### Why the agreement is not higher

From the development split's [error analysis](../../tools/detector-eval/results/2026-12-06-development/error-analysis.md). Of the 146 `hangingPiece` puzzles where it did not fire:

- **67 end in a forced mate against the user** (every one also has the `mate` theme). Rule 5 leaves mates out on purpose.
- **52 are still forcing at the 8-ply cap,** so the line is never judged. This is the known limitation above (#41) and the largest fixable cause.
- **27 lose less than our rules count:**
  - 12 are less than 2 points behind the engine's best line (rule 3);
  - 11 are an exchange on the square that nets less than 2;
  - 4 are lines that win material back (rule 4).

  Those are the rules working as intended.

The 27 firings on puzzles with neither theme are captures of a piece that Lichess tagged by other themes (`advantage`, `deflection`, `intermezzo` and similar). They are not false alarms by our definition. Whether they are by a player's judgement is what the hand labels will measure.

## Hand-label precision and recall: pending phase 2

Precision and recall on blind-labelled real-game positions (ADR 0009, test set 2, [#140](https://github.com/Gergo019/blindspot-chess/issues/140)) are added when the labels are committed. Until then there are no precision or recall numbers for this detector.

## How to re-run

See the [rerun procedure](README.md#rerun-procedure-for-a-new-detector-version). A new version of this detector gets a new card; this one stays as the record for `hanging-0.4`.
