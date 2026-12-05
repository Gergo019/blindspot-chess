# 0006: Knight-fork detector

- Status: accepted
- Date: 2026-12-05 (the open questions of the draft were decided the same day, see [Decisions on the open questions](#decisions-on-the-open-questions))
- Version described: `knight-fork-0.1`
- Spec: [#26](https://github.com/Gergo019/blindspot-chess/issues/26), from the code review of 2026-11-14. That review predates `hanging-0.3` and `hanging-0.4` ([#31](https://github.com/Gergo019/blindspot-chess/issues/31)), so this ADR corrects the spec where it no longer matches [ADR 0004](0004-hanging-piece-detector.md) or the code (see [Corrections to the #26 spec](#corrections-to-the-26-spec)).

## Context

The second Phase 2 motif is the knight fork: a user's move that lets an opponent knight attack two valuable targets at once and win one of them. `HANGING_PIECE` ([ADR 0004](0004-hanging-piece-detector.md)) does not report it, because its rule 2 needs the opponent's first reply to capture a piece, and a fork's first move usually captures nothing (it is a check or a quiet move).

The fork has to be judged the same way as the hanging piece: the user's mistake by the engine's classification, the line by the engine's PV, and the loss against the engine's best line over the same window. A fork that the engine does not cash in, or that wins nothing, is no finding.

The backend already reserves the motif: `Motif.ALLOWED_KNIGHT_FORK` exists with `hasDetector = false`, the database allows it in `mistake_findings.motif` (V1), and the frontend has its type and label ("Allowed knight fork").

## Decision

### Scope

1. **The knight fork is its own motif, `ALLOWED_KNIGHT_FORK`, detector id `knight-fork-0.1`.** It is mutually exclusive with `HANGING_PIECE` by rule 2, because "the opponent's first move wins a piece" and "the opponent's first move sets up a double attack" are different blind spots and need different lessons. Queen forks (N8) and other double attacks are out of scope. [#35](https://github.com/Gergo019/blindspot-chess/issues/35) stays open: this ADR settles only the knight case.
2. **The known misses stay misses in 0.1:** N10 and other forcing lines belong to [#41](https://github.com/Gergo019/blindspot-chess/issues/41); discovered attacks; forks the engine only holds as a threat. A wider window would change the hanging-piece measure as well, so it is decided once, in #41, on real-game data.
3. **The first release covers the detector, the API, storage and the findings screen.** The journey unit for knight forks comes later, as an amendment of [ADR 0008](0008-learning-journey.md): a unit needs enough findings to fill lessons, and those findings only exist after the detector has run on real games. What that unit will need from this ADR is listed under [For the journey unit](#for-the-journey-unit).

### Plies

Two numberings are used, as in the code:

- **PV ply:** the engine's PV after M. PV ply 1 (p1) is the opponent's first move, the forking move.
- **Window ply:** the played line as `hanging-0.4` cuts it, with M as window ply 1. PV ply *k* is window ply *k* + 1.

### Rules

An `ALLOWED_KNIGHT_FORK` finding is reported for a user move M when **all** of these hold:

1. **M is the user's move and is classified `MISTAKE` or `BLUNDER`**, the same as rule 1 of ADR 0004 (a drop in winning chances of at least 0.2 or 0.3, `classify.py`).
2. **p1 is an opponent knight move to a square s, and it does not capture a user knight, bishop, rook or queen.** A pawn capture is allowed (F5). If p1 captures one of those pieces, it meets rule 2 of ADR 0004 instead. The two rules are exact complements (`CAPTURABLE` in `hanging_piece.py`), so a move gets at most one of the two motifs.
3. **At least two targets are attacked by the knight from s after p1:**
   - the king, if the knight itself gives the check (a discovered check does not count, N5);
   - a queen or a rook, defended or not;
   - a bishop or a knight, but only if the user has no legal recapture on its square after the knight takes it;
   - never a pawn.
4. **The fork is cashed in the PV.** At PV ply 3 or 5, the same knight, still on s, captures one of the targets on its square. If the user captures the knight first, or the knight leaves s without taking a target, there is no finding (N1, N6). This excludes refuted forks, decoys and illusory attacks.
5. **Net material loss of at least 2, measured as in `hanging-0.4`**, with one change to the window:
   - **Same loss measure as ADR 0004.** The loss is measured against the best line, with the same piece values (P=1, N=B=3, R=5, Q=9) and the same played-line guard (rule 4 of ADR 0004: the played line itself loses at least 2).
   - **A window that still ends on a forcing ply gives no finding**, as in ADR 0004.
   - **The one deliberate deviation from `hanging-0.4`: the window always reaches the knight's capture.** The window is at least 4 plies, and at least long enough to include the knight's capture (window ply = capture PV ply + 1). It is then extended one ply at a time while the last ply of either line was forcing (a capture, a check, or the reply to a check), up to 8.
   - **Why: F1.** With the `hanging-0.4` window alone, F1's window stops at window ply 4 (Rac8, a quiet move), before Nxa1 at window ply 6, and measures a loss of 0. With it, the window runs to window ply 8 (Nxa1 and Rxa1 are captures, Qb4 is quiet) and measures 2.
   - **Desperado gains reduce the loss automatically.** This covers the forked piece capturing something before it falls.
   - **The exchange-on-the-square case of ADR 0004 (rule 2) never applies here,** because p1 never captures a piece.
6. **No forced mate against the user**, the same as rule 5 of ADR 0004: neither a checkmate inside the played window, nor an engine score after M that is a mate against the user.

**Evidence line:** the played window without M, in UCI, space-separated: it starts with the forking move p1. This is the same shape as ADR 0004.

Like `hanging_piece.py`, the detector is a pure function with the same inputs, and it never calls the engine. Those inputs are:
- the position before M, M and M's classification;
- the engine's PV and score after M;
- the engine's PV before M (the best line).

It reuses the hanging-piece window code (`_replay`, `_cut`, `material_balance`), with the capture floor added (rule 5: the window always reaches the knight's capture).

### Facts

The facts are typed claims ([ADR 0003](0003-facts-first-explanations.md)), in the JSON keys the API uses:

| Fact | Type | Meaning |
|---|---|---|
| `forkSquare` | square, e.g. `"e2"` | s: where the knight lands with p1 |
| `knightFrom` | square | where the knight starts, before p1 |
| `givesCheck` | boolean | the knight itself checks the user's king with p1 |
| `targets` | list of `{piece, square, defended}`, at least 2 | everything rule 3 counts, after p1. `piece` is `king`, `queen`, `rook`, `bishop` or `knight`. `defended` means a user piece attacks the square after p1 (always `false` for the king, and for a bishop or knight by rule 3) |
| `captured` | `{piece, square}` | the target the knight takes (rule 4) |
| `capturePly` | 3 or 5 | the PV ply of that capture, which is also its 1-based position in the evidence line |
| `materialLost` | integer, at least 2 | rule 5: the best line's balance minus the played line's, at the end of the window |
| `forkType` | `ROYAL`, `KING_AND_PIECE` or `TWO_PIECES` | `ROYAL`: the king and the queen are targets. `KING_AND_PIECE`: the king and another piece. `TWO_PIECES`: no king |
| `movedPiece`, `movedFrom`, `movedTo` | piece, square, square | the user's move M, as in ADR 0004 |
| `cause` | `WALKED_INTO`, `REMOVED_GUARD`, `IGNORED_THREAT` or `OTHER` | Why M allowed the fork. The first value that holds is used, in this order: `WALKED_INTO` (the moved piece is a target), `REMOVED_GUARD` (the moved piece attacked s before M), `IGNORED_THREAT` (p1 would already have been a fork meeting rules 2 and 3 before M), `OTHER` |

`cause` is one value, and the order above decides when several hold ([decision (a)](#decisions-on-the-open-questions)). In F7 both `WALKED_INTO` and `REMOVED_GUARD` hold, because the queen guarded e2 and steps onto c3, so F7's cause is `WALKED_INTO`.

Every finding records its `detectorVersion`, `knight-fork-0.1`.

### Double counting

| Rule | Where | How |
|---|---|---|
| **One finding per user move.** | Holds by construction | Rule 2 here and rule 2 of ADR 0004 are complements, so no extra code is needed. A test asserts it on N4 (hanging piece only) and F2 (knight fork only). The database's unique key (`move_evaluation_id`, `motif`) would allow two motifs on one move, so the guarantee lives in the detectors. |
| **A hanging piece that follows from a fork is marked, and is not counted as a second blind spot.** | Analysis service, in `analyze_game` | That is the only place that sees a game's findings and moves in order. A `HANGING_PIECE` finding at user ply *k* + 2 gets the fact `consequenceOfPly: k` when all of these hold: there is a knight-fork finding at user ply *k*; the opponent actually played its p1 at ply *k* + 1; and the hanging finding's `piece` and `square` are one of that finding's `targets`. The spec did not require the fork to have been played in the game. Without that condition, any later hanging piece on a target's square would count as a consequence, even if the fork never happened. |
| **Consequences are left out of the pattern counts.** | Backend, `MistakeFindingRepository.countGamesByMotif` | Its game count per motif would ignore findings whose facts carry `consequenceOfPly`, as a native query on the JSONB `facts` column. The query is JPQL today. The report counts distinct **games** per motif (README, "Report"), so this changes the count only when the consequence is the game's only `HANGING_PIECE` finding. |
| **No rule for a fork repeated on the next user move.** | Nowhere in 0.1 | Two identical forks on consecutive user moves (the same `forkSquare` and targets, the fork not played in between) are **two findings**. The spec's rule to keep only the first is dropped from `knight-fork-0.1`, for two reasons. It never changes the pattern counts, which count games, not findings. And rule 1 makes the case rare: when the fork is already on the board before the second move, the evaluation before that move counts it, so the move is seldom a `MISTAKE` or `BLUNDER`. The rule can be added in a later version, in `analyze_game`, if real data shows it matters. |

### What changes where

This section is the design only; the implementation is #26.

**Analysis service (`app/models.py`, `app/engine.py`):**
- **`Finding` becomes a union discriminated by `motif`:**
  - `HANGING_PIECE` with `HangingPieceFacts`: today's `FindingFacts`, plus the optional `consequenceOfPly`;
  - `ALLOWED_KNIGHT_FORK` with `KnightForkFacts`: the table above.
- **No change for existing hanging-piece findings:** the JSON of a hanging-piece finding stays the same, and `consequenceOfPly` is left out when it is not set.
- **`analyze_game` runs both detectors** on each user move, then applies the one game-level rule above (`consequenceOfPly`).
- **`consequenceOfPly` doesn't change the hanging-piece detector's version.** It is set by the game-level rule, not by `hanging_piece.detect`, so `detectorVersion` stays `hanging-0.4` ([decision (b)](#decisions-on-the-open-questions)).

**Backend API client (`AnalyzeApi`):**
- **Today:** `FindingDto.facts` is one record. Its Javadoc still says "detector hanging-0.2", which is stale.
- **Change:** it becomes a sealed interface with one record per motif, chosen by the finding's `motif`. As built in slice A (#129), the facts are typed by motif in `AnalysisService.store`, strict on write and lenient on read, not through Jackson's external type id in the HTTP client.
- **Validation:** a fork finding with missing or mistyped facts then fails the mapping, which is already an `INVALID_RESPONSE` in `AnalysisService.store` ([ADR 0005](0005-failure-handling-in-background-analysis.md)).

**Backend storage:**
- **No migration.** `mistake_findings.facts` is JSONB (V2) and stores either shape. The motif check constraint has allowed `ALLOWED_KNIGHT_FORK` since V1.
- **`Motif.ALLOWED_KNIGHT_FORK` gets `hasDetector = true`** in the PR that ships the detector. From then on, the pattern report lists it, also with zero games.

**Backend findings API (`FindingResponses`, `FindingReadService`):**
- **Today:** `Facts` is one record with nullable hanging-piece fields. A fork's facts would read as all nulls and show nothing.
- **`Facts` becomes a sealed interface:** `HangingPieceFacts | KnightForkFacts`, read by the finding's motif.
- **The JSON keeps the same structure:** the response already carries `motif` next to `facts`.
- **`LessonFilling` and `LessonService`** read only hanging-piece facts (`factsByFinding(UNIT.motif())`), so they take `HangingPieceFacts`.
- **Lessons leave out consequence findings:** when hanging-piece lessons fill, findings with `consequenceOfPly` are left out ([decision (c)](#decisions-on-the-open-questions)).

**Frontend (`api/types.ts`, `findings/labels.ts`, `findings/factRenderers.ts`):**
- **Types:** `FindingSummary` and `FindingDetail` become unions on `motif`, each with its own facts type. `Motif` and the label already include the knight fork.
- **Renderers:** ADR 0007's rule (every fact has a renderer, enforced by `satisfies Record<keyof Facts, FactRenderer>` and `factRenderers.test.ts`) becomes one renderer map per motif.
- **What the fork's renderers mark:**
  - `forkSquare` and `knightFrom` as evidence;
  - each target's square;
  - the captured target.
- **Wording:** the hanging-piece wording ("Piece lost", the exchange-on-the-square hint) stays with the hanging-piece map.

**Pattern counts:**
- Counted in the backend, as today. The two changes are `hasDetector` and the consequence exclusion above. The threshold rule ([`PatternRule`](../../backend/src/main/java/io/github/gergo019/blindspot/analysis/PatternRule.java)) is unchanged.

**Drills:**
- **Fork drills are prepared as findings arrive** ([decision (d)](#decisions-on-the-open-questions)). `DrillPreparationRepository` prepares a "Find a safe move" drill for every finding, whatever its motif, so the backend asks `POST /judge` for each fork finding too. When the fork unit comes, its drills already exist, and no backfill is needed.
- **A drill whose motif has no unit in the curriculum is never offered anywhere.**
  - **Lessons:** they fill only from their unit's motif, so this already holds.
  - **The SM-2 review queue screen (not built yet):** this is a requirement for it. It must show only drills whose motif has a unit in the curriculum, not every drill that has a review date.

### For the journey unit

The knight-fork unit will be an amendment of ADR 0008, and its design is not part of this ADR. What it can rely on from here:

- **Per-move verdicts for each fork position**, from `POST /judge`, through the existing drill preparation (above). "Find a safe move" needs no fork-specific code.
- **Facts that name the fork:** `forkSquare`, `knightFrom`, `targets` with their squares, `captured` and `forkType`. A "See the fork" task, and a lesson order like ADR 0008's (for example royal forks first), can use them without reading the PV again.
- **`cause`**, if the unit explains why the move allowed the fork.

## Consequences

- **Reproducible like a hanging piece.** Findings rest on the engine's classification, its PV and its best line, the same as a hanging piece, so a finding is reproducible with the same engine version and settings.
- **A finding is a fork the engine actually plays out and wins material with**, measured against the engine's best line. A fork that is refuted (N6), abandoned (N1) or only a threat is not reported.
- **Larger losses than the issue's.** `materialLost` can be larger than the piece the knight takes, for the same reason as in ADR 0004: it includes what the best move would have won (F2 and F4: 7, where the issue says 6).
- **A different window from `hanging-0.4`, on purpose.** The window always reaches the knight's capture (rule 5), because F1 is otherwise judged before the knight takes anything. This applies only to this detector, so the two windows differ when a fork is cashed at PV ply 5. The hanging-piece window does not change.
- **Fork drills exist before they can be used.** They are prepared as findings arrive (decision (d)), and must never be offered until a unit for their motif is in the curriculum: not in a lesson, and not in the future SM-2 review queue screen. The review queue has to filter by motif for this; lessons already do.
- **Repeated forks are counted as findings, not merged.** Two identical forks on consecutive user moves give two findings, and so two drills. The pattern report is not affected.
- **Pattern counts.** A game with a knight fork and its consequence counts once for each motif only if it has another, independent hanging piece; otherwise it counts for the knight fork only.

## Known misses in 0.1

- **Forks after a forcing sequence, and forcing lines past the window (N10).** In `5rk1/pb4pp/8/3n4/8/8/PP4PP/3Q1RK1 w`, Qc2 loses the queen after Rxf1+ Kxf1 Ne3+ Ke2 Nxc2.
  - **Neither detector reports it.** p1 captures a rook, so by rule 2 it is a hanging-piece case, not a knight fork. `hanging-0.4` gives no finding either, because both windows still end on a forcing ply at the 8-ply cap.
  - **Owner:** [#41](https://github.com/Gergo019/blindspot-chess/issues/41).
- **Discovered attacks and discovered checks.** Only the knight's own attacks count (N5).
- **Forks the engine only holds as a threat** and never cashes in within PV ply 5.
- **Queen forks and other double attacks (N8)**, for [#35](https://github.com/Gergo019/blindspot-chess/issues/35).

## Verification

Checked on 2026-12-05 against `main` at `b63c914`.
- **Legality:** every FEN is legal (`is_valid()`), every move of every line is legal, and the side to move is as stated.
- **Engine:** Stockfish 19 at depth 16, 1 thread and 64 MB hash, through the analysis service's own `Engine` and `classify`, in the analysis-service test image.
- **Architectures:** the results are identical on amd64 (CI) and arm64.
- **Loss columns:** "Loss (window)" uses the window with the capture floor (rule 5). "`hanging-0.4` window" is the window `hanging-0.4` alone would use.

### Must fire

| Id | FEN | M | Classification (cp before → after, White's view) | Engine PV after M (first plies) | Same as #26 | Window: `hanging-0.4` / with floor | Loss (window) | #26 loss |
|---|---|---|---|---|---|---|---|---|
| F1 | `r4rk1/pp2qppp/8/4p3/1nB1P3/8/PP3PPP/R2QK2R w - - 0 1` | Qh5 | BLUNDER (-183 → -540) | Nc2+ Ke2 Rac8 Bb3 Nxa1 Rxa1 Qb4 Qxe5 | yes | 4 (loss 0) / 8 | 2 | 2 |
| F2 | `r2q1rk1/pp3ppp/8/8/3n4/1Q4P1/PP3PBP/R4RK1 w - - 0 1` | Qc3 | BLUNDER (133 → -807) | Ne2+ Kh1 Nxc3 bxc3 Qf6 Rab1 | yes | 6 / 6 | **7** | 6 |
| F3 | `r4rk1/pp3ppp/8/8/1n6/5N2/PP3PPP/R4RK1 w - - 0 1` | Rfe1 | BLUNDER (2 → -600) | Nc2 Rad1 Nxe1 Rxe1 Rac8 g4 | yes | 6 / 6 | 2 | 2 |
| F4 | `r4rk1/pp3pbp/1q4p1/3N4/8/8/PP3PPP/R2Q1RK1 b - - 0 1` | Qc6 | BLUNDER (-111 → 799) | Ne7+ Kh8 Nxc6 bxc6 Qc2 Rac8 | yes | 6 / 6 | **7** | 6 |
| F5 | `r2q1rk1/pp3ppp/8/8/3n4/1Q4P1/PP2PPBP/R4RK1 w - - 0 1` | Qc3 | BLUNDER (280 → -815) | Nxe2+ Kh1 Nxc3 bxc3 Qd3 g4 | yes | 6 / 6 | 7 | 7 |
| F6 | `r4rk1/pp3ppp/8/8/3n4/8/PP3PPP/R1B2RK1 w - - 0 1` | Bf4 | BLUNDER (3 → -658) | Ne2+ Kh1 Nxf4 Rfd1 Rfd8 g3 | yes | 5 / 5 | 3 | 3 |
| F7 | `r2q1rk1/pp3ppp/8/8/3n4/6P1/PPQ2PBP/R4RK1 w - - 0 1` | Qc3 | BLUNDER (17 → -807) | Ne2+ Kh1 Nxc3 bxc3 Qf6 Rab1 | yes | 6 / 6 | 6 | 6 |

Additional checks on the F rows:
- **Rules:** in every F row, rules 2 to 4 hold on the engine's PV, and the played-line guard holds (the played line itself loses 2 to 7).
- **No hanging-piece finding:** `hanging-0.4` reports nothing on any F row.
- **F2 and F4 measure 7, not 6:** the best line wins a pawn (Qxb7 in F2, Qxb2 in F4). The issue's 6 is the loss against the balance before M, the `hanging-0.2` measure.
- **F1 is already -1.8 for White before M** and is still a `BLUNDER`, as the issue says.

### Must not fire

| Id | Checked how | Result |
|---|---|---|
| N1 | hand-written PV on F7's position | legal. Rules 2 and 3 hold, rule 4 fails: the knight leaves e2 with Nxg3+ at PV ply 3. The reason holds. |
| N2 | hand-written PV and classification | legal. Rule 3 fails: c3 and d2 can both be recaptured, so there are 0 targets. The reason holds. |
| N3 | F2 with a hand-set classification | legal. Rule 1 fails by construction. |
| N4 | engine | BLUNDER (90 → -1012), PV Nxe2+ Kh1 Nxc1 Rxc1 Re8, the same as #26. Rule 2 fails: p1 takes a rook. `hanging-0.4` fires: rook on e2, `materialLost` **12**, not the issue's 11, because the best line Bxb7 wins a pawn. |
| N5 | hand-written PV | legal. The check is discovered (Re8). The knight on c3 attacks only the queen, so there is 1 target and rule 3 fails. The reason holds. |
| N6 | hand-written PV and classification | legal. Rules 2 and 3 hold (rooks a1 and e1), rule 4 fails: the knight retreats with Nb4 at PV ply 5 after Re8+ and Rc1. The reason holds. |
| N7 | F2 with a hand-set mate score | Rule 6 fails by construction. |
| N8 | engine | BLUNDER (23 → -361), PV Qa5+ c3 Qxe5 Bd3, the same as #26. Rule 2 fails (p1 is a queen move). No hanging-piece finding either. |
| N9 | hand-written PV and classification | legal. Rule 2 fails: p1 is Qd6, not an opponent knight move. The user's own knight fork (Ne7+, PV ply 2) is never looked at. |
| N10 | engine | BLUNDER (768 → -776), PV Rxf1+ Kxf1 Ne3+ Ke2 Nxc2 Kd3 Ne1+ Kd2, the same as #26. Rule 2 fails: p1 takes a rook. `hanging-0.4`: both windows end on a forcing ply at the cap (Ne1+, Bc8), so there is no finding (known miss, #41). |

### Corrections to the #26 spec

| #26 says | Now | Resolved in this ADR |
|---|---|---|
| Window "plies 1 to max(4, capture ply), extended while the last ply was a capture, cap 8" | `hanging-0.4` counts window plies from M, extends on captures, checks and check replies of **either** line, and gives no finding when the window ends on a forcing ply | Rule 5 uses the `hanging-0.4` window with a floor at the capture's window ply. The floor is what keeps F1. |
| "Net loss of at least 2" (against the balance before M) | Loss against the engine's best line, plus the played-line guard (`hanging-0.3`, #31) | Rule 5. F2 and F4 measure 7, and N4's hanging piece measures 12. |
| "No forced mate … the same as rule 4 of ADR 0004" | It is rule 5 of ADR 0004; rule 4 is the played-line guard | Rule 6 points to rule 5. |
| Rule 4's "ply 3 or 5" and rule 5's "plies 1 to …" without saying which count | PV plies and window plies differ by one | [Plies](#plies) defines both. Rule 4 is in PV plies. |
| `consequenceOfPly` for a hanging piece "on the user's next move whose captured piece was a recorded fork target" | Nothing ties it to the fork actually being played | The opponent must have played p1, and the piece and square must match a target. |
| Duplicate forks "on consecutive user moves" | Pattern counts are per game, so the rule never changes them; rule 1 makes the case rare | **Dropped from `knight-fork-0.1`:** two identical forks on consecutive user moves are two findings. It can be added later if real data shows it matters. |
| `cause` values without an order | F7 meets two causes | One value; the order `WALKED_INTO`, `REMOVED_GUARD`, `IGNORED_THREAT`, `OTHER` decides (decision (a)). |
| "Engine-confirmed" losses | F2 and F4: 7. N4's hanging piece: 12 | The tables above. |

## Decisions on the open questions

The draft of this ADR left four questions open; Gergo decided them on 2026-12-05.

- **(a) `cause` is one value, with `WALKED_INTO` first** when several hold (the order in [Facts](#facts)). The moved piece being one of the targets is the most direct thing to show on the board, and a single value keeps explanation templates simple. The cause facts of [#34](https://github.com/Gergo019/blindspot-chess/issues/34) for the hanging piece should follow the same pattern.
- **(b) `consequenceOfPly` leaves a hanging-piece finding at `hanging-0.4`.** The fact is set by a game-level rule, not by the detector, whose output for the move is unchanged; a re-analysis recomputes it anyway.
- **(c) Consequence findings stay out of hanging-piece lessons.** Its cause is the fork the user allowed one move earlier, so the lesson about it is the knight-fork unit, the same reason it is left out of the pattern counts.
- **(d) Fork drills are prepared as findings arrive,** so no backfill is needed when the fork unit comes. Addition: a drill whose motif has no unit in the curriculum must never be offered anywhere, neither in a lesson nor in the future SM-2 review queue screen (see [Consequences](#consequences) and the [drills](#what-changes-where) requirement).

The draft's spec rule for repeated forks was dropped at the same time (see [Double counting](#double-counting)).

## Proposed changes to #26's acceptance criteria

Gergo updates the issue; proposed:

- name the corrected losses (F2 and F4: 7; N4: 12);
- state that the window always reaches the knight's capture (rule 5), with F1 as the reason;
- add F1 to the engine tests, because it is the only row that needs that window;
- replace "the double-counting rule is implemented and tested" by two criteria: the consequence fact in the analysis service, and its exclusion in the backend count and in hanging-piece lessons;
- the repeated-fork rule is not part of `knight-fork-0.1`.
