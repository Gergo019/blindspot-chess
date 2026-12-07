# Detector evaluation on Lichess puzzles: test split

**Agreement with Lichess themes**, not accuracy, precision or recall: the themes are rule-based tags, not ground truth, and they differ from our rules on purpose (ADR 0009). Shares are of the puzzles where M is a mistake or blunder for our engine, with Wilson 95% intervals.

- Detectors: `hanging-0.4`, `knight-fork-0.1`
- Engine: Stockfish 19, depth 16, 1 thread, 64 MB hash
- Sample: seed `blindspot-eval-sample-v1`, 2000 per category before the split; split blindspot-eval-v1 (20% development, 80% test)
- Puzzle file SHA-256: `5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a`
- Run: 2026-12-07T00:15:05+00:00, commit `addab285a9e2`, 2049.8 s (0.428 s per position), 0 failed

### Lichess theme `hangingPiece`

| Row | Puzzles |
|---|---|
| Sampled | 1618 |
| Analysis failed | 0 of 1618 (0%, 95% CI 0–0%) |
| M is not a mistake or blunder for our engine (rule 1: no detector looks at it) | 175 of 1618 (11%, 95% CI 9–12%) |
| M is a mistake or blunder | 1443 |
| of those: `HANGING_PIECE`: **agreement with the theme** | 771 of 1443 (53%, 95% CI 51–56%) |
| of those: `ALLOWED_KNIGHT_FORK` | 0 of 1443 (0%, 95% CI 0–0%) |
| of those: no finding | 672 of 1443 (47%, 95% CI 44–49%) |

### Lichess theme `fork`, forking piece a knight

| Row | Puzzles |
|---|---|
| Sampled | 1595 |
| Analysis failed | 0 of 1595 (0%, 95% CI 0–0%) |
| M is not a mistake or blunder for our engine (rule 1: no detector looks at it) | 10 of 1595 (1%, 95% CI 0–1%) |
| M is a mistake or blunder | 1585 |
| of those: `ALLOWED_KNIGHT_FORK`: **agreement with the theme** | 786 of 1585 (50%, 95% CI 47–52%) |
| of those: `HANGING_PIECE`, the first solution move or the forking move takes a piece: expected difference (rule 2) | 92 of 1585 (6%, 95% CI 5–7%) |
| of those: `HANGING_PIECE`, other | 0 of 1585 (0%, 95% CI 0–0%) |
| of those: no finding | 707 of 1585 (45%, 95% CI 42–47%) |
| of those: agreement counting the expected difference | 878 of 1585 (55%, 95% CI 53–58%) |

### Neither `hangingPiece` nor `fork`

| Row | Puzzles |
|---|---|
| Sampled | 1576 |
| Analysis failed | 0 of 1576 (0%, 95% CI 0–0%) |
| M is not a mistake or blunder for our engine (rule 1: no detector looks at it) | 158 of 1576 (10%, 95% CI 9–12%) |
| M is a mistake or blunder | 1418 |
| of those: no finding: **agreement with the themes** | 1309 of 1418 (92%, 95% CI 91–94%) |
| of those: `HANGING_PIECE` | 100 of 1418 (7%, 95% CI 6–9%) |
| of those: `ALLOWED_KNIGHT_FORK` | 9 of 1418 (1%, 95% CI 0–1%) |
