# Detector evaluation on Lichess puzzles: development split

**Agreement with Lichess themes**, not accuracy, precision or recall: the themes are rule-based tags, not ground truth, and they differ from our rules on purpose (ADR 0009). Shares are of the puzzles where M is a mistake or blunder for our engine, with Wilson 95% intervals.

- Detectors: `hanging-0.4`, `knight-fork-0.1`
- Engine: Stockfish 19, depth 16, 1 thread, 64 MB hash
- Sample: seed `blindspot-eval-sample-v1`, 2000 per category before the split; split blindspot-eval-v1 (20% development, 80% test)
- Puzzle file SHA-256: `5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a`
- Run: 2026-12-06T11:49:13+00:00, commit `1b2b76e23e93`, 587.6 s (0.485 s per position), 0 failed

### Lichess theme `hangingPiece`

| Row | Puzzles |
|---|---|
| Sampled | 382 |
| Analysis failed | 0 of 382 (0%, 95% CI 0–1%) |
| M is not a mistake or blunder for our engine (rule 1: no detector looks at it) | 44 of 382 (12%, 95% CI 9–15%) |
| M is a mistake or blunder | 338 |
| of those: `HANGING_PIECE`: **agreement with the theme** | 192 of 338 (57%, 95% CI 51–62%) |
| of those: `ALLOWED_KNIGHT_FORK` | 0 of 338 (0%, 95% CI 0–1%) |
| of those: no finding | 146 of 338 (43%, 95% CI 38–49%) |

### Lichess theme `fork`, forking piece a knight

| Row | Puzzles |
|---|---|
| Sampled | 405 |
| Analysis failed | 0 of 405 (0%, 95% CI 0–1%) |
| M is not a mistake or blunder for our engine (rule 1: no detector looks at it) | 2 of 405 (0%, 95% CI 0–2%) |
| M is a mistake or blunder | 403 |
| of those: `ALLOWED_KNIGHT_FORK`: **agreement with the theme** | 203 of 403 (50%, 95% CI 46–55%) |
| of those: `HANGING_PIECE`, the forking move takes a piece: expected difference (rule 2) | 2 of 403 (0%, 95% CI 0–2%) |
| of those: `HANGING_PIECE`, other | 24 of 403 (6%, 95% CI 4–9%) |
| of those: no finding | 174 of 403 (43%, 95% CI 38–48%) |
| of those: agreement counting the expected difference | 205 of 403 (51%, 95% CI 46–56%) |

### Neither `hangingPiece` nor `fork`

| Row | Puzzles |
|---|---|
| Sampled | 424 |
| Analysis failed | 0 of 424 (0%, 95% CI 0–1%) |
| M is not a mistake or blunder for our engine (rule 1: no detector looks at it) | 33 of 424 (8%, 95% CI 6–11%) |
| M is a mistake or blunder | 391 |
| of those: no finding: **agreement with the themes** | 363 of 391 (93%, 95% CI 90–95%) |
| of those: `HANGING_PIECE` | 27 of 391 (7%, 95% CI 5–10%) |
| of those: `ALLOWED_KNIGHT_FORK` | 1 of 391 (0%, 95% CI 0–1%) |

## Disagreements (development split only)

- Lichess theme `hangingPiece`, none (146): 069i5, 0h2q2, 0sPXX, 1F0GJ, 1HiBl, 1N1zr, 1Q1oL, 1odWK, 2Ttbc, 2ySvk, 3uHYN, 4FXKn, 4HYEC, 4kiNt, 4li2I, 5KPM5, 5iS3l, 6CJ2y, 7SP99, 8XggH, 8gXdF, 9BaEm, 9DTSF, 9UyIB, 9swwa, AheoD, BAD7R, CpxEM, CrZn8, D0QEY, D5B9t, DZYe2, DcZ9z, E6Dse, ElbMG, FeksS, GK2BQ, H4pyS, HE9UZ, I6oW0, IdaWz, IwcJC, IxeVb, J4DK6, J9CHB, KNbtG, KQYwV, KSQk4, Kn14r, LSp7H, LngcK, M7Lme, N8Wbc, NFGPm, NJ481, NR5ib, NfJIi, OhTTS, OoDcd, PtrzP, Q2nUF, QG8Wu, QHSRW, RW9pI, RdjXK, RqsCi, Rvbz5, Rxujy, SUMgF, UUwUQ, UfSx5, VnRX8, X8kDn, XzIoY, ZgICz, a6IMe, aAlzG, aITsU, aJ4V4, aaTTH, bV32s, cD0e5, dVIMZ, dVlT8, drRwh, dynuQ, eUTnA, ew9nN, fI9Jo, fiIUr, fmHZx, fqMoL, h3GmD, hK3QF, hVr2q, hdE8n, iZZtJ, ia2pU, icf95, jAwGZ, jPQM6, jeE28, kLadc, kZhdV, l5M8G, lBXIs, lfqxN, mSigl, mxbo3, n9cDs, o0IXV, oGRzF, pDuu9, pP59Z, ppMpi, qD3Mm, qLua7, qtVhS, rEqX2, riHCx, rqXng, s5K3G, tEKMI, u0s9G, u1o5o, uBfrq, uIwV3, uUmA8, usoSp, vBbCk, vRWE8, vWiuK, w4beu, w8Tmh, wVNK1, wftC1, xAymf, yGVo2, yI0Uv, yJXoZ, ygrUn, zP7Vc, zW1bw, zXUOq, zatW6, zuAsN
- Lichess theme `fork`, forking piece a knight, hangingPiece (24): 2j5Vu, 5HSwp, 6tmVH, 8rnto, F4cNd, FKBZK, G4xGw, GbmWE, HVwSM, JLaSv, Kzi0r, O8lEt, OKAeU, T1sbq, TfW3L, U9C1z, UCkBF, etjT2, fCidA, g4UPN, hz8W1, mCTJA, x1N7z, xxks3
- Lichess theme `fork`, forking piece a knight, none (174): 0YsNq, 0fK15, 2SWuM, 2ctEk, 3KtqI, 3MsqD, 3RjML, 49CDJ, 4TOsW, 52caq, 52jxO, 5JcO6, 5Zdxj, 5cEQo, 6Bv8Z, 6R7vJ, 6VOFS, 6Wajm, 6XhyF, 6ejau, 6iqrS, 6yv7r, 7NUhZ, 85IuD, 8lLDu, 8m204, 8ouB0, 8s8OR, 9DNF9, 9YH8h, 9b2he, A8yGP, BDNRa, BS1qe, CERtA, DCQbk, DLnPU, DVIq3, Dfl1C, Dvggt, E046U, EVsRO, Ewfmh, FykV4, GTZK3, GxZ8s, H9Ud1, Hn5BV, IE2TK, IEUII, ImRN6, Ins90, Iqmi7, J4dSX, JSQmY, JUAJa, JauYz, JtjvE, KIhbR, KPlgO, KRSaf, KeOkQ, KmJfj, LAvYw, LCTzU, LPcB6, LQGuu, LfaAr, MuT2W, NYrgk, Ov2AB, OwFaG, PGwKM, PrUOG, Q35ii, QdY2l, R4y87, R6Cvh, RLq6w, RgHjx, RyoUH, SKxu7, SbGb7, TMDAT, TaZ75, UEmvR, UG9Kw, UmWJd, UnnMS, V06cl, V3xEM, VIFz9, VmoNO, WSsuG, XAG45, XKRLj, Y0kPJ, YQCZJ, YX7m9, YY7ha, ZMs5Q, ZXnvi, ZhAt1, cgNTs, d7RaP, dUf9y, dk8IS, dogZp, e309u, eGQIg, ea7H6, ecwc3, fDcs5, fG4D3, fxqRr, gLZVF, gR0BK, gyihC, gyo66, hSV97, hnLsM, hoJhY, iI4do, iunnq, j3MtO, jNOtC, kIVh9, kZhl4, ksJcQ, llEVZ, llYng, lwYwA, mPzd9, mR36v, mW6Pr, mnoZf, nVNwz, oCB8E, oHGCa, or3zV, pGItf, paHIE, pdEc6, porib, qtnxD, s4cAd, sOjWp, t15O1, tGctC, tVwOl, tgZfU, tkvoi, uAIxd, uEd0l, uIZYU, uORdl, ugKBP, ukQSC, umdmB, usZTT, uwRzJ, uyJOu, vWhYQ, vbyfR, w5Y7c, wJGUk, x4Wph, xBpYg, xNNj5, xph2y, y6ZLi, yKwdn, zNn3P, znWTo
- Neither `hangingPiece` nor `fork`, hangingPiece (27): 0IBao, 2bhRm, 4nojR, A26gq, CpSKT, Gmbqb, GrOeI, HkQ6q, IXQpj, JIgdG, Moos2, OiN4t, Pnoqi, Silbf, UjnvS, VDcEI, ZKYBQ, dCF3V, e74AY, fqTXV, kvHlg, luIOy, maLsh, naoxl, p0ci9, rv8CV, sg0e9
- Neither `hangingPiece` nor `fork`, knightFork (1): AYEKg
