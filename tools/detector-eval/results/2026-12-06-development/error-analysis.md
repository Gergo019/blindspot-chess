# Error analysis: development split, 2026-12-06

Development split only (ADR 0009), with `hanging-0.4` and `knight-fork-0.1`; the run is in `report.md` and `run.json` next to this file.

**Method:**
- For every puzzle where the detectors and the Lichess theme disagree (and M is a mistake or blunder for our engine), the pinned engine was run again on the puzzle position, as `/analyze` does.
- The detector's rules were then walked in their own order, with their own helper functions, to find the first rule that stops the detector. The detectors were not changed.
- A few positions of each class were also checked by hand. The engine's first reply equals the puzzle's first solution move in every disagreeing puzzle (372 of 372), so the differences come from the rules, not from a different engine line.

Nothing here changes a rule or a threshold. The possible detector issues at the end are for separate issues.

## `hangingPiece` puzzles where no detector fired (146)

| Reason | Count | Why the detector and the theme differ |
|---|---|---|
| A forced mate against the user | 67 | Every one also carries the `mate` theme (51 `mateIn1`). ADR 0004's rule 5 leaves mating lines to a future motif on purpose. |
| The line is still forcing at the 8-ply cap | 52 | The capture sequence or the checks run past 8 plies, so the window is unfinished. This is the known miss of ADR 0004 (#41). |
| Less than 2 behind the engine's best line | 12 | The piece is won, but the engine's best move loses material too (e.g. `wVNK1`: Qxa1+ wins the rook, the best line also gives it), so the move costs less than 2. That is rule 3, as intended. |
| Exchange on the square: net loss below 2 or unfinished | 11 | M was a capture, the reply takes back on that square, and the exchange there nets less than 2. That is rule 2's exchange case, as intended. |
| The played line itself loses less than 2 | 4 | The guard (rule 4): the line wins something back within the window. |

- **Mate (67):** 069i5, 0h2q2, 1F0GJ, 1N1zr, 1Q1oL, 2ySvk, 4li2I, 5iS3l, 9DTSF, 9UyIB, AheoD, CpxEM, CrZn8, DZYe2, DcZ9z, FeksS, H4pyS, HE9UZ, I6oW0, IxeVb, J4DK6, J9CHB, KQYwV, KSQk4, Kn14r, M7Lme, NJ481, NR5ib, OoDcd, PtrzP, RdjXK, Rvbz5, SUMgF, UUwUQ, X8kDn, a6IMe, aaTTH, bV32s, cD0e5, dVIMZ, dynuQ, fmHZx, h3GmD, hVr2q, hdE8n, ia2pU, jeE28, kLadc, kZhdV, lBXIs, mxbo3, oGRzF, ppMpi, qtVhS, rEqX2, s5K3G, u0s9G, uBfrq, uUmA8, vBbCk, vWiuK, w4beu, w8Tmh, yJXoZ, ygrUn, zP7Vc, zatW6
- **Unfinished window (52):** 0sPXX, 1HiBl, 2Ttbc, 3uHYN, 4FXKn, 4HYEC, 4kiNt, 5KPM5, 6CJ2y, 7SP99, 9BaEm, BAD7R, D0QEY, D5B9t, E6Dse, ElbMG, GK2BQ, IdaWz, KNbtG, N8Wbc, NfJIi, OhTTS, Q2nUF, QG8Wu, RW9pI, RqsCi, Rxujy, UfSx5, VnRX8, XzIoY, ZgICz, aAlzG, aITsU, aJ4V4, dVlT8, fI9Jo, fiIUr, fqMoL, icf95, jAwGZ, jPQM6, mSigl, n9cDs, o0IXV, pDuu9, pP59Z, riHCx, rqXng, tEKMI, wftC1, yI0Uv, zW1bw
- **Less than 2 behind the best line (12):** 8gXdF, 9swwa, LngcK, eUTnA, ew9nN, qD3Mm, qLua7, uIwV3, usoSp, vRWE8, wVNK1, zXUOq
- **Exchange on the square (11):** 1odWK, 8XggH, IwcJC, NFGPm, QHSRW, hK3QF, lfqxN, u1o5o, xAymf, yGVo2, zuAsN
- **Guard (4):** LSp7H, drRwh, iZZtJ, l5M8G

## Knight-fork puzzles where `HANGING_PIECE` fired, and the forking move takes nothing (24)

All 24 have the same cause. **The puzzle's first solution move already wins a piece by capture** (Qxe5, Rxf1+, Qxc3 and so on), and the knight fork comes later in the line. By rule 2 of ADR 0004 and ADR 0006, a first reply that captures a knight, bishop, rook or queen is a hanging piece, so `HANGING_PIECE` is our rules' intended verdict. The report counts these as "other", because the expected-difference row (rule 2) only looks at the forking move itself; see "For ADR 0009" below.

2j5Vu, 5HSwp, 6tmVH, 8rnto, F4cNd, FKBZK, G4xGw, GbmWE, HVwSM, JLaSv, Kzi0r, O8lEt, OKAeU, T1sbq, TfW3L, U9C1z, UCkBF, etjT2, fCidA, g4UPN, hz8W1, mCTJA, x1N7z, xxks3

## Knight-fork puzzles where no detector fired (174)

| Reason | Count | Why the detector and the theme differ |
|---|---|---|
| The engine's reply is not a knight move | 55 | The fork comes later in the line, after a check, a sacrifice or an attraction (`attraction` 20, `sacrifice` 20). Rule 2 needs the first reply to be the knight move: ADR 0006's known miss "forks after a forcing sequence". |
| The line is still forcing at the 8-ply cap | 48 | As for the hanging pieces: the window is unfinished (#41). |
| The knight does not take a target at PV ply 3 or 5 | 29 | Rule 4. Examples: in `6Bv8Z` Ne2+ forks the king and the rook on c1, but a rook takes c1 first and the knight only takes back at PV ply 7. In `6XhyF` Nxh6+ is a sacrifice: the knight is taken (gxh6), a refuted fork in our terms. |
| Fewer than 2 targets after the knight move | 20 | The knight's first move attacks fewer than two targets of rule 3; the fork is a later knight move (e.g. `5cEQo`: Nf6+ is a discovered check, the fork is Nh5+ two moves later; `IEUII`: a quiet Nh4, the fork Ng6+ at PV ply 5). Also the forks of defended minor pieces or pawns, which rule 3 does not count. |
| The engine's knight reply takes a piece | 7 | Rule 2 makes these hanging-piece cases, but the hanging-piece detector does not fire either (another of its rules stops it). |
| Less than 2 behind the engine's best line | 6 | Rule 5: the best line loses material too. |
| A forced mate against the user | 6 | Rule 6, as intended. |
| The played line itself loses less than 2 | 3 | The guard of rule 5. |

- **Not a knight move first (55):** 2ctEk, 3RjML, 5JcO6, 6R7vJ, 6iqrS, 6yv7r, 7NUhZ, 85IuD, 9YH8h, DCQbk, DVIq3, Dvggt, Ewfmh, H9Ud1, Hn5BV, Iqmi7, J4dSX, JauYz, KRSaf, KmJfj, LCTzU, Ov2AB, PGwKM, QdY2l, R4y87, SbGb7, UEmvR, UnnMS, VmoNO, XKRLj, YX7m9, ZMs5Q, ZXnvi, cgNTs, e309u, eGQIg, fDcs5, gR0BK, gyo66, j3MtO, lwYwA, mPzd9, mW6Pr, or3zV, pGItf, porib, s4cAd, tGctC, tVwOl, uAIxd, umdmB, usZTT, w5Y7c, wJGUk, yKwdn
- **Unfinished window (48):** 0YsNq, 2SWuM, 3KtqI, 3MsqD, 52jxO, 6VOFS, 6Wajm, 8lLDu, 8s8OR, 9DNF9, Dfl1C, E046U, FykV4, GxZ8s, ImRN6, Ins90, KIhbR, LAvYw, LPcB6, LQGuu, NYrgk, OwFaG, R6Cvh, RLq6w, RgHjx, RyoUH, TaZ75, Y0kPJ, YQCZJ, ZhAt1, d7RaP, fxqRr, hoJhY, kIVh9, kZhl4, ksJcQ, llYng, mnoZf, oCB8E, oHGCa, pdEc6, qtnxD, t15O1, ugKBP, uyJOu, xBpYg, xNNj5, y6ZLi
- **Rule 4 (29):** 6Bv8Z, 6XhyF, 9b2he, A8yGP, DLnPU, GTZK3, IE2TK, JUAJa, JtjvE, KPlgO, KeOkQ, Q35ii, SKxu7, TMDAT, UmWJd, VIFz9, XAG45, fG4D3, hSV97, iunnq, nVNwz, paHIE, tgZfU, tkvoi, ukQSC, vbyfR, x4Wph, xph2y, znWTo
- **Rule 3 (20):** 49CDJ, 5cEQo, 8m204, BDNRa, BS1qe, IEUII, PrUOG, WSsuG, dUf9y, dk8IS, dogZp, ea7H6, gLZVF, gyihC, hnLsM, iI4do, llEVZ, mR36v, uORdl, zNn3P
- **Knight reply takes a piece (7):** 4TOsW, 52caq, 6ejau, CERtA, UG9Kw, V3xEM, uEd0l
- **Less than 2 behind the best line (6):** 5Zdxj, JSQmY, MuT2W, V06cl, jNOtC, sOjWp
- **Mate (6):** 0fK15, 8ouB0, EVsRO, LfaAr, ecwc3, uwRzJ
- **Guard (3):** YY7ha, uIZYU, vWhYQ

## Puzzles with neither theme where a detector fired (28)

- **`HANGING_PIECE` (27):** the first reply wins material by capture, and Lichess tagged these puzzles by other themes (`advantage`, `deflection`, `intermezzo`, `capturingDefender`, `sacrifice`), not `hangingPiece`. Its tag is narrower than our rule. Example `0IBao`: Rfd1?? allows Qxd1+ and Rxb4.
  0IBao, 2bhRm, 4nojR, A26gq, CpSKT, Gmbqb, GrOeI, HkQ6q, IXQpj, JIgdG, Moos2, OiN4t, Pnoqi, Silbf, UjnvS, VDcEI, ZKYBQ, dCF3V, e74AY, fqTXV, kvHlg, luIOy, maLsh, naoxl, p0ci9, rv8CV, sg0e9
- **`ALLOWED_KNIGHT_FORK` (1):** `AYEKg`, Qe4?? Nf6+ Kh8 Nxe4. A clean knight fork that wins the queen, tagged `pin`, not `fork`: the theme is missing.

## Findings for separate issues (not fixed here)

- **Forks after a forcing first move** (55 of 403 knight-fork puzzles, plus most of the 20 of rule 3): rule 2 of `knight-fork-0.1` only looks at the first reply. This is the known miss of ADR 0006; the numbers show its size.
- **The 8-ply cap** stops 52 hanging-piece and 48 knight-fork puzzles: the largest single cause after mates. This is evidence for #41.
- **Rule 4, recapture by the knight later:** a fork whose target is first taken by another piece, with the knight taking back later (`6Bv8Z`), is not counted. This is a question for a future `knight-fork-0.2`, not a bug.
- **Mating lines** (67 hanging-piece puzzles) are excluded on purpose; a mate motif is future work (ADR 0004).

## For ADR 0009

The expected difference of rule 2 is defined on the forking move only: "the forking move itself captures a piece", 2 of 403 here. The 24 puzzles above show a second, equally expected case: the puzzle's first solution move captures a piece before the fork. Whether the report should count those as an expected difference too is a decision for the ADR. This run does not count them, and they are shown as their own class here.
