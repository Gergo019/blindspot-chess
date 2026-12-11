# Engineering log

A chronological record of what was done, why, and what to change if something breaks. Newest entry at the top. Every pull request adds or updates an entry (Dependabot PRs excepted, see CONTRIBUTING).

Entry format: Goal, Changes, Decisions (with the reason and the alternative rejected), Verification, Open points / risks, Links.

## 2026-12-11: CI resilience against Maven Central 429 and the frontend health race (#155, PR #156)

**Goal:** stop "Docker Compose stack" and "End-to-end (Playwright)" failing on two flakes that the change under test cannot cause. Production behaviour is unchanged.

**Changes:**
- **`backend/Dockerfile`, build stage:** `dependency:go-offline` is retried up to three times, after 60, 120 and 240 s, each with `-U`, instead of once after 30 s (#71). It fails with a clear message after the third retry.
- **`ci.yml`, compose job:** the frontend's single `healthy` assertion becomes a wait of up to 120 s that fails with the container's health log.

**Decisions:**
- **Evidence first:** all 263 CI runs since 2026-11-12, every attempt, read from the job logs. 14 failed jobs:
  - 8 Maven Central 429;
  - 2 Maven "not found";
  - 2 frontend not yet healthy;
  - 2 an e2e test (`findings.spec.ts:64`, 2026-11-28), which is not part of these flakes.

  Every Maven failure was on the Spring Boot parent POM in the Docker build, never in the backend job.
- **The task assumed the Docker build had no retry; it has had one since #71.** The logs show why it was not enough: in all 7 Maven failures since then (6 × 429, 1 × not found), the retry ran and failed again. A 429 lasted beyond about 90 s (Maven's own retries about 30 s, the pause 30 s, the `-U` retry about 30 s). So the pauses grow instead.
- **Docker only (Gergo's decision):** the backend job keeps its single retry; it never failed in the evidence.
- **Pauses 60, 120 and 240 s:** about 9 minutes in the worst case. The e2e job's median is 8.8 min (maximum 9.4 over the last 25 green runs), against a 30-minute limit, so it still fits. More retries, or a mirror, were not wanted.
- **No BuildKit cache mount:** on GitHub-hosted runners each job starts with an empty BuildKit cache, so a cache mount would not cut a single request. Keeping it between runs needs a `type=gha` export through a new action, which #25 measured at about 0.8 min saved per run and rejected.
- **Only the frontend assertion changes:**
  - the analysis-service assertion cannot hit this race: the backend depends on the analysis service being healthy, and the step polls the backend first;
  - the e2e job has no health assertion.
- **Job names unchanged,** so the required checks still match.

**Verification:**
- **The shell logic, extracted verbatim,** run in `debian:bookworm-slim` (pinned) with stub `mvn`, `docker` and `sleep`; the Dockerfile under dash, the CI step under `bash -e`. 7 of 7 cases pass:
  - Dockerfile: succeeds first time; fails once, then succeeds; fails three times, then succeeds; always fails (exit 1 with the message);
  - health wait: healthy at once; starting once, then healthy; never healthy (exit 1 with `::error::` and the health log).
- **The backend image** builds and runs as before (`/app/app.jar`, user 1001).
- **Not testable here:** a real Maven Central 429.

**Open points / risks:**
- **A 429 lasting longer than about 8 minutes would still fail.** A rerun later is then the answer, as before.
- **The e2e test failure at `findings.spec.ts:64`** (2 runs on 2026-11-28) is a different flake, not handled here.

**Links:** #155, #70, #71, #25, PR #156.

## 2026-12-11: THIRD_PARTY_NOTICES after the frontend dependency bump (#153, PR #154)

**Goal:** bring `THIRD_PARTY_NOTICES.md` back in line with the frontend after Dependabot PR #152, which bumped react-chessboard from 5.12.1 to 5.12.4. Documentation only.

**Changes:**
- **react-chessboard:** 5.12.1 → 5.12.4.
- **Cburnett pieces:** "as bundled in react-chessboard 5.12.1" → "5.12.4".
- **Unchanged:** every other listed version (chess.js 1.4.0, Inter 5.3.0, React and React DOM 19.3.1, scheduler 0.28.0, tslib 2.9.1), the rows, and the licence lines.

**Decisions:**
- **The pieces row names 5.12.4 only because the check found nothing changed.** The licence and the piece definitions are byte-identical, so the Commons match recorded in ADR 0007 still holds. The alternative was leaving the row at 5.12.1 until the pieces were matched against Commons again.
- **Historical mentions of 5.12.1 stay:** ADR 0007 ("when this was written") and the devlog entries of 2026-11-16.
- **No CHANGELOG entry:** documentation only.

**Verification:**
- **#152 in the lockfile:** react-chessboard is the only runtime package whose version changed. No runtime package was added or removed.
- **5.12.1 against 5.12.4:** both fetched with `npm pack --ignore-scripts` into an empty directory outside the repository, and compared as text by a script kept in another directory. Nothing from the packages was run. The 5.12.4 tarball matches the lockfile's integrity hash.
  - **LICENSE:** byte-identical (MIT, Ryan Gregory, 2022).
  - **`license` field:** `MIT` in both.
  - **Pieces:** the `defaultPieces` object (12 pieces) in `dist/index.esm.js` and `dist/index.js` is byte-identical. The package ships no separate SVG files.
- **What else changed in 5.12.4:** only the version and behaviour fixes in the builds.

**Open points / risks:**
- **Each react-chessboard bump needs the same check:** Dependabot will propose more. The pieces live in the build, not in separate files, so the check compares the `defaultPieces` object.

**Links:** #153, #152, ADR 0007, PR #154.

## 2026-12-07: Detector cards, puzzle test split, README results, phase 1 (#141, PR #150)

**Goal:** slice D of the detector evaluation (#124), phase 1. Publish the puzzle results with their limits: widen the knight-fork expected difference, run the puzzle test split once, and write the detector cards, the rerun procedure and a README results section. The hand-label precision and recall are phase 2, after #140 phase 2. The detectors and the production code are unchanged.

**Changes:**
- **ADR 0009, fourth amendment:** on a knight-fork puzzle, a `HANGING_PIECE` finding is the expected difference (rule 2) when the first solution move, or the forking move, captures a knight, bishop, rook or queen.
- **`tools/detector-eval`:**
  - `evallib.first_solution_move_captures`, and `report.py --sample` to read each puzzle's moves;
  - `run.py` reads the commit and the tree state once, before the test split's ledger entry is written;
  - 9 new tests.
- **Development report** regenerated from the saved run. Only the knight-fork rows change.
- **Test split:** `results/2026-12-07-test/` (report and run record), and the ledger entry `lichess-puzzles`, `hanging-0.4+knight-fork-0.1`.
- **`docs/detectors/`:** a card per detector version, and an index with the rerun checklist.
- **README:** "How well do the detectors work?".
- **CHANGELOG:** one line under Unreleased.

**Decisions:**
- **The expected difference also keeps the old case** (the forking move itself captures), so it is a widening. "First solution move or forking move", rather than the first solution move alone, which would have dropped a capturing fork made later in the line.
- **The development report was regenerated, not re-run:** the saved per-position results plus the sample's moves were enough.
- **Before and after, knight-fork rows (development, 403 puzzles):**
  - the expected-difference row went from 2 (0%, 95% CI 0–2%) to 26 (6%, 4–9%);
  - "`HANGING_PIECE`, other" went from 24 (6%, 4–9%) to 0 (0%, 0–1%);
  - agreement counting the expected difference went from 205 (51%, 46–56%) to 229 (57%, 52–62%);
  - nothing else changed.
- **The `run.py` fix:** it read git status again after writing the ledger, so a clean test run would have been recorded as having local changes. It was fixed before the test run.
- **Compose for the test run:** only the analysis service, with a port override file outside the repository (the compose file publishes no port). The image is the Dockerfile's last stage, the same runtime image the harness README builds. The backend was not started, so its background jobs did not compete for the CPU. The rerun checklist keeps the harness's `docker build`/`docker run` commands, which need no override file.
- **Cards in `docs/detectors/`, one file per detector version:** `docs/` holds the reader-facing documents beside the ADRs, while the `tools/` READMEs explain how to run the tools. A new version gets a new card, and the old card stays as its record.
- **Rerun procedure in the cards' index,** linking ADR 0009 for the method rather than repeating it.
- **A CHANGELOG line:** the results are user-visible documentation, and #141's acceptance criteria ask for one.

**Verification:**
- **Unit tests:** detector-eval 31 pass, hand-labels 26 pass. The handcrafted puzzles cover a capture by the forking move, a capture earlier in the solution, neither, and a pawn taken earlier (not counted).
- **Test run:** 4,789 puzzles in 2,050 s (0.43 s each), 0 failed. Commit `addab28`, clean tree; Stockfish 19, depth 16, 1 thread, 64 MB.
- **Test split, agreement with Lichess themes:**
  - `hangingPiece`: 771 of 1,443 (53%, 95% CI 51–56%);
  - knight fork: 786 of 1,585 (50%, 47–52%), or 878 (55%, 53–58%) counting the expected difference ("other": 0);
  - neither: 1,309 of 1,418 (92%, 91–94%).
- **Development and test** agree within their intervals on every row.

**Open points / risks:**
- **Phase 2 (after #140 phase 2):**
  - the hand-label precision and recall in both cards and in the README;
  - the hand-label commands in the rerun checklist;
  - a way to give the labelled positions a new detector version's verdicts without drawing a new sample (`draw_sample.py` draws from the firings, so a new version would change the sample).
- **The PR stays draft** until the hand-label sections are filled.

**Links:** #141, #124, ADR 0009, PR #144, PR #150.

## 2026-12-06: Hand labels: 50% development share, named seeds, unsure flag (#140, PR #149)

**Goal:** fix four points from the #147 report before any position is labelled. The detectors and the production code stay unchanged.

**Changes:**
- **ADR 0009, third amendment:** the hand-labelled real-game set's development share is 50% instead of 20%. `split_of` in `tools/detector-eval/evallib.py` takes the share as a per-set setting, with 20% as the puzzles' default.
- **The label file names three seeds:** `sampleSeed`, `splitKey` and `orderSeed` replace `seed`, in the export, the validation, the ADR's example and its format description.
- **`score.py`:** flags a cell with more than 10% "unsure", in the JSON and in the markdown report.
- **README:** exactly what the labelling page shows; no engine output.
- **Regenerated in the git-ignored cache:** the blind positions file and the verdicts file.
- **This log:** restores the #147 entry below. #147 was merged at its first commit, before its devlog commit (`cf15c6c`) was in the PR, so main had no entry for it. The entry is unchanged.

**Decisions:**
- **50%, decided by Gergo,** before any label existed and before any hand-label result was looked at; only the firing counts were known. The test ledger has no hand-label entry. The alternative, a larger sample at 20%, would have meant more labelling time for the same development counts.
- **Same split key, so the development sets nest:** the 24 positions that were development at 20% stay development.
- **The export takes the sample seed and the split key from the set's settings,** not from the blind file. The blind file cannot carry the sample seed: its name contains "sample", and the page must not see sample information. `draw_sample.py` lost its seed overrides, so the label file always names the seeds actually used.
- **"More than 10%" is strict:** exactly 10% is not flagged.

**Verification:**
- **Unit tests:** detector-eval 22 pass, hand-labels 26 pass (9 new).
- **Sample before and after:** the same 130 ids and the same blind file (ids, positions, moves, order). The strata and the population counts are unchanged.
- **New split:** hanging piece 18 development and 22 test, knight fork 17 and 13, recall 33 and 27.
- **Leak check** on the regenerated blind file: no forbidden field. `development` is now forbidden too.
- **Export smoke test** through `serve.py`: the three seeds are present.

**Open points / risks:**
- **Can the labeller consult an engine while labelling?** ADR 0009 does not say. The page shows no engine output, but the ADR does not cover outside tools. For Gergo to decide before labelling.
- **The move is marked, not drawn as an arrow:** the page outlines the move's two squares in orange, while the ADR's protocol says "M as an arrow". The README now says what the page does. Not changed here, since it was not one of the four points.

**Links:** #140, ADR 0009, PR #147, PR #149.

## 2026-12-06: The blind labelling tool for real-game hand labels, phase 1 (#140, PR #147)

**Goal:** slice C of the detector evaluation (#124), phase 1. Build ADR 0009's test set 2: a sample of real-game mistakes, a blind labelling page and a scoring script. The labelling itself (Gergo) and the committed labels are phase 2. The detectors and the production code stay unchanged.

**Changes:**
- **`tools/hand-labels/`:** `download_games.py`, `analyse_games.py`, `draw_sample.py`, `serve.py` with `page/`, `score.py`, `lablib.py`, unit tests and a README.
- **`.gitignore`:** ignores `tools/hand-labels/cache/`.
- **`tools/detector-eval/run.py`:** ledger entries carry a set name (`lichess-puzzles`), because the hand labels share the ledger.
- **ADR 0009:** second amendment of 2026-12-06. It covers the reason tags, no engine line on the page, the shared ledger, and which files are committed in which phase.

**Decisions:**
- **The page shows no engine line, not even the best move:** the ADR's labelling protocol forbids it, so I followed the ADR. The alternative, showing the engine's reply as the prompt suggested, would put the engine's judgement into the label.
- **A local helper rather than a chess library in the page:** `serve.py` (standard library plus python-chess, already pinned) plays try-out moves and saves every answer, so the page needs no npm dependency and runs offline.
- **Blind and verdicts files kept apart;** both stay in the git-ignored cache in phase 1. Phase 2 commits the label file and the verdicts file, so the scoring can be repeated.
- **2,000 games, not the prompt's ~1,500 limit:** the 200-game measurement gave 3 forks. Gergo chose to run to 2,000.
- **A sampling order separate from the split hash,** as for the puzzles, plus a third seed for the page order. The page order mixes the strata.

**Verification:**
- **Unit tests:** 39 pass (17 new: the sample's determinism, plan and split, the blind file's fields, the leak check on the blind file and the page, label validation, recall against a hand-computed example, and scoring that leaves out unsure, both-yes, other-split and LLM labels).
- **Measurement:** 200 games in 1,033 s with 4 workers. 3 knight-fork firings (1.5% of games), 69 hanging-piece firings, 804 mistakes.
- **Full run:** 2,000 games in 9,932 s more, 1 failed (a transient HTTP error), 8,025 mistakes: 703 hanging-piece firings, 61 knight-fork firings, 7,261 without a finding.
- **Sample:** 130 positions: 40 hanging piece (6 development, 34 test), 30 knight fork (4 and 26), 60 recall (14 and 46). No forbidden field in the blind file.
- **Dry run:** Playwright drove the real page against the first 200 games' sample. It checked the move marking, playing the move, key answers, reason tags, going back, a reload and the export. The page made no request outside the local helper. A synthetic label file was scored end to end.

**Open points / risks:**
- **Too few development labels:** with the ADR's 20% development split, 130 positions give only 6, 4 and 14 development positions. The development report will say "too few to estimate" for every precision. Gergo decides whether to draw more development positions or to treat this set as mostly a test set.
- **The analysis service was stopped** after the run. The cache holds the 2,000 analysed games, so phase 2 needs no engine time.

**Links:** #140, #124, ADR 0009, PR #147.

## 2026-12-06: The evaluation harness and the puzzle evaluation, development split (#139, PR #144)

**Goal:** slice B of the detector evaluation (#124). Build ADR 0009's harness for the Lichess puzzles, and run it on the development split. The detectors and the production code stay unchanged, and the test split is not run.

**Changes:**
- **`tools/detector-eval/`:** `download.py`, `sample.py`, `run.py`, `report.py`, `evallib.py`, unit tests, a README, and the test-split ledger `test-runs.json` (empty).
- **`.gitignore`:** ignores `tools/detector-eval/cache/`, which holds the puzzle database, the sample and the per-position results.
- **ADR 0009:** the amendment of 2026-12-06, and status accepted (#143).
- **Results:** `tools/detector-eval/results/2026-12-06-development/` holds the report, the run record and the error analysis.
- **#124:** the label `idea` is replaced by `enhancement`.

**Decisions:**
- **The ADR left three things open; Gergo decided them before the build:**
  - 2,000 puzzles per category, drawn before the split;
  - a committed ledger that allows the test split once per pair of detector versions, written before the run starts, with no override flag;
  - only the report and the run record are committed, not the per-position results.
- **The sample order has its own seed** (`blindspot-eval-sample-v1`). With the split key's hash, the smallest keys would all be in the development set.
- **Detector versions are read from the running service** by two probe positions (ADR 0006's F2, and 2. Qg4?? Bxg4), because `/health` does not report them.
- **No wrapper:** the one-move game through `POST /analyze` is the production path, as the pilot showed.
- **Not in CI,** like `tools/demo-data`: the unit tests run with the README's `uv` command.

**Verification:**
- **Unit tests:** 22 pass (Wilson against reference values, split stability and pinned ids, the sample order, the forking-piece rule, categories, the one-move game, the report's rows and wording).
- **Download:** verified 311,006,374 bytes and the pinned SHA-256; 6,217,718 puzzles.
- **Sample:** byte-identical when drawn twice. Development split: 382 `hangingPiece`, 405 knight fork and 424 neither; the test split has 1,618, 1,595 and 1,576.
- **The run:** 1,211 positions in 588 s (0.49 s each), 0 failed, on commit `1b2b76e` with a clean tree. The service is the runtime image of this branch, whose analysis service is identical to main's.
- **Agreement with Lichess themes,** of the puzzles where M is a mistake for our engine:
  - `HANGING_PIECE` on `hangingPiece`: 192 of 338 (57%, 51–62%);
  - `ALLOWED_KNIGHT_FORK` on knight forks: 203 of 403 (50%, 46–55%);
  - no finding on neither: 363 of 391 (93%, 90–95%).
- **Rule 1:** removes 44 of 382 `hangingPiece` puzzles.

**Open points / risks:**
- **An open definition for ADR 0009:** 24 knight-fork puzzles start with a capture that wins a piece before the fork, so `HANGING_PIECE` is our rules' intended verdict. Only a capture by the forking move itself counts as rule 2's expected difference today. Whether these count too is for the ADR to decide; they are reported as their own class.
- **Findings for separate issues:**
  - forks after a forcing first move (55);
  - the 8-ply cap (100 in all, #41);
  - a target taken first by another piece and only then by the knight (`6Bv8Z`).
- **For slice C:** 1 knight fork was found in 34 real games analysed for the demo (`016gelpz`). About 30 forks for the precision sample need on the order of 1,000 games, about 3 hours of analysis at about 10 s per game. That estimate rests on one fork, so it is rough.

**Links:** #124, #139, ADR 0009, PR #144.

## 2026-12-06: ADR 0009, the detector evaluation method (#138, PR #143)

**Goal:** slice A of the detector evaluation (#124). Fix how `hanging-0.4` and `knight-fork-0.1` are measured, before any harness or labels exist, and check with a pilot that the method works.

**Changes:**
- **`docs/decisions/0009-detector-evaluation.md`:** status proposed.
- **Issues:** #124 rewritten as the umbrella issue, with slices #138 (A, this PR), #139 (B, harness and puzzle evaluation), #140 (C, blind labelling tool and hand labels), #141 (D, detector cards and README table) and #142 (E, optional, an LLM as a second labeller).

**Decisions:**
- **Puzzles give "agreement with Lichess themes", not precision or recall.** The themes are rule-based tags, and they differ from our rules on purpose. The puzzles where they differ are reported as their own rows: rule 1, rule 2's capture exclusion, and gaps in the themes. Only hand labels of real-game mistakes give precision and recall.
- **Puzzles go through `POST /analyze` unchanged,** as one-move games from the puzzle's FEN with M = `Moves[0]` and the mover as the user. No wrapper and no production change are needed: the service classifies M and runs both detectors exactly as in a game.
- **Recall uses a sample of the mistakes where nothing fired,** combined with the population counts. Labelling every mistake would cost too much. The interval is conservative.
- **Split by a seeded hash:** 20% development, 80% test. Error analysis only on development; test looked at once per version.
- **LLM labels are typed in the label file and never mixed** into the human reference numbers.

**Verification (the pilot, outside the repository, nothing committed):**
- **The puzzle file:** 311,006,374 bytes. Its SHA-256 `5ca83388…ef12a` matches Lichess's published checksum. 6,217,718 puzzles.
- **Field meaning confirmed** on a fixed 1% sample (62,214 puzzles): `FEN` is before `Moves[0]`, the side to move plays it, and the URL anchor is its half-move number.
- **Theme counts:** `fork` 798,143 (knight forks 327,496 by the forking-piece rule), `hangingPiece` 226,454, both 10,999.
- **Throughput:** 0.38 s median per position through `/analyze` (Apple M4, depth 16, 1 thread).
- **Decisions on 50 per category:**
  - `hangingPiece`: 31 fired `HANGING_PIECE`, and M was a mistake for our engine in 46;
  - knight fork: 27 fired `ALLOWED_KNIGHT_FORK`, and 4 fired `HANGING_PIECE` by rule 2;
  - neither: 48 had no finding.

**Open points / risks:**
- **Knight forks are rare in real games:** slice C may need about a thousand analysed games to find 30, a few hours of engine time in the background.
- **The pilot's numbers are not results,** and nothing was tuned on them.

**Links:** #124, #138 to #142, ADR 0004, ADR 0006, PR #143.

## 2026-12-06: Release v0.3.0 prepared (PR #137)

**Goal:** prepare v0.3.0, the learning journey (slice 1, Hanging Pieces) and the knight fork, the same way as v0.2.0 (#69). Gergo tags and publishes after the merge.

**Changes:**
- **CHANGELOG:** `Unreleased` moved to `[0.3.0] - 2026-12-06`, with a summary line, an empty `Unreleased` on top, and the compare links.
- **README:**
  - v0.3.0 is the latest release, and every "on `main`, not yet released" line names v0.3.0;
  - the puzzle-preparation time is corrected after the fresh-clone check.
- **No version bumps:** v0.2.0 bumped none.
- **THIRD_PARTY_NOTICES.md:** checked, unchanged.

**Decisions:**
- **CHANGELOG lines fixed against `main`:**
  - the lesson route no longer shows a placeholder (#96 replaced it);
  - `PuzzleBoard` has a screen now;
  - a failed check is retried only on 2 unused positions (ADR 0008, amendment of 2026-11-27), not simply "right away".
- **Missing CHANGELOG lines added:**
  - ADR 0006 (#120);
  - the Dependabot cooldown (#110), as v0.2.0 listed Dependabot changes;
  - `SECURITY.md` naming the write endpoints (#115);
  - the flaky focus test (#116).
- **Release date:** 2026-12-06, the day of preparation. If the PR merges later, the date in the CHANGELOG heading moves with it.
- **The README screenshot is kept.** It is accurate for the hanging-piece row but older than the knight fork, whose row it does not show. There is still no repeatable way to make screenshots (#106), so a new one waits for that.

**Verification:** a fresh clone of the release branch in an empty directory, following only the README (`cp .env.example .env`, `docker compose up --build`), with its own Compose project (`-p blindspot-fresh`) and volumes, because the Compose file names the project `blindspot`.
- **Build:** 15 s. Docker reused cached layers from earlier builds on this machine, so this is not a cold build.
- **Analysis:** all 20 demo games after 242 s. The README says 4 to 8 minutes.
- **Drills:** lesson 1's drills after 262 s, 20 s later. The README said "a few more minutes", now "usually within a minute".
- **Checked with a Playwright script (not committed):**
  - the blind-spot card shows the hanging piece in 5 of 20 (a pattern) and the knight fork in 1 of 20 (below the threshold);
  - the list has 6 findings;
  - the fork of `016gelpz` shows its facts in words;
  - the map recommends lesson 1, and lessons 2 to 5 say how many positions they need;
  - lesson 1 started, and one practice answer (the engine's move) was "Correct";
  - no console errors.

  Two of the script's own text checks failed: the verdict heading carries a ✓ icon, and the count sits in its own element. The app showed both correctly, and the API confirmed 6 findings.
- **Cleanup:** the stack was taken down with its volume, and the clone deleted. The local `blindspot` project was not touched.
- **CI:** passes on the PR; see the PR.

**Open points / risks:** after the merge, Gergo creates the annotated tag `v0.3.0` on the merge commit and the GitHub Release, as for v0.2.0.

**Links:** PR #137, #69 (v0.2.0).

## 2026-12-05: The knight-fork motif is enabled, with a real fork in the demo (#132, PR #136)

**Goal:** slice D, the last of the knight fork (#26). The blind-spot report counts knight forks, and the demo shows one. Before this, new games already got fork findings (#131) and the screen showed them (#130), but the report left the motif out (`hasDetector = false`), and none of the 20 demo games had a fork.

**Changes:**
- **Backend:** `Motif.ALLOWED_KNIGHT_FORK` has `hasDetector = true`. `undetected_motifs.feature`, `ReadApiIT` and `JourneyApiIT` expect both motifs.
- **Demo data:**
  - `016gelpz` replaces `00hueiqw`, still 20 games;
  - the selection tool has an extend mode, with its own report;
  - `tools/demo-data/README.md` explains the rule.
- **e2e:**
  - the card lists both motifs;
  - 6 findings in a known order;
  - a fork scenario with axe;
  - `wait-for-demo.sh` waits for 6 findings.
- **Docs:** the README and the CHANGELOG (Unreleased).

**Decisions:**
- **Keep the committed demo selection and swap one game.** The selection was made with `hanging-0.2`. Re-running it with today's detectors would change the hanging-piece games, and with them the journey and the e2e journey. So one game leaves and one comes in, by a rule in the same tool:
  - **Added:** the scan continues after the committed run's last game (`00mq9lvs`) in the same order and with the same colour rule. It takes the first game whose only finding is a knight fork involving the king (`ROYAL` or `KING_AND_PIECE`).
  - **Dropped:** the committed run's last game without a finding (`00hueiqw`), what a quota of 12 would have left out. Nothing names it, and it has no finding today.
  - **Rejected:** hand-picking a game, which is not reproducible.
- **The fork game:** `016gelpz`, `demo` as White, 23 January 2013.
  - 12. Be2?? Nxc2+ takes a pawn and forks the king on e1 and the rook on a1; after 13. Kd2 Nxa1 14. Bd3 it is 5 points behind the best line.
  - `KING_AND_PIECE`, cause `IGNORED_THREAT`: Nxc2+ was already possible before Be2.
  - It was the 13th game after the committed run. Two of the 12 before it had a hanging piece only, and the rest no finding.
  - In the real game Black played the fork and took the rook (after 13. Kd1), so the finding matches what happened on the board.
- **Opponent names:** renumbered in game-id order, as the tool's rule 5 says. Three games shift by one (`opponent_17` to `opponent_19`); their records are otherwise byte-identical. Nothing in the tests uses the names; the analysis service's golden files keep their own copies.
- **No UI change for the report.** The card already sorts motifs by games, so the hanging piece (5) stays first and the knight fork (1) shows the existing below-threshold text. The API lists motifs in enum order (`ALLOWED_KNIGHT_FORK` first), which is why `JourneyApiIT` now picks its line by motif.

**Verification:**
- **The demo, analysed before and after with the analysis service of `main`:** the same 5 hanging pieces (same plies, lines and facts), plus the fork at ply 23 of `016gelpz`. Nothing else changes; the table is in PR #136.
- **Local test runs:**
  - backend: `mvn verify`, 154 unit and 193 integration tests;
  - frontend: lint, Prettier, typecheck, tests and build;
  - analysis service: 234 tests;
  - e2e: 20 of 20 on a fresh demo stack, in a separate Compose project so the local database was not touched.
- **Demo time:**
  - Analysing all 20 games directly took 260 s before and 211 s after, run-to-run noise.
  - The e2e wait locally: 253 s to analysed, 263 s to lesson 1's drills. The fork's drill is prepared in the same queue and added no visible delay here.
  - CI's wait step had a median of 5.4 min before (#25); this PR's CI run gives the after value.

**Open points / risks:**
- **Existing databases** keep their old analysis: the README says to start over with `docker compose down -v` to see the fork.
- **No knight-fork journey unit yet** (an amendment of ADR 0008). The fork's drill is prepared but never offered (ADR 0006, decision (d)).
- **Known misses** stay with #41 and #35.

**Links:** #26, #129 to #132, ADR 0006, PR #136.

## 2026-12-05: The knight-fork detector, knight-fork-0.1 (#131, PR #135)

**Goal:** slice C of the knight fork (#26). The analysis service produces `ALLOWED_KNIGHT_FORK` findings as ADR 0006 specifies. The backend and the findings screen already handle them (#133, #134).

**Changes:**
- **`app/detectors/window.py`:** the window code moved out of `hanging_piece.py` unchanged, plus a `floor` parameter and the shared first-reply predicate `captures_a_piece`.
- **`app/detectors/knight_fork.py`:** the detector, pure, with the same inputs as `hanging_piece.detect`.
- **`app/detectors/consequences.py`:** the game-level `consequenceOfPly` rule.
- **`app/models.py`:** `Finding` is a union on `motif`.
- **`app/engine.py`:** runs both detectors.
- **Docs:** the analysis-service README; one sentence in ADR 0006 on how slice A typed the facts.

**Decisions:**
- **Precise rules where the ADR leaves room:**
  - **The king is a target** only if the knight attacks its square: the knight itself checks.
  - **`defended` means a legal recapture,** not "a user piece attacks the square": the user could take back on the square if the knight took there. The two differ only for a pinned defender, or one that cannot leave a check. Rule 3 already uses the legal recapture for bishops and knights, so `defended` is always false for them, as the ADR says.
  - **Targets are listed in square order,** a1 first.
  - **REMOVED_GUARD** is attack-based (pins ignored).
  - **IGNORED_THREAT** replays p1 in the position before M with the opponent to move.
  - **Rule 4** also checks that the piece the knight takes is the target recorded after p1.
- **One predicate for both rule 2s.** Both detectors call `captures_a_piece`, so the two motifs exclude each other by construction. If both ever fire, `analyze_game` raises instead of dropping a finding.
- **The consequence rule runs on the game's findings,** not in a detector, so a hanging finding keeps `hanging-0.4` (decision (b)).

**Verification:**
- **Tests:** 234 tests pass on arm64. The amd64 run (emulated) failed one `/judge` golden on its 60 s budget under load; it passed on an idle rerun.
- **Golden files:** unchanged. Neither golden game has a fork.
- **Demo:** none of the 20 demo games has a fork either; the same 5 hanging pieces are found. Slice D needs a game with a fork for the demo and e2e.
- **Timing:** the fork detector takes 0.1 to 0.5 ms per golden game.

**Open points / risks:**
- **No re-analysis:** existing games are not re-analysed when a detector version changes; only new games get fork findings.
- **Report and lessons:** fork findings of new games appear in the findings list at once. The pattern report lists the motif only from #132 (`hasDetector`). Lessons never use them (ADR 0006, decision (d)).
- **Drill preparation** calls `POST /judge` for each fork finding, about 5 s each (the devlog of #36 measured about 25 s for the 5 demo findings). It adds nothing for the demo games, which have no fork.

**Links:** #26, #131, #133, #134, ADR 0006, PR #135.

## 2026-12-05: The findings screen shows knight-fork findings (#130, PR #134)

**Goal:** slice B of the knight fork (#26). The findings screen shows `ALLOWED_KNIGHT_FORK` findings as the backend returns them since #133. Nothing changes for users until the detector ships (#131).

**Changes:**
- **`api/types.ts`:**
  - the finding types are unions on `motif`;
  - `HangingPieceFacts` gains the optional `consequenceOfPly`;
  - `KnightForkFacts` has the backend's keys and types.
- **`findings/factRenderers.ts`:** one renderer map per motif, and `renderFacts` reads the facts by motif.
- **`findings/boardView.ts`:** rings the targets at the forking move, and says them in the caption.
- **`FindingList`:** a row text for forks.
- **Fixtures:** F2 of ADR 0006 as the mock fork finding.

**Decisions:**
- **No new mark kind.** The fork's squares are evidence rings, and your move stays orange. ADR 0007 is unchanged.
- **Targets ringed at the forking move too, not only before the move.** Without it, stepping to Ne2+ would show only the knight's square. The caption names the targets, so the rings never rely on colour alone. The extra marks live in `buildView`, for fork findings only; `lineView` (shared with the lesson review) is unchanged.
- **Plain texts that say only what the facts say (ADR 0003).**
  - `cause` is worded from its definition in ADR 0006, and `OTHER` shows nothing.
  - "(defended)" and "(undefended)" are never said of the king.
- **Types checked against the backend's OpenAPI output,** read from a running backend: `Facts` is a `oneOf` of the two records, with the keys of ADR 0006's table. The OpenAPI types `forkType` and `cause` as plain strings; the frontend types them as the ADR's values.

**Verification:**
- **Pinned Node image:** lint, Prettier, typecheck, 212 tests and the build pass.
- **Hanging-piece tests:** they pass with their assertions unchanged. Only the renderer test's calls follow the new per-motif API.
- **Visual check:** a fork finding on the dev server with mocked routes, in both themes, at three steps.
- **Merge order (#121):** main gained two frontend dependency updates (#118, #119) while this was open. Main was merged into the branch, and the checks ran again on the result, locally and in CI.

**Open points / risks:**
- The OpenAPI enums for `forkType` and `cause` could be added to the backend's read records later, if a client generator ever needs them.
- Fork findings reach users with #131 and #132.

**Links:** #26, #130, #133, ADR 0006, ADR 0007, PR #134.

## 2026-12-05: The backend accepts, stores and reads knight-fork findings (#129, PR #133)

**Goal:** slice A of the knight fork (#26). The backend handles `ALLOWED_KNIGHT_FORK` findings with their own typed facts (ADR 0006, "What changes where") before the analysis service produces any. Nothing changes for users.

**Changes:**
- **`AnalyzeApi`:**
  - `FindingDto.facts` stays raw JSON;
  - `FindingFacts` is a sealed interface, `HangingPieceFacts | KnightForkFacts`, read by the finding's motif in `AnalysisService.store`;
  - required facts are checked;
  - `consequenceOfPly` is optional and left out of the JSON when it is not set.
- **`FindingResponses.Facts`:** the same union, read by motif in `FindingReadService`, still lenient for older rows.
- **`countGamesByMotif`:** a native query that ignores findings with `consequenceOfPly`.
- **Lessons:** `LessonFilling` and `LessonService` take `HangingPieceFacts` and leave consequence findings out.
- **`Motif.ALLOWED_KNIGHT_FORK`:** keeps `hasDetector = false`.

**Decisions:**
- **Slice order: consumers first, the producer last.** The backend reads the analysis service's output, so it must accept the new shape before the service sends it. Until #131, no response contains a fork finding, and `main` works after every merge. Rejected: one PR across three modules, which is harder to review and to revert.
- **The facts are typed in `store`, not by Jackson in the HTTP client.**
  - The DTO keeps the facts as raw JSON.
  - `FindingFacts.read(motif, …)` picks the record: an unknown motif, the facts of another motif, and a missing or mistyped fact all fail in one place, as an `INVALID_RESPONSE` (ADR 0005), like an unknown motif today.
  - ADR 0006 had suggested Jackson's external type id. That would have moved these failures into the client's parsing, with the same outcome but a different path.
- **Strict on write, lenient on read.** The analysis service must send every fact of its motif, but stored rows are read as before. Missing facts read as null, because older rows hold `{}` or partial facts.
- **No migration.** `facts` is JSONB (V2), and the motif check constraint has allowed `ALLOWED_KNIGHT_FORK` since V1.
- **The JSON of a hanging-piece finding is unchanged:** the same seven keys, and no `consequenceOfPly` key unless it is set. A test reads every finding of the analysis service's golden files and writes back the same JSON tree.

**Verification:** `mvn verify` in the pinned Maven image passes: 154 unit tests and 193 integration tests (135 and 187 before). That includes:
- `AnalysisEndToEndIT` against the real analysis service;
- `ReadApiIT` and the OpenAPI path test, without loosening any assertion.

**Open points / risks:**
- **Next slices:** the frontend shows fork findings (#130), then the detector (#131), then the motif is enabled (#132).
- **`findGameIdsWithMotif`** does not exclude consequences. Only `SchemaIT` uses it; the report uses `countGamesByMotif`.

**Links:** #26, #129, ADR 0006, PR #133.

## 2026-12-05: ADR 0006, the knight-fork detector (#26, PR #120)

**Goal:** record the `knight-fork-0.1` spec of #26 as ADR 0006, checked against the code and ADR 0004 as they are now. The spec comes from the 2026-11-14 review, before `hanging-0.3` and `hanging-0.4` (#31). Docs only; #26 stays open for the implementation.

**Changes:**
- **`docs/decisions/0006-knight-fork-detector.md`:** contains
  - the scope decisions: its own motif, known misses stay misses, unit later;
  - rules 1 to 6, the typed facts and the evidence line;
  - where each double-counting rule lives;
  - "What changes where" (design only);
  - a "Verification" section;
  - Gergo's decisions on the draft's open questions;
  - proposed changes to #26's acceptance criteria.

**Decisions:**
- **Rule 5 uses the `hanging-0.4` window,** with one deliberate deviation: the window always reaches the knight's capture. Without that, F1's window stops at Rac8 and measures 0. Rejected: the spec's capture-only extension, which `hanging-0.3` replaced.
- **`consequenceOfPly` goes in `analyze_game`,** the only place that sees a game's findings in order. It applies only if the fork was played in the game and the hanging piece is one of its targets.
- **Consequences stay out of the counts:** the exclusion from pattern counts goes in the backend's count query.
- **The repeated-fork rule is dropped from `knight-fork-0.1`** (Gergo). Two identical forks on consecutive user moves are two findings. The rule never changes the per-game pattern counts, and rule 1 makes the case rare; it can come back if real data shows it matters.
- **The open questions, decided by Gergo:**
  - `cause` is one value, `WALKED_INTO` first;
  - `consequenceOfPly` keeps a hanging finding at `hanging-0.4`;
  - consequence findings stay out of hanging-piece lessons;
  - fork drills are prepared as findings arrive (no backfill later). A drill whose motif has no unit is never offered, in a lesson or in the future SM-2 review queue screen, which is now a requirement for that screen.
- **Status accepted,** since no question is left open.

**Verification:**
- **Legality:** every FEN is legal and every line legal (python-chess).
- **Engine:** F1 to F7, N4, N8 and N10 run through the service's own `Engine` and `classify` (Stockfish 19, depth 16, 1 thread, 64 MB). Results are identical on amd64 and arm64.
- **Agreement:** all engine rows are BLUNDERs with the issue's PVs.
- **Losses that disagree with the issue:** F2 and F4 measure 7 (the issue says 6), and N4's hanging piece measures 12 (the issue says 11). Both are because of the best-line baseline.
- **Hand-set rows:** legal, and their stated reasons hold.

**Open points / risks:**
- **Gergo updates #26** with the corrections:
  - the window, the loss measure and the mate rule number;
  - the losses;
  - the repeated-fork rule, now dropped;
  - the acceptance criteria (proposal at the end of the ADR).
- **The future SM-2 review queue screen** must filter drills by motifs that have a unit.
- **The scratch verification script was not committed.**
- **CI:** this PR's Frontend job failed at first because main was red after #112 and #117. PR #121 fixed main; this branch was then updated against main.

**Links:** #26, #31, #35, #41, ADR 0004, PR #120.

## 2026-12-05: Main's lint fixed after the merge order of #112 and #117 (PR #121)

**Goal:** make main's CI green again. It failed on lint from #112 on, so every PR's Frontend job failed and the Compose and e2e jobs were skipped.

**Changes:** in `frontend/src/lesson/LessonScreen.test.tsx`, the `waitFor` in `expectFocusMovesTo` takes a block body instead of an arrow shorthand. The assertion is unchanged.

**Decisions:**
- **Cause: the merge order, not either PR alone.**
  - #117 added `waitFor(() => expect(element).toHaveFocus())` and passed with `@testing-library/jest-dom` 7.0.1.
  - #112 bumped `@testing-library/jest-dom` to 8.0.0, where `toHaveFocus()` returns `void`, and passed on a base without #117.
  - With both on main, `@typescript-eslint/no-confusing-void-expression` reports the shorthand.
- **Fix the code, not the rule:** the rule is part of the strict type-checked set and catches real mistakes elsewhere.

**Verification:**
- In the pinned Node image with main's dependencies, main's file reproduces the error.
- The fix passes lint, Prettier, typecheck and all 16 test files.
- CI passes on the PR.

**Open points / risks:** a Dependabot PR is tested against the base it was opened on. Two PRs that each pass can still fail together on main. The required checks don't demand an up-to-date branch, so this can happen again. If it does more often, the fix would be to require PRs to be up to date before merging (a branch protection setting), at the cost of more CI runs.

**Links:** #112, #117, PR #121.

## 2026-12-05: The lesson screen's focus tests wait for the focus (#116, PR #117)

**Goal:** find and fix why the main run for #111 failed in `LessonScreen.test.tsx` ("shows a mastered lesson per position…") on `toHaveFocus()`. The focus was on `<body>`; a rerun passed.

**Changes:**
- **`frontend/src/lesson/LessonScreen.test.tsx`:** three tests now wait for the focus with `waitFor`, through a helper, `expectFocusMovesTo`: the "Correct" heading, the 409 notice and the result heading.
- **The result test also checks** that the heading keeps the focus after the journey has loaded.
- **No change to the screen.**

**Decisions:**
- **Cause (a): the test asserted too early.**
  - The focus moves in a `useEffect`, which React 19 runs in its own scheduler task after the commit (`setImmediate` in Node).
  - `findBy*` resolves when the element is in the DOM, then Testing Library waits one `setTimeout(0)`. On a busy runner that timer comes first.
  - The screen itself is right: the focus lands in the next task and stays.
- **Rejected: moving the focus in `useLayoutEffect` or a ref callback** to make the one-shot assertion pass. That would change the product to suit the test, and nothing is wrong for users.
- **Rejected: retries or a longer timeout.** `waitFor` keeps the assertion: it still fails if the focus never lands.
- **"Submit move" and the first promotion button keep their one-shot check.** They appear inside a user-event action, whose `act()` flushes the effect before it returns.

**Verification:** the same commands were run before and after, in the pinned Node 26 image.
- **Load** (4 containers at 2 CPUs; lesson, journey and PuzzleBoard tests; `--repeats 19`): 1 focus failure before (409 notice), 0 after.
- **React's scheduler slowed** (a scratch setup file routes `setImmediate` through a 2 ms timer): 2 of 52 tests failed in 7 of 20 repetitions before, 0 after.
- **Mutation check** (`focus()` a no-op): the three rewritten tests fail.
- **Full checks:** lint, Prettier, typecheck and 204 tests pass.

**Open points / risks:** a new focus test after an asynchronous answer or load needs the same helper. A one-shot check is only safe inside a user-event action.

**Links:** #116, PR #117, failed run 47310936114.

## 2026-12-04: SECURITY.md and frontend/README.md describe the learning journey (PR #115)

**Goal:** close the two stale texts the #111 entry below lists as open points. Docs only.

**Changes:**
- **`SECURITY.md`:** said anyone who can reach the backend "can read all imported games and findings". It now names the two write endpoints since #90:
  - `POST /api/lessons/{unit}/{number}` starts a lesson or a retry;
  - `.../items/{position}/answer` records an answer, and a check answer is final.

  They take only `application/json`, and every other endpoint only reads.
- **`frontend/README.md`:**
  - **intro:** Findings (unchanged), Games (a placeholder) and Journey (map, lesson, result with finding links);
  - **keyboard:** one sentence for lessons;
  - **structure:** `PuzzleBoard`, `moveInput.ts`, `boardLook.ts`, `BoardArrows.tsx`, `src/journey/` and `src/lesson/`.

**Decisions:**
- **Only what the code shows.** The two `@PostMapping`s in `JourneyController` are the only writes. Every other mapping is a GET, there is no actuator, and imports and analysis are scheduled jobs.
- **No new promise about authentication:** the #60 pointer stays as it was.
- **The #111 entry is left as it is:** its open points are history.

**Verification:**
- `prettier --check` on `frontend/README.md` in the pinned Node image passes. `SECURITY.md` is outside Prettier's scope.
- CI passes on the last commit.

**Links:** PR #115, PR #111, #90.

## 2026-12-03: Stale "no API yet" text in the Cucumber steps (PR #111)

**Goal:** the drill and lesson steps and their features still said there was no drill or lesson API yet. The lesson endpoints exist since #90. Listed as left over in the README entry below (PR #106). Text only.

**Changes:**
- **Javadoc:** `LessonSteps` and `DrillAnswerSteps`.
- **Feature descriptions:** `lesson_mastery.feature` and `drill_answers.feature`.

No step logic, scenario, import or test data changed.

**Decisions:**
- **The steps keep going through `LessonService` and `DrillService` on purpose:** they test the rules directly. The HTTP surface is covered by `JourneyApiIT` and the end-to-end journey spec.
- **How a drill is answered, checked in the code:** over HTTP only inside a lesson (`JourneyController` → `LessonService` → `LessonAssignment` → `LessonItem` → `Drill.answer`). `DrillService.answer`, an answer outside a lesson, has no endpoint and no caller outside the steps. The new text says exactly that, rather than "answered through the lesson endpoint via DrillService".

**Verification:** `mvn verify` in the pinned Maven image passes:
- 135 unit tests and 187 integration tests, none failing or skipped;
- the 33 Cucumber scenarios of `BusinessRulesIT`.

**Open points:** two more texts are stale and were left out of this PR:
- **`frontend/README.md`** still describes only the findings screen on "the read-only API".
- **`SECURITY.md`** says anyone who can reach the backend "can read all imported games and findings". Since #90 they can also start lessons and answer puzzles.

**Links:** PR #111, #90, PR #106.

## 2026-12-03: The two-week rule enforced by a Dependabot cooldown (PR #110)

**Goal:** "new releases wait at least two weeks unless they are security releases" was checked by hand. Without a cooldown, Dependabot replaces the weekly grouped PRs each week with the newest versions, so a PR was almost never two weeks old: #83 and #84 were closed unmerged. Config and docs only, no issue.

**Changes:**
- **`.github/dependabot.yml`:**
  - `cooldown: default-days: 14` on maven, pip, npm and github-actions;
  - `cooldown: default-days: 7` on docker and docker-compose;
  - groups, schedules and ignore rules unchanged.
- **`CONTRIBUTING.md`:** a new "Dependencies" part.

**What the cooldown does** (GitHub's options reference, read on 2026-12-03):
- A version is proposed only N days after its release.
- **Security updates are not delayed:** the cooldown is for version updates only.
- **`default-days` covers all six ecosystems here.** The `semver-*-days` options exist only for maven, pip and npm, and one number is enough.

**Decisions:**
- **The cooldown also delays Docker digests.** The docs are silent on this, but dependabot-core's Docker update checker holds back a new digest of the same tag. It was added in dependabot-core #15354 (June 2026) and uses Docker Hub's verified push date (#16143). Our images are all on Docker Hub. With 14 days and the monthly schedule, a patched base image could arrive about 45 days after its push.
  - **Decided by Gergo:** docker and docker-compose wait 7 days.
  - **Rejected:**
    - 14 days, because patched images would arrive too late;
    - no cooldown, which means GitHub's built-in 3 days.
  - **Side effect:** the cooldown cannot tell tags from digests for Docker, so a new image tag also waits 7 days, not 14.
- **Merge a green Dependabot PR without counting dates:** the cooldown already did that.

**Verification:**
- The YAML parses.
- It validates against the SchemaStore `dependabot-2.0` schema with 0 errors.
- GitHub's own Dependabot config check, in the repository's Security settings, could not be run from here.

**After merging:**
- Comment `@dependabot recreate` on #108 (npm) and #109 (pip), so that they are rebuilt with the cooldown.
- **Not documented:** whether recreate re-reads the new config. GitHub's comment-command reference only says it "Recreates the pull request". If they come back unchanged, close them and let the next weekly run open new ones.
- **#107** (Docker, opened 2026-12-01 under the old config) is not part of this plan. Its digests were not checked against any cooldown. Whether to recreate it as well is left open.

**Links:** PR #110, #83, #84, the [Dependabot options reference](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference#cooldown-).

## 2026-11-29: The README describes the learning journey (PR #106)

**Goal:** the README still described v0.2.0 ("No drills yet"), although the journey's first slice (#74, ADR 0008) is merged on `main`. CONTRIBUTING asks the README to describe the project today. Docs only, no issue.

**Changes (README only):**
- **Status line:** v0.2.0 stays the latest release; the journey is "on `main`, not yet released".
- **Coaching loop:** step 5 is "Find a safe move".
- **Getting started and web app:** the demo's drill preparation; the Journey screens; a new "Try the learning journey" with the demo limits (only lesson 1 fills; a failed check cannot be retried).
- **Product rules as features:** the lesson rules added. The drill and lesson features run through the training services, not the HTTP API.
- **New "Journey API" section.**
- **Data model:** the lesson tables; what is not built yet.
- **Roadmap:** Phase 3 and "Next" (#60 added).
- **Small facts:** Spring Boot 4.2 in the diagram; Cucumber no longer "planned".

**Decisions:**
- **"On `main`, not yet released" everywhere the journey is named.** There is no tag after v0.2.0, so the README must not suggest a release. Rejected: naming a v0.3.0 in advance.
- **No screenshots of the map or a lesson.** The findings screenshots were taken by hand with headless Chrome (the #24 and #50 entries), and there is no script to repeat that in the same way. Rejected: taking new ones by a one-off method no one could repeat.
- **No CHANGELOG line:** CONTRIBUTING asks for one only for notable changes, and this one adds no feature.
- **Left out because not true yet:**
  - "See the capture" drills;
  - the transfer test on unseen puzzles;
  - the SM-2 review queue screen;
  - sign-in and Spring Security (#60);
  - the knight-fork detector (#26);
  - the cause and defence facts (#34).

  They are named only as still open.

**Verification:**
- Every claim was checked against ADR 0008 with its three amendments, the ADR 0007 amendment, and the code. That covers the map and result texts in `LessonPath.tsx` and `LessonResult.tsx`, "Your move" in `PuzzleBoard`, the endpoints in `JourneyController`, migrations V6 and V7, and the demo wait in `wait-for-demo.sh`.
- A script checked every relative link and anchor in the README: all resolve. The issue numbers were checked with `gh issue view`.

**Open points / risks:**
- **Stale comments in the Cucumber steps:** `DrillAnswerSteps`, `LessonSteps` and the text of `lesson_mastery.feature` still say there is no lesson API yet (#90). The steps do go through the services, which the README now says. Updating that text is a test change, left out of this docs PR.
- **Retag:** once the journey is tagged, its "on `main`, not yet released" lines change to the version.

**Links:** #74, ADR 0008, ADR 0007 (amendment of 2026-11-21), PR #106.

## 2026-11-28: The flaky findings test was its helper, not the board (#104 / PR #105)

**Goal:** Fix #104: CI's findings test "4. chips and the arrow keys" now and then saw the black queen left on f6 after End and ArrowLeft. #104 (from my #97 diagnosis) blamed react-chessboard's animation.

**Changes:**
- **`frontend/e2e/fixtures.ts`:** `pieceOn` reads a square in one call that does not wait (`evaluateAll`).
- **`frontend/src/components/EvidenceBoard.test.tsx`** (new, 7 tests): the real react-chessboard with animations on. It changes the position again 0, 1, 20, 75 and 140 ms into an animation, and makes many fast steps; every square ends on the given position. Two details:
  - jsdom has no `matchMedia` and no layout, so the test stubs "no reduced motion" and a 50 px box for each square (an animating piece measures its square);
  - fake timers drive the 150 ms animation.
- **The #97 entry** gets a one-line correction.
- **`CHANGELOG.md`:** a "Fixed" line under Unreleased.

**Cause:**
- **The race:** `pieceOn` read a square in two calls, `count()` and then `first().getAttribute("data-piece")`. After ArrowLeft, the queen's node on f6 is removed at the end of its 150 ms animation. When that happened between the two calls, Playwright's `getAttribute`, which waits for a matching element, waited for one that never came back. The `expect.poll` around it ran out of time and reported its previous result, `"bQ"`.
- **Reduced motion:** it passed 40/40 in #97 because nothing is removed while the poll runs; that made the animation look guilty.

**How it was found (no guessing):**
1. **The component test** above passed on the unchanged code, so the board's state logic did not lose a position, even mid-animation.
2. **A probe on a throwaway stack** (`bs104`, its own ports, `down -v` afterwards; `blindspot_db-data` untouched):
   - it ran test 4's steps and logged every piece node added to or removed from a square, with timestamps;
   - in a failing run, the queen's node left f6 189 ms after ArrowLeft and nothing changed afterwards. The poll still had "bQ" for 2 s, and a dump at the failure showed f6 empty and the whole board correct.
3. **The same probe with a one-call helper** passed 3 × 40 of 40.

**Decisions:**
- **Decided by Gergo:** fix the helper; no board change and no upstream report, since react-chessboard is not at fault.
  - Rejected: an extra board guard (skipping a running animation) as defence in depth, because no board failure was found.
- **The board was not changed:** animations and reduced motion work as before.
- **The component test stays.** It passed before the fix too, so it is not a failing-before test. It is the guard that the board itself ends on the given position with animations on. The failing-before evidence is the e2e repeat run below.
- **No other helper reads in two calls** (checked in `frontend/e2e/`).

**Verification:**
- **The findings test**, pinned Playwright image, `CI=true`, `--repeat-each=40 --workers=4`, animations on:
  - before, with `main`'s helper: **2 failed of 40** (4 of 40 in #97);
  - after: **40, 40 and 40 passed** in three runs.
- **The full e2e suite** once on the throwaway stack: 19 of 19.
- **Frontend, in the pinned Node 26.13.1 image:**
  - `npm test`: 204 tests, 7 new;
  - `npm run lint`: clean;
  - `prettier --check`: clean;
  - `npm run build`: passes.
  - The CSP guard passes unchanged.
- CI on this PR.

**Open points / risks:**
- **No upstream report:** the board behaves correctly.
- **Lesson learnt for e2e helpers:** read a value in one call that does not wait, and poll it. A count-then-read pair can hang on an element that disappears in between.

**Links:** [#104](https://github.com/Gergo019/blindspot-chess/issues/104), [PR #105](https://github.com/Gergo019/blindspot-chess/pull/105), [#97](https://github.com/Gergo019/blindspot-chess/issues/97)

## 2026-11-28: Journey end-to-end checks (#97 / PR #103)

**Goal:** The journey works end to end on the real stack, and stays accessible and within the CSP: Playwright scenarios on the demo data, with axe and the CSP guard on every new screen (ADR 0007, ADR 0008, #52, #74). Frontend and test code only.

**Changes:**
- **`frontend/e2e/journey.spec.ts`:** "10. the learning journey", one serial sequence of 9 tests:
  1. the data is fresh;
  2. the map before the start, with axe and the narrow layout, and proof that viewing started nothing;
  3. a needs-positions lesson;
  4. "Start lesson" with Tab and Enter, and the first practice puzzle right, with the review's arrow keys, axe on the puzzle and the answer, and the narrow lesson layout;
  5. the second practice puzzle wrong and the third right;
  6. a real mouse drag and the confirm step's "Choose another move";
  7. a second check answer refused (409) from a stale tab;
  8. the last check and the result, with axe, the five finding links and a reload;
  9. the map afterwards.
- **`wait-for-demo.sh`:** after the analysis, it also waits until lesson 1's drills exist (`positionsNeeded` 0 in `GET /api/journey`), under the same timeout. The CI step's name and the README say so.
- **`PuzzleBoard`:** renders react-chessboard's own pieces inside labelled images ("White knight on f3"), because of axe (below), with a unit test.
- **`playwright.config.ts`:** the note on parallel runs explains why the journey is serial and that it needs fresh data.
- **README:** the e2e section lists what the suite covers, the drill wait, and that the journey needs a fresh stack.
- **`CHANGELOG.md`:** one entry under Unreleased.

**Decisions:**
- **Decided by Gergo:**
  - one serial sequence, because the scenarios change data, with the demo's real ending (not mastered, a retry needs 2 more positions);
  - moves from the findings API, for the finding whose position is the puzzle's FEN;
  - the browser's 409 console error allowed in the one test that provokes it;
  - the findings flake (below) tracked in #104 rather than fixed here.
- **State:**
  - **One worker, in order:** the sequence runs in one worker, and a failure skips the rest.
  - **Fails fast on stale data:** test 1 fails with "run it on a new stack" on data that is not fresh.
  - **No interference:** no other spec reads the journey, and the journey changes nothing the findings specs read, so they stay parallel.
- **"A full lesson by keyboard only" and "a real mouse drag" in one lesson.** The demo has one lesson with five puzzles, each answered once, so the drag is made on a check puzzle and then withdrawn with "Choose another move" (a check waits for "Submit move"). All five answers are typed into the field, and the confirm step, "Next" and "Start lesson" are reached with Tab.
- **Moves are checked against their source.** The test asserts one finding per puzzle and five different findings; "Correct" and "Not this one" confirm the drills' stored verdicts. On the throwaway stack, the findings' best move was accepted by all five drills' verdicts (for one it is not the drill's first choice, d8d7 against g8h6, but it is accepted).
- **dnd-kit swallows clicks until 50 ms after a drop.** It stops click events on the document from the start of a drag until 50 ms after the drop, so the drop is not also a click. Enter on a button is a click, and the test pressed it within those 50 ms. A person cannot click that fast, so it is not a product bug; the test presses again while the button is still there, waiting on the field (`toPass`), not on time.
- **The drag needs the whole board on screen:** the default 720 px window cuts the board's last rank, so that test uses 1280×1200.
- **The second tab in the 409 test is not under the guard.** The guard (fixtures.ts) watches the test's own page; that page is the one that gets the 409.

**axe:**
- **Finding:** on a puzzle, `aria-command-name` (serious). react-chessboard renders every piece inside dnd-kit's `role="button"`, which has no name. `EvidenceBoard` avoids it by being `inert`; `PuzzleBoard` cannot, because dragging needs the buttons.
- **Fix:**
  - the library's `defaultPieces`, each wrapped in `role="img"` with "White knight on f3", passed as `pieces`;
  - each button takes its name from that, and the look is unchanged;
  - after the fix, there are no serious or critical violations on the map, a puzzle, an answered puzzle or the result, in both themes.
- **No exception recorded.**

**Verification:**
- **Frontend, in the pinned Node 26.13.1 image:**
  - `npm test`: 197 tests, all passing;
  - `npm run lint`: clean;
  - `prettier --check`: clean;
  - `npm run build`: passes.
  - The CSP guard passes unchanged.
- **Throwaway stacks** (`bs97`, `bs97b` and `bs97c`, their own ports, `down -v`; `blindspot_db-data` untouched), in the pinned Playwright image:
  - the journey sequence three times on reset data: all passing;
  - the full suite on a fresh stack with `CI=true`: 19 of 19 in 13 s.
- **CI on this PR:**
  - attempt 1: the job took 6.3 min (analysis 251 s, drills +10 s, Playwright 38 s). All journey tests passed; the existing findings test 4 failed (below).
  - attempt 2: green in 8.8 min (a slower analysis of 331 s, drills +60 s, Playwright 49 s).
  - **Compared with before:** the job took 6.0–7.8 min (median 6.3) before this PR, and the Playwright step 38 s on `main`. So the drill wait adds about 10–60 s and the journey tests about 10 s, with no extra job.
- **The final run on the devlog commit** is reported with the PR.

**Open points / risks:**
- **#104: a stale piece after a fast step.**
  - **What fails:** the existing findings test "4. chips and the arrow keys" can fail when the board's animation is still running (CI attempt 1).
  - **Locally:** 4 of 40 runs failed under load, and 40 of 40 passed with "reduce motion".
  - **Cause:** react-chessboard's animation can leave a stale piece when the position changes during it. **Corrected in #104:** wrong; the board was right, and the e2e helper `pieceOn` raced the animation (see that entry).
  - **Status:** on `main` already; a player stepping fast could see a wrong board for a moment. Until #104, a rerun of the failed job passes.
- **Not reachable on the demo data:** a mastered lesson and a retry, because there is one fillable lesson and no unused position. They stay covered by `LessonServiceIT`, `lesson_mastery.feature` and `LessonScreen.test.tsx`.
- **The journey sequence needs fresh demo data:** CI always starts a new stack; locally, `docker compose down -v` first.

**Links:** [#97](https://github.com/Gergo019/blindspot-chess/issues/97), [PR #103](https://github.com/Gergo019/blindspot-chess/pull/103), [#104](https://github.com/Gergo019/blindspot-chess/issues/104), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [ADR 0008](decisions/0008-learning-journey.md)

## 2026-11-28: Finding link in the lesson result (#100 / PR #102)

**Goal:** The lesson result links every position to the finding it came from (ADR 0007, amendment of 2026-11-21, "Result"). The lesson API did not give the finding's id, so #96 linked only the game (decided by Gergo: backend first).

**Changes:**
- **Backend:**
  - `LessonService.Solution` and `JourneyResponses.Solution` gain `findingId`, the id of the finding the drill came from, taken from `FindingReadService.detail`;
  - the solution is still built only for answered items.
- **`JourneyApiIT`:**
  - the unanswered-item leak test also forbids `findingId` and `finding`;
  - a new test: an answered item's `findingId` equals its drill's finding and is known to `GET /api/findings/{id}`, while unanswered items have no solution and no `findingId`.
- **Frontend:**
  - `LessonSolution.findingId`;
  - the result's "The finding" link (`findingPath`, through the router) next to "Game on Lichess";
  - the fixture gives each answered item a finding (40 + position);
  - tests for the links, opening a finding from the result, and no link for a position without a solution.
- **ADR 0007:** the #96 note says the link is done.
- **`CHANGELOG.md`:** one entry under Unreleased.

**Decisions:**
- **`findingId` lives inside the solution, not on the item.** That keeps "an unanswered puzzle reveals nothing about its game" a single rule (the solution is null until the answer), not a second one to keep in step.
  - Rejected: an item field that is null until answered.
- **Both links stay:** the finding is the evidence (board, facts, evidence line), the game on Lichess is the source.
- **The finding link is an in-app link.** A plain click goes through the router; a modified click (new tab) is left to the browser. It is named "The finding of position N", so the repeated links are told apart.
- **The id comes from the findings read service** (`FindingReadService.detail(...).id()`), which the solution already reads; no access to the analysis context's entities was added.

**Verification:**
- **`mvn verify` in `backend/`** (pinned Maven image, Testcontainers): 135 unit tests and 187 integration tests (`JourneyApiIT` 48, one new), all passing.
- **`frontend/`** (pinned Node 26.13.1 image):
  - `npm test`: 196 tests in 15 files, all passing;
  - `npm run lint`: clean;
  - `prettier --check`: clean;
  - `npm run build`: passes.
  - The CSP guard passes unchanged.
- CI on this PR.

**Open points / risks:**
- Whether the findings screen links back to a lesson stays open (ADR 0007).

**Links:** [#100](https://github.com/Gergo019/blindspot-chess/issues/100), [PR #102](https://github.com/Gergo019/blindspot-chess/pull/102), [#96](https://github.com/Gergo019/blindspot-chess/issues/96), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md)

## 2026-11-28: Lesson and result screens (#96 / PR #101)

**Goal:** A player can work through a lesson: read the short explanation, solve the puzzles on the board, see the evidence for every answer, and end with an honest result (ADR 0007, amendment of 2026-11-21; ADR 0008). Frontend only, on the journey API (#90), `PuzzleBoard` (#94) and the map (#95).

**Changes:**
- **`lesson/LessonScreen.tsx`:** the lesson at `/journey/lessons/:unit/:number`, replacing the placeholder. It covers:
  - the unstarted page with "Start lesson", and the needs-positions page;
  - the puzzle with its side panel;
  - the check confirm step;
  - the answer;
  - the error notices;
  - the result.
- **`lesson/AnswerPanel.tsx`:** what an answer reveals.
- **`lesson/LessonResult.tsx`:** the result, with the next lesson from `GET /api/journey`.
- **`lesson/progress.ts`:** the next item, "Position i of n" over the items shown, and the supported task.
- **`PuzzleBoard`:** `awaiting="confirmation"`, so a chosen but unsent check move is not announced as "Checking…".
- **`test/mockApi.ts`:**
  - routes can name the method (`"POST /api/…"`);
  - a handler can be a function (a lesson before and after it is started);
  - lesson and answer fixtures.
- **ADR 0007:** a dated note in the amendment (decisions 1 and 3, and the finding link waiting for #100).
- **`CHANGELOG.md`:** one entry under Unreleased.
- **Tests:**
  - `LessonScreen.test.tsx` (21);
  - the map's two node tests now open the real lesson screen.

**Decisions:**
- **Decided by Gergo:**
  - opening a lesson only reads it, and only "Start lesson" and "Retry the mastery check" call the start POST;
  - a needs-positions lesson is an ordinary page;
  - a check puzzle asks "Submit move" or "Choose another move" before sending, while practice sends at once;
  - items are a list with their own positions;
  - only "Find a safe move" is rendered.
- **No finding link yet (decided by Gergo):** the lesson API has no finding id, so the result links each position to its game on Lichess for now, and #100 adds the finding id to the backend first. Whether the findings screen links to a lesson stays open, as the issue allowed.
- **Where the player is:**
  - **Local, then confirmed:** the next item is the first one neither answered on the server nor done in this visit. The lesson is read again only when that runs out, to get the result's facts (first try, mastered, retry), and after a conflict.
  - **No page jump:** a pinned position keeps the board on the puzzle while its answer is shown.
- **One message for both 409s.** `ApiError` keeps nothing from the response body (#24), so "already answered" and "changed by a re-analysis" read the same. The notice says both, and the reload shows what is still open.
  - Rejected: reading the problem's `detail` in the client (it would let server text into the UI).
- **A failed request never loses the move.** "Send again" resends it (a check answer that did arrive comes back as a 409 and is handled as above), or the player chooses another.
- **Focus:** the answer's heading, the result's heading, the confirm step's "Submit move" and a notice each take the focus when they appear. Each move's result is announced by `PuzzleBoard`'s `role="status"` region; no new live region.
- **No new colours:** the check marker is bold text, the notice has a `--text` border, and focus rings use the existing `--focus`.

**Verification:**
- **In the pinned Node 26.13.1 image:**
  - `npm test`: 195 tests in 15 files, all passing;
  - `npm run lint`: clean;
  - `prettier --check`: clean;
  - `npm run build`: passes.
  - The CSP guard passes unchanged.
- **Mutation check** (throwaway worktree): check puzzles sending without the confirm step, and opening a lesson calling the start POST, make 12 of the 21 lesson tests fail.
- **On a throwaway Compose stack** (project `bs96`, its own ports, demo data, `down -v` afterwards; the local `blindspot_db-data` untouched), after waiting until lesson 1 had its 5 drills: three ad-hoc Playwright walkthroughs in the pinned Playwright image, kept outside the repository.
  1. **Lesson 2 and lesson 1:** lesson 2 shows its needs-positions page; lesson 1 stays `AVAILABLE` while viewed and starts only with the button.
  2. **The whole lesson:**
     - practice with the engine's moves, and the check's first item with the game's mistake through "Submit move";
     - focused "Correct" and "Not this one";
     - the review's orange and blue arrows stepped by keys;
     - a result that is not mastered and needs 2 more positions, with 5 Lichess links and the practice note;
     - a second check answer refused with 409 by the API;
     - the result surviving a reload.
  3. **A deleted check position's finding:** the void check shows in the result and on the map.
- CI on this PR.

**Open points / risks:**
- **The finding link** follows with #100.
- **Not checked on the real stack:**
  - a retry: the demo has no unused positions, ADR 0008;
  - a 409 from a re-analysis during an answer: the unit tests and #90's deterministic backend test cover it;
  - axe in both themes.

  These are for the Playwright and axe issue that comes next. Its journey scenarios have to wait for the drills, not only for the analysis (devlog of #95).

**Links:** [#96](https://github.com/Gergo019/blindspot-chess/issues/96), [PR #101](https://github.com/Gergo019/blindspot-chess/pull/101), [#100](https://github.com/Gergo019/blindspot-chess/issues/100), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [ADR 0008](decisions/0008-learning-journey.md)

## 2026-11-28: Journey map and navigation (#95 / PR #99)

**Goal:** A player can open the journey and see where they stand: the map of lessons with the evidence for each state (ADR 0007, amendment of 2026-11-21, "Map"; ADR 0008). Frontend only, on the journey API of #90. The lesson screen is #96.

**Changes:**
- **`api/types.ts`:** the journey and lesson types, mirroring `JourneyResponses.java`.
- **`api/client.ts`:** `journey`, `lesson`, `startLesson` and `answer`. The POSTs send `Content-Type: application/json`, also without a body.
- **`router.ts`:**
  - `/journey`;
  - `/journey/lessons/:unit/:number`, with strict patterns for both segments;
  - `lessonRoutePath`.
- **`Header`:** Findings, Games, Journey; the disabled "Drills" item is gone.
- **`journey/JourneyScreen.tsx`:** the map, in the board-and-side-panel layout: the board preview, "Your blind spot", and the lessons.
- **`journey/preview.ts`:** which position the board previews.
- **`journey/LessonPath.tsx`:** the lessons as a list of buttons, each with its state in words.
- **`journey/LessonPlaceholder.tsx`:** the lesson route until #96.
- **ADR 0007:** the lesson route is corrected to `/journey/lessons/:unit/:number` (the key has a slash; ADR 0008, amendment of #90).
- **Tests:**
  - `JourneyScreen.test.tsx` (12);
  - `router.test.ts` (+21);
  - `client.test.ts` (4);
  - `App.test.tsx` updated for the navigation;
  - journey fixtures in `test/mockApi.ts`.
- **`CHANGELOG.md`:** one entry under Unreleased.

**Decisions:**
- **Decided by Gergo:**
  - the preview shows only a started recommended lesson (its first unanswered item), read-only with `EvidenceBoard`, and the map never calls the start POST;
  - with every item answered (the demo's failed check), the first practice item;
  - every node opens its lesson, also one that needs positions (no locks);
  - "Your blind spot" from `GET /api/patterns`, because the journey's `unit.report` has no window or threshold, which `BlindSpotCard` needs.
- **The decision's premise did not hold, and its outcome does not change.** The decision said a lesson that was never started answers GET with 404. It answers 200 with no items: `JourneyApiIT.anUnassignedLessonCanBeReadWithoutItems`, confirmed on the real stack. A lesson that is not started has nothing to preview either way, so the map does not request it at all.
- **States are words, not colours or badges.** The recommended node has `aria-current="step"`, the visible text "Recommended next" and a stronger border. Nothing rewards: the texts say what is the case.
- **Notes for cases the decision did not name:**
  - no recommended lesson: "No lesson is recommended right now.";
  - a started lesson whose items a re-analysis deleted: "This lesson has no position left to show.";
  - the lesson request failing: "The lesson's next position could not be loaded."
- **The route accepts only what the API could accept:** a unit of lower-case words joined by single hyphens, and a positive number of up to 3 digits without a leading zero. Whether the lesson exists stays the API's answer (#96 handles its 404).

**Verification:**
- **In the pinned Node 26.13.1 image:** `npm test` (174 tests in 14 files, all passing), `npm run lint`, `prettier --check` and `npm run build` are all clean. The CSP guard passes unchanged.
- **On a throwaway Compose stack** (own project name and ports, demo data, `down -v` afterwards; the local `blindspot_db-data` volume untouched):
  - the real responses of `GET /api/journey` and of a started lesson matched the types field for field;
  - with all 5 drills prepared, lesson 1 was AVAILABLE and recommended with 5 positions, and lessons 2–5 needed 5 each;
  - a start POST without a Content-Type got 415;
  - nginx served the SPA at the lesson route.
- **Drill preparation timing:** during drill preparation, a read can see 4 of 5 drills ("1 more position needed"). The map then tells the truth of that moment; Playwright scenarios on the demo data will have to wait for all 5 drills, not only for the analysis.
- CI on this PR.

**Open points / risks:**
- **The map is not yet checked in a real browser**, nor with axe in both themes; that comes with the Playwright tests after the lesson screen.
- **`frontend/e2e/wait-for-demo.sh` waits for the analysis only.** A journey scenario also needs the drills, which are prepared about a minute per drill afterwards.
- **The README's status line still says "No drills yet".** It changes with the release that brings the journey.

**Links:** [#95](https://github.com/Gergo019/blindspot-chess/issues/95), [PR #99](https://github.com/Gergo019/blindspot-chess/pull/99), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [ADR 0008](decisions/0008-learning-journey.md)

## 2026-11-28: Interactive PuzzleBoard (#94 / PR #98)

**Goal:** The board a player moves pieces on in a lesson (ADR 0007, amendment of 2026-11-21, "PuzzleBoard"; ADR 0008). It has the look of `EvidenceBoard`, can be used without a mouse, and knows no answer. This is the first frontend step of the journey (#74): a component and its tests, with no screen and no API calls.

**Changes:**
- **`components/PuzzleBoard.tsx`:**
  - props `fen`, `orientation`, `prompt`, `onMove({ uci, san, fen })`, `result` (`"correct"`, `"wrong"` or null) and `review` (`{ gameMoveUci, evidenceLineUci }` or null, only after the answer);
  - moves by dragging, by click-then-click, or by a labelled text field (SAN or UCI);
  - a labelled promotion group;
  - a `role="status"` region for every result;
  - after the answer, the review: an orange arrow for the game's move and blue for the evidence line, with chips and arrow keys.
- **`chess/moveInput.ts`:** input to a legal move, a pending promotion or a refusal, using chess.js only.
- **Shared with `EvidenceBoard`, not copied:**
  - `components/boardLook.ts`: the look, "reduce motion", the square styles;
  - `components/BoardArrows.tsx`: the halo arrows.

  `EvidenceBoard` imports both; its output is unchanged.
- **Reused from the findings screen, by extraction:**
  - `boardView.ts`: `lineView` (the line branch of `buildView`, from a start position instead of a finding), `lineLabelAt`, `plyOf` and `nextStep`;
  - `findings/useStepKeys.ts`: the arrow-key listener;
  - `findings/LineChips.tsx`: the chips.

  `FindingsScreen` and `FindingPanel` use these now.
- **`styles.css`:** the puzzle's status line, field and promotion group, with the existing tokens.
- **Tests:**
  - `moveInput.test.ts` (19);
  - `PuzzleBoard.test.tsx` (17, with the real react-chessboard);
  - `PuzzleBoard.drag.test.tsx` (4, with a stubbed board).
- **`CHANGELOG.md`:** one line under Unreleased.

**Decisions:**
- **The component cannot hold an answer:** it has no prop for the accepted moves, the engine's move or the game's move, and a `@ts-expect-error` test keeps it so (`tsc` runs on the tests). The review is a separate prop that the screen passes only after the answer.
- **One answer per mount.** After a move the inputs are disabled until the screen mounts the next puzzle (or the same practice puzzle again, with a new `key`). That rules out a double answer to a check puzzle from a double drop or a double Enter.
- **The move is handed on at once,** without a "confirm" step. The ADR has none. Whether a check puzzle, which has one try, should ask before sending is for the lesson screen to decide.
- **`review` is played from the puzzle's FEN,** which is right for "Find a safe move": the game's move was played from the same position. "See the capture" (not built yet) starts after the mistake and will need its own review line.
- **No move numbers from the API:** `plyOf` reads them from the FEN (side to move and full-move number), so the chips say "4. Nxe5" as on the findings screen.
- **Selection is a neutral ring** (`--text` between halos), because orange and blue mean "your mistake" and "evidence" (ADR 0007). "Correct" and "Not this one" are text with an `aria-hidden` icon, no third colour.
- **Dragging is tested on the handler, not the gesture.** react-chessboard drags through dnd-kit's pointer sensors, which jsdom cannot drive, so `PuzzleBoard.drag.test.tsx` stubs the board and calls `onPieceDrop` as react-chessboard does. The real gesture comes with the lesson screen's Playwright test.
- **The tests find the status region by test id as well as by role:** dnd-kit renders its own `role="status"` region inside the board.
- **No new dependency.**

**Verification:**
- In the pinned Node 26.13.1 image:
  - `npm test`: 137 tests in 12 files, all passing;
  - `npm run lint`: clean;
  - `prettier --check`: clean;
  - `npm run build` (with `tsc`): passes.
- The CSP guard (`security.test.ts`) passes unchanged.
- The 6 act() warnings in the output come from `App.test.tsx` and appear on `main` too.
- CI on this PR.

**Open points / risks:**
- **Unchecked without a screen:**
  - dragging in a real browser;
  - focus order next to react-chessboard's unnamed piece buttons;
  - what screen readers say;
  - axe in both themes.

  These belong to the lesson screen and its Playwright tests.
- **The board group still contains react-chessboard's unnamed, focusable piece buttons** (#52). They are needed for dragging, so the board cannot be `inert` as `EvidenceBoard` is. The text field is the keyboard path, and axe on the real screen will show whether the buttons need more.

**Links:** [#94](https://github.com/Gergo019/blindspot-chess/issues/94), [PR #98](https://github.com/Gergo019/blindspot-chess/pull/98), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [ADR 0008](decisions/0008-learning-journey.md)

## 2026-11-27: Journey and lesson endpoints (#90 / PR #93)

**Goal:** The journey over HTTP for the frontend (ADR 0008, "API"): the map, a lesson, starting it or its retry, and answering a puzzle. Slice 3 of the journey backend, on #88 and #89. These are the first endpoints that change data; there is still no sign-in (#60).

**Changes:**
- **`training/api`:**
  - `JourneyController` exposes `GET /api/journey`, `GET` and `POST /api/lessons/{unit}/{number}`, and `POST /api/lessons/{unit}/{number}/items/{position}/answer`;
  - `JourneyResponses` holds the response and request records.
- **`LessonService`:**
  - **Start:** the start runs in its own transaction. A start that loses a race on a unique constraint returns the lesson the other start stored.
  - **Answer:** an answer that fails on the foreign key to an item a re-analysis just deleted raises `LessonChangedException`.
  - **Items:** every item carries its board orientation. An item carries its `solution` (the game, the game's move, the evidence line, the engine's move, the accepted moves) only once it is answered.
  - **Errors:** the not-found texts are fixed ("No such lesson", "No such lesson item").
- **`common/api`:**
  - `ProblemException` lets a controller answer a domain exception with a status and a fixed text;
  - `NotFoundException(detail)` replaces the key constructor;
  - `ApiExceptionHandler` answers 415 with "Content-Type must be application/json." (Spring's own detail repeated the request's Content-Type).
- **`Curriculum`:**
  - `Unit.key()`;
  - `lesson(unit, number)`, which checks both parts before any lookup.
- **ADR 0008:**
  - a third dated amendment: lesson URLs, status codes, the races;
  - the API table now shows the two-segment paths.
- **`CHANGELOG.md`:** one entry for the journey backend, #88 to #90. #88 and #89 had not added one.
- **Tests:**
  - `JourneyApiIT` (47);
  - `ReadApiIT`'s OpenAPI test lists every path exactly; the read endpoints stay GET only and the only writes are the journey's two JSON POSTs;
  - the problem-detail assertion moved to `ApiProblems`, so both API tests check errors the same way.

**Decisions:**
- **Decided by Gergo:**
  - the two-segment path;
  - items as a list with their positions;
  - 409, 400 and 404 for the domain exceptions;
  - the two races as clean answers;
  - no echo of the URL in errors;
  - JSON-only POSTs.
- **The domain stays free of HTTP.** The controller turns `CheckAlreadyAnsweredException`, `LessonChangedException` and `IllegalMoveException` into a `ProblemException`, which `ApiExceptionHandler` handles like Spring's errors, so `instance` is set in one place.
  - Rejected: handlers for training exceptions in `common/api` (`common` would depend on `training`).
  - Rejected: an `@ExceptionHandler` in the controller (it bypasses `createResponseEntity`, which sets `instance`).
- **A malformed lesson number is a 404 too**, not a 400 (`abc`, `0`, `01`, `-1`, too large). The path names a lesson, and anything that is not one of the curriculum's lessons is "No such lesson".
  - Rejected: a typed `int` path variable, which would answer such URLs with a 400 in another shape.
- **The solution is decided in the service, not the controller:** "only for answered items" is a rule (ADR 0008), so `LessonService.Item.solution` is null until the item is answered.
- **The two retries race** is handled like two first starts: the same transaction boundary and re-read, tested. The issue named only first starts, but the start POST is idempotent for retries too.
- **The races are tested deterministically.** A second JDBC connection holds the competing change uncommitted. The test waits until PostgreSQL reports the request waiting on a lock (`pg_stat_activity`), then commits. The polling has a 30-second ceiling but does not depend on timing to provoke the race.
- **`firstTry` in an answer** says whether this was the item's first attempt in the lesson; with `correct`, that is "solved first try".

**Verification:**
- **`mvn verify` in `backend/`** (pinned Maven image, Testcontainers): 135 unit tests and 186 integration tests (139 + 47 `JourneyApiIT`), all passing.
- **Mutation check** (throwaway worktree): each of these makes the targeted tests fail:
  - a start that never re-reads after a lost race (2 tests, 500);
  - the deleted-item race not translated (500);
  - the solution sent for unanswered items (2);
  - Spring's default 415 detail (3).
- CI on this PR.

**Open points / risks:**
- **No sign-in (#60):** anyone who can reach the backend can start lessons and answer for the configured player. The ports are bound to 127.0.0.1 (#62); #60 comes before any hosted demo.
- **`instance` is the request path,** as on every error since #86, so it contains the URL. The no-echo rule applies to `title` and `detail`.
- **The journey map is tested with demo-like data** (5 positions from 5 analysed games). A Playwright run against the real demo data comes with the frontend.

**Links:** [#90](https://github.com/Gergo019/blindspot-chess/issues/90), [PR #93](https://github.com/Gergo019/blindspot-chess/pull/93), [ADR 0008](decisions/0008-learning-journey.md)

## 2026-11-27: Lesson service and mastery rules (#89 / PR #92)

**Goal:** A player can start a lesson, answer its puzzles and pass the mastery check, with every rule enforced in the backend (ADR 0008 and its amendments). Slice 2 of the journey backend, on the lesson model of #88. No HTTP layer yet; the endpoints come in #90.

**Changes:**
- **`LessonService`** (training context, current player):
  - `lessons()`, `lesson(key)`, `start(key)` and `answer(key, position, move)`;
  - derived states `NEEDS_POSITIONS`, `AVAILABLE`, `IN_PROGRESS`, `MASTERED`, the "recommended" flag, the positions still needed and `retryAvailable`. Nothing new is stored.
- **Answers:** through `LessonAssignment.answer` → `Drill.answer`, with the stored-verdict lookup and SM-2 of #36. `DrillService.answerOf` builds the answer with its evidence for both paths.
- **`FindingReadService.factsByFinding(motif)`:** the training context reads the facts it orders positions by through the analysis context's read side, not its repository.
- **`LessonAssignment`:**
  - a check item deleted by a re-analysis voids the check (`isCheckVoid`, `needsNewCheck`), and a void check is retried like a failed one;
  - a retry's pair starts at the highest position + 2;
  - `currentCheck` is the run of consecutive check positions ending at the last check item.
- **Migration `V7__one_lesson_per_drill.sql`:** unique `lesson_items.drill_id`. The V6 index on `drill_id` is replaced by the constraint's index. V1 to V6 are unchanged.
- **`NotFoundException`:** a constructor for keys (`hanging-piece/1`).
- **Tests:**
  - `lesson_mastery.feature` (7 scenarios, `LessonSteps`, through the service);
  - `LessonServiceIT` (11);
  - `LessonModelIT` (+4);
  - `LessonAssignmentTest` (+2).
- **ADR 0008:** a second dated amendment (2026-11-27, #89) records the decisions below. The `lesson_items` row and the re-analysis consequence point to it.

**Decisions:**
- **Decided by Gergo:**
  - lessons take positions in lesson order, the last 2 are the check (both as in #91);
  - a drill belongs to at most one lesson, held in the database (V7);
  - a deleted check item voids the check, which is retried under the existing rule;
  - no check-number column.
- **The retry leaves a gap (chosen here):**
  - **Why the old rule failed:** the even-count rule from #91 cannot support a void check. After one check item is deleted and a retry adds a pair, the number of check items is odd for good, so the lesson could never be mastered.
  - **The rule now:** a retry's pair starts one position after a free one (1–5, then 7 and 8). Two checks are never neighbours, so the current check is simply the run of consecutive check positions at the end. The case #91 could not detect, one item deleted from each of two checks, is now detected without a check number (tested).
  - **Rejected:**
    - a check-number column (Gergo: no);
    - counting checks by item creation time, which is not reliable inside one transaction.
- **Positions are counted from the highest, not from the number of items.** `items.size() + 1` (#91) reuses a taken position after a re-analysis deleted an earlier item, and the unique `(assignment_id, position)` would refuse the retry.
- **The database refusal of a concurrent second check answer is the same conflict.** The service flushes the attempt and turns a violation of the partial index into `CheckAlreadyAnsweredException`, so #90 maps one exception to 409.
- **"Recommended next" is the first lesson, in order, that is available or in progress.** A lesson that needs positions is never recommended. With the demo data, nothing is recommended once lesson 1 is mastered.
- **Starting a lesson whose check is still being answered changes nothing.** A retry starts only after the whole check is answered (and failed) or is void (as in #91).

**Verification:**
- **`mvn verify` in `backend/`** (pinned Maven image, Testcontainers): 135 unit tests (133 + 2) and 139 integration tests (117 + 22: `LessonServiceIT` 11, `LessonModelIT` 4, 7 Cucumber scenarios), all passing.
- **Mutation check** (throwaway worktree): each of these makes the targeted tests fail:
  - V7 without the unique constraint;
  - the service without the translation of the database refusal;
  - the retry at the highest position + 1.
- CI on this PR.

**Open points / risks:**
- **A re-analysis that deletes practice items does not refill the lesson.** An assigned lesson does not change, so it may have fewer than 3 practice items afterwards (in the ADR amendment).
- **Rare races are not translated:**
  - an answer while a re-analysis deletes that item fails on the foreign key;
  - two first starts of the same lesson at once hit the unique `(user_id, lesson_key)`.
  
  Both are left to #90's error handling (a plain 500 today).
- **Loading items reads each item's drill separately** (at most 7 per lesson plus retries). Fine for slice 1; batch it if lessons grow.
- **#90 has to map the exceptions:** `CheckAlreadyAnsweredException` → 409, `IllegalMoveException` → 400 or 422, and `NotFoundException` → 404.

**Links:** [#89](https://github.com/Gergo019/blindspot-chess/issues/89), [PR #92](https://github.com/Gergo019/blindspot-chess/pull/92), [ADR 0008](decisions/0008-learning-journey.md), [#88](https://github.com/Gergo019/blindspot-chess/issues/88)

## 2026-11-27: Lesson model and curriculum (#88 / PR #91)

**Goal:** The stored lesson model of the learning journey (ADR 0008, "Curriculum, progress and what is stored", and the amendment of 2026-11-27), before it has a service or an API: which drills belong to which lesson for a player, when the player passed the lesson's mastery check, the curriculum in code, and the rules. Slice 1 of the journey backend; the lesson service and Cucumber features (#89) and the endpoints (#90) follow.

**Changes:**
- **Migration `V6__lessons.sql`** (V1 to V5 unchanged):
  - `lesson_assignments` (`user_id`, `lesson_key`, `curriculum_version`, `mastered_at`; unique `(user_id, lesson_key)`);
  - `lesson_items` (`assignment_id`, `drill_id`, both cascading, `position`, `role`; unique `(assignment_id, position)` and `(assignment_id, drill_id)`; a generated `is_check`);
  - `drill_attempts.lesson_item_id` and `is_check`, with the partial unique index `(lesson_item_id) WHERE is_check`, a composite foreign key `(lesson_item_id, drill_id, is_check)` to the item, and a CHECK that `is_check` needs an item.
- **Training context:**
  - `Curriculum`: `journey-1`, unit `HANGING_PIECE`, lessons `hanging-piece/1` to `/5`, target 5 + 2, minimum 3 + 2;
  - `LessonFilling` (pure): the order and how unassigned lessons share the unused positions;
  - entities `LessonAssignment` and `LessonItem` with the rules, `CheckAlreadyAnsweredException`;
  - `LessonAssignmentRepository`.
- **Reused from #36:** `Drill.answer` gains a package-private variant that names the lesson item. A lesson answer goes through the same verdict lookup and SM-2 as a review. `DrillAttempt` maps the two new columns.

**Decisions:**
- **`is_check` is checked against the item, not only copied.** A partial index cannot look at `lesson_items`, so the ADR copies the role. A copy can drift: an attempt on a check item marked `is_check = false` would get around the one-attempt index. `lesson_items` has a generated `is_check`, and the composite foreign key makes the attempt's copy, and its drill, match the item.
  - Rejected: a trigger. It is more code for the same guarantee, and it is invisible in the table definition.
- **Attempts cascade with their item.** An item is deleted only with its drill (whose attempts are deleted anyway) or its assignment (only with the user).
  - Rejected: `SET NULL`, which would leave check attempts without an item and break the CHECK.
- **Unassigned lessons share the unused positions in lesson order.** Each lesson takes up to 7 of what the lessons before it left, and is fillable with at least 5. A later lesson never takes what an earlier unassigned lesson would get. Under soft locking a user can open any lesson, and without this rule, opening lesson 3 first would take lesson 1's positions. With the demo data only lesson 1 fills, as #74 decided.
  - Rejected: a fixed block per lesson number (positions 1–7, 8–14, …). New findings re-sort the pool, so the blocks would shift under the lessons.
- **The last 2 positions of a lesson are its check**, after the practice in the heuristic's order. The check comes at the end of the lesson, and on positions further down the order.
- **Order:** direct losses before discovered losses, then a higher `materialLost`, then the drill id, so the order is stable. A missing `materialLost` (an older detector) counts as 0.
- **Mastery is per check:** the lesson is mastered when both items of the current check are solved first try. A right answer from a failed check and one from its retry do not add up. Checks are added whole, at consecutive positions. After a re-analysis deletes one check item, the count of check items is odd (or the last two are not neighbours), so the remaining item never combines with an earlier check's item (tested in `LessonModelIT`). One item deleted from each of two checks is not detected; that would need the check's number stored with the item (open point).
- **A retry is checked before it changes anything:** a refused retry adds no item. "Unused across all lessons" is the caller's to find (`findUsedDrillIds`, `LessonFilling.retryPositions`). The entity refuses any position that is already one of its items.
- **Texts are a first version:** the titles are "Hanging pieces 1" to "5", with one shared explanation. Hand-written content stays out of scope (#74).

**Verification:**
- `mvn verify` in `backend/` (pinned Maven image, Testcontainers): 133 unit tests (101 + 32 new) and 117 integration tests (106 + 11 new), all passing.
  - `LessonAssignmentTest` 20, `LessonFillingTest` 12, `LessonModelIT` 11.
  - The new IT covers: a check with an item deleted by a re-analysis never combining with an earlier check, a second check attempt refused by the index, a wrong `is_check` or drill refused by the foreign key, a check attempt without an item refused, items deleted with their drill while `mastered_at` stays, and the unique assignment and position.
- **The database tests can fail:** in a throwaway worktree, without the partial index and without the cascade on `lesson_items.drill_id`, exactly those two tests of `LessonModelIT` fail.

**Open points / risks:**
- **Not decided by the ADR, chosen here** (in the PR's final report for Gergo): how unassigned lessons share positions, which positions are the check, and whether a drill may be in two lessons. Today only the domain rule (unused = not an item of any lesson) prevents that; the database allows it.
- **A check with an item deleted by a re-analysis can no longer be passed or retried:** it is neither complete nor failed. That is rare, but #89 has to decide what such a lesson offers, for example a retry on new positions. If it should be airtight, including one item deleted from each of two checks, `lesson_items` needs a check number (a new migration); not added here because the ADR does not have it.
- Issue #88's body ends with a "Generated by Claude Code" footer (not created in this PR); left for Gergo.

**Links:** [#88](https://github.com/Gergo019/blindspot-chess/issues/88), [PR #91](https://github.com/Gergo019/blindspot-chess/pull/91), [ADR 0008](decisions/0008-learning-journey.md), [#74](https://github.com/Gergo019/blindspot-chess/issues/74)

## 2026-11-27: Mastery retry needs unused positions (ADR 0008, open question (a))

**Goal:** Decide ADR 0008's open question (a) before the backend journey is built: what a mastery retry uses when no unused positions are left. With the demo data this happens on the very first retry, because lesson 1 uses all 5 positions. Documentation only.

**Changes:**
- `docs/decisions/0008-learning-journey.md`:
  - a dated amendment (2026-11-27) with the decision, the reasons, what changed and the consequences, in the style of ADR 0007's amendment;
  - the header's date line points to it;
  - "Mastery": a retry right away only on 2 unused positions; check positions are never repeated within a lesson; otherwise "positions still needed", practice and reviews;
  - "Soft locking": no new lesson state; a lesson with a failed check stays `IN_PROGRESS`, with the derived `retryAvailable` and "positions still needed";
  - "API": `GET /api/journey` and `GET /api/lessons/{key}` carry `retryAvailable`; `POST /api/lessons/{key}` also starts a retry, and with too few unused positions changes nothing and returns the lesson (200);
  - "Rejected options", "Consequences" (the demo and the Playwright scenario for a failed check), and "Open questions": (a) points to the amendment, (b) stays open, with a note that retries draw from the same order.

**Decisions:**
- **A retry is offered only when at least 2 unused positions exist (option B), decided by Gergo.** A repeated check would measure memory, while the ADR says mastery "never calls it transfer" and progress comes only from solving puzzles. Rejected: repeating the same check positions, marked as a repeat (option A), because the repeat would still set `mastered_at`.
- **No new lesson state and no error for "no retry possible".** It is a fact about the data, like `NEEDS_POSITIONS`, so `POST` returns 200 with the lesson unchanged. Rejected: a 409, which would make a normal situation look like a failure.

**Verification:** documentation only. Every relative link and anchor in ADR 0008 resolves (checked against the files and the headings).

**Open points / risks:**
- Places that still say the old thing and are left as they are:
  - ADR 0007's amendment lists "Retry the mastery check" in the result without the condition; ADR 0008 now governs it;
  - issue #74 (the design proposal and the answers comment, "A failed check can be retried right away");
  - the 2026-11-21 devlog entry for ADR 0008 ("with an immediate retry"), which is history.
- With the demo data, the retry itself cannot be shown end to end until "See the capture" adds drills.

**Links:** [ADR 0008](decisions/0008-learning-journey.md#amendment-2026-11-27-a-retry-needs-unused-positions), [#74](https://github.com/Gergo019/blindspot-chess/issues/74)

## 2026-11-27: Problem details always carry "instance" (#85 / PR #86)

**Goal:** Unblock Dependabot PR #82 (Spring Boot 4.1.2 → 4.2.0, springdoc 3.2.0 → 3.2.1). Its Backend check failed in `ReadApiIT.unknownApiPathsAre404ProblemDetails`: the 404 body for an unknown `/api/...` path had no `instance` field. Find the cause, and make every problem detail from the API carry `instance` again, on both versions, without loosening the "no internals" rule of #51 and #60.

**What broke:** Under Boot 4.2.0 (Spring Framework 7.1.0), the problem detail for `GET /api/proxy-check` still had status 404, `application/problem+json`, `status` and `title`, and no internals, but no `instance`. Testing showed that **every** error response had lost it: 404, 405, 400 and 500. Only this one test asserted the field.

**Root cause:**
- **Removed in Spring Framework 7.1, on purpose.** Up to 7.0, `HttpEntityMethodProcessor` and `RequestResponseBodyMethodProcessor` set an empty `instance` to `request.getRequestURI()`. In 7.1.0 that block is gone; I compared the 7.0.10 and 7.1.0 source jars. The change is spring-framework#35969 ("ProblemDetail instance field set from the current URL path, does not respect RFC", commit ac65288), listed under "Attention Required" in the 7.1.0-RC1 release notes.
- **The reason** (Framework 7.1 release notes wiki): RFC 9457 defines `instance` as a URI identifying a specific occurrence of the problem, which a plain request path is not. Applications that want it set it themselves: in the handler, or with an `ErrorResponse.Interceptor`, which gets request access only from 7.1 (spring-framework#37410).
- `ProblemDetail#setInstance`'s javadoc in 7.1.0 still describes the old default, and Spring Boot 4.2's release notes do not mention the change.
- **The code path is the same on both versions** (web debug logging): `ResourceHttpRequestHandler` throws `NoResourceFoundException`, `ExceptionHandlerExceptionResolver` hands it to `ApiExceptionHandler` (via `ResponseEntityExceptionHandler`), and `HttpEntityMethodProcessor` writes the `ProblemDetail`. Only the last step stopped adding `instance`.

**Changes:**
- `ApiExceptionHandler`:
  - overrides `createResponseEntity`, which `ResponseEntityExceptionHandler#handleExceptionInternal` calls for every framework error, and sets `instance` to the request path (without the query) when it is empty; an `instance` set elsewhere is kept;
  - our own three handlers (type mismatch, method validation, unexpected 500) now return through `handleExceptionInternal` too, instead of building the `ResponseEntity` themselves;
  - a raw path that is not a valid URI gives no `instance`, instead of an exception inside the error handler;
  - the class javadoc explains why.
- `ReadApiIT`: the shared `problem()` helper asserts that `instance` equals the request's raw path on every error. The failing assertion in `unknownApiPathsAre404ProblemDetails` is unchanged.
- `ApiExceptionHandlerTest` (new, 5 tests, no server).
- No dependency change: the version bump stays in #82.

**Decisions:**
- **Keep the path as `instance`**, as the API has always done and as the #51 / #60 tests established. It tells a client which call failed.
  - Rejected: dropping `instance` (Spring's new default). It changes the API's error contract and would need the test weakened.
  - Rejected: a generated per-occurrence id (a UUID). It is closer to the RFC, but it is only useful together with logging that id, and it is its own decision; recorded as an open point.
- **One central place, `createResponseEntity`**, instead of patching single cases. It is the same hook on 7.0 and 7.1, and every response of the handler passes through it.
  - Rejected: an `ErrorResponse.Interceptor`. Its request-aware variant exists only in 7.1, so on 4.1.2 it would need `RequestContextHolder`.
  - Rejected: overriding `createProblemDetail`, Spring's interim tip in #35969. It is not called for problem details built elsewhere, such as ours or an `ErrorResponseException`'s own body.
- **Our handlers now go through `handleExceptionInternal`.** On 7.1 that also records a 5xx on the HTTP server observation. It does not set the request's error attribute, because the body is not null. Neither changes the response.

**Verification:**
- **Reproduced:**
  - `ReadApiIT` on `main` (Boot 4.1.2, Framework 7.0.10): 39 passed.
  - With a temporary bump to Boot 4.2.0 and springdoc 3.2.1 (working tree only): 1 error, the NPE on `instance`, as on #82.
- **With the fix:**
  - temporary 4.2.0 bump: `ReadApiIT` 39 passed, `ApiExceptionHandlerTest` 5 passed;
  - bump reverted (`pom.xml` identical to `main`): full `mvn verify` passed, 101 unit and 106 integration tests;
  - all in the pinned Maven image, with Testcontainers.
- **The tests can fail:** in a separate worktree, with 4.2.0 and the fix switched off, 19 of 39 `ReadApiIT` tests fail at the new `instance` assertion. That is the unknown path, 8 wrong methods (405), 7 bad parameters (400, conversion and validation), 2 not found (404) and the 500.
- **CI on PR #86 (fffdc67), all green:** Backend 2m10s (101 + 106 tests, the same counts as locally), Analysis service 3m11s, Frontend 31 s, Docker Compose stack 1m13s, End-to-end 7m31s, and the CodeQL checks.

**Open points / risks:**
- **After merging:** comment `@dependabot rebase` on #82 and check that its Backend check turns green. #82 is eligible under the two-week rule from about 3 Dec (Boot 4.2.0 was published on 19 Nov).
- **Whether `instance` should become a real per-occurrence id** (RFC 9457) instead of the path, together with logging that id. Not needed now; worth deciding with Spring Security (#60) or a hosted demo.
- **Another case of the same footer:** issue #85's body ends with a "Generated by Claude Code" footer, against the no-attribution rule. It was left as it is, for Gergo to decide.

**Links:** [#85](https://github.com/Gergo019/blindspot-chess/issues/85), [PR #86](https://github.com/Gergo019/blindspot-chess/pull/86), [#82](https://github.com/Gergo019/blindspot-chess/pull/82), [spring-framework#35969](https://github.com/spring-projects/spring-framework/issues/35969), [spring-framework#37410](https://github.com/spring-projects/spring-framework/issues/37410), [Spring Framework 7.1 release notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.1-Release-Notes)

## 2026-11-21: Drills with accepted moves and per-move verdicts (#36 / PR #81)

**Goal:** A drill accepts every good-enough move, not only the engine's first choice (finding A10 of the 2026-11-14 review). Every legal move of its position has a stored verdict from `POST /judge` (#78), answers are checked by lookup, illegal moves are refused, and a background job prepares drills from findings. Part b of #36, for the learning journey (ADR 0008).

**Changes:**
- **`V5__drill_verdicts.sql`:**
  - `drill_move_verdicts`: one row per legal move, PK `(drill_id, move_uci)`, exactly one score.
  - The verdicts' engine version, depth, threads, hash and `accept_below` on `drills`.
  - `drills.task`, with unique `(user_id, finding_id, task)` instead of `(user_id, finding_id)`.
  - `drill_preparations`, with a CHECK that `PENDING` has a retry time and `SKIPPED` has none.
  - The migration refuses to run if `drills` has rows (nothing created drills before), rather than inventing verdicts.
- **`training`:**
  - `Judgement` (the checked `/judge` result) and `MoveVerdict` (the stored row, an embeddable record in an element-collection map keyed by UCI).
  - `Drill` gains the task, the verdicts and their engine settings. `answer` looks the move up, and `IllegalMoveException` covers a move with no verdict. `fromFinding` enforces the sanity rule.
  - `DrillService.answer`; `DrillPreparation` and its repository with the id query; `DrillPreparationService`, `DrillPreparationJob`, `DrillPreparationScheduler` and `DrillPreparationProperties`.
- **`analysis`:**
  - `AnalysisClient.judge` shares the error mapping with `analyze`.
  - A new `Kind.BUDGET_EXCEEDED` for a 503 whose `detail.reason` is `JUDGE_BUDGET_EXCEEDED`.
  - `AnalysisService` treats that kind like an outage (`/analyze` never sends it).
  - `AnalyzeApi` gains the `/judge` records.
- **Settings:** `blindspot.training.drill-preparation.*` (`DRILL_PREPARATION_BATCH_SIZE` 5, `_INTERVAL` 60 s, `_RETRY_AFTER` 1 h), in `application.yml`, `.env.example` and Compose. The scheduler pool goes from 2 to 3.
- **Tests:** `drill_answers.feature` with `DrillAnswerSteps`; `DrillTest` rewritten (22); `DrillPreparationIT` (new, 9); a drill test in `AnalysisEndToEndIT`; 5 more `SchemaIT` tests; 3 `/judge` tests in `AnalysisClientTest`; `TestData.forkJudgement()`. Every Spring test context switches the new job off.
- **Docs:** `README.md` (data model, drills, the Cucumber list, roadmap) and `CHANGELOG.md`.

**Decisions:**
- **The lookup is the legality check.** Every legal move has a verdict, so a move without one is illegal. The alternative, a Java chess library, was rejected: none is maintained on Maven Central (see `AnalysisEndToEndIT`), and it would be a second source of truth for the rules.
- **An illegal answer changes nothing:** the exception is thrown before any state changes, no attempt row is written, and the SM-2 values stay as they were. The Cucumber scenario and `DrillTest` check this.
- **The verdict response is checked before anything is stored** (`Judgement`):
  - same position as requested; unique moves; at most 4 decimals;
  - `accepted` agrees with `drop < acceptBelow`; at least one accepted move;
  - a verdict for the game's move.

  A violation is treated like an unreadable response (retried later, logged at ERROR), because it means backend and service disagree.
- **Budget exceeded: retry after 1 hour, no cap on attempts.** The analysis service is shared with the analysis job, so a budget failure most likely means it was busy, and a later try can succeed. The attempts are counted, so a cap can be added if one position keeps failing.
  - Rejected: retrying in the next run (one minute of Stockfish every minute for a position that is always too slow).
  - Rejected: skipping at once (the task asked for a retry).
- **422 and the sanity rule skip for good**, with the reason recorded: both would fail the same way again.
- **An unavailable service stops the run and records nothing**, like the analysis job, but without its back-off. With a one-minute interval and one call per run, that is cheap; a back-off can follow if the logs get noisy.
- **One drill per finding and task, prepared for every user.** The user comes from the finding's game. `FIND_SAFE_MOVE` only; "See the capture" is its own change (ADR 0008).
  - For that change: the position after the mistake is the next half-move's `fen_before`, but that row does not exist when the game ended right after the mistake (resignation), so that change must handle it.
- **`chances_drop`** instead of `drop`, the name in #36 and ADR 0008: `DROP` is a reserved word in PostgreSQL.
- **Training reads findings through the `EntityManager` and one native id query, not the analysis repositories** (ADR 0008, bounded contexts).
- **The Cucumber steps answer through `DrillService`, not HTTP**, because no drill endpoint exists yet. The feature says so, and the steps move to HTTP with the lesson API.

**Verification:**
- Local, in the pinned Maven image (`maven:3.9-eclipse-temurin-25@sha256:93b8a14e…`), with the repo root, the Docker socket and `TESTCONTAINERS_HOST_OVERRIDE`: `mvn verify` passed, **96 unit and 106 integration tests**.
  - A targeted re-run confirmed the new tests ran: `AnalysisEndToEndIT` 4 (the new one prepares a drill with the real service: 27 legal moves judged, the game's Nd4?? rejected and refuted by exd4), `SchemaIT` 14, `DrillPreparationIT` 9, `BusinessRulesIT` 26 (18 + 8 new scenarios).
- **The tests can fail** (separate worktree from 216544f):
  - `answer` back to "only the engine's first choice" fails 3 `DrillTest` tests and 2 Cucumber scenarios (Nc3 correct; 6 days after two correct answers);
  - ignoring the budget reason fails 2 `AnalysisClientTest` tests and both budget tests in `DrillPreparationIT`.
- **CI on PR #81 (216544f), all green on the first attempt:**
  - Backend 1m59s (96 + 106 tests, the same counts as locally);
  - Analysis service 3m52s; Frontend 31 s; Docker Compose stack 1m11s; End-to-end 7m38s;
  - the CodeQL checks.
- **Two of my own mistakes, caught before committing:**
  - a Maven image digest typed from memory (it did not exist; the real one comes from the backend's Dockerfile);
  - a wrong count of legal moves in the end-to-end test (29 instead of 27, now counted with python-chess).

**Open points / risks:**
- **Load:** with the defaults, a backlog of findings costs up to 5 `/judge` calls per minute, each up to the 60 s budget, on the same analysis service as the analysis job. The demo's 5 findings take about 25 s in total. Watch it with real imports.
- **The stored `drop` vs the classification:** the sanity rule compares the recomputed verdict with 0.1, not with the finding's classification (≥ 0.2), so a borderline mistake can still become a drill as long as it loses at least 0.1.
- **Next:** the journey's backend (lessons, mastery, the API; ADR 0008), after Gergo decides ADR 0008's open question (a).

**Links:** [#36](https://github.com/Gergo019/blindspot-chess/issues/36), [PR #81](https://github.com/Gergo019/blindspot-chess/pull/81), [#78](https://github.com/Gergo019/blindspot-chess/issues/78), [ADR 0008](decisions/0008-learning-journey.md), [#74](https://github.com/Gergo019/blindspot-chess/issues/74)

## 2026-11-21: Per-move verdicts in the analysis service, POST /judge (#78 / PR #80)

**Goal:** Judge every legal move of a drill position, so the backend can check a learner's answer by lookup and show board evidence for every wrong answer (ADR 0008, part a of #36). The time budget is part of the work: measure the real time per drill, choose a configurable default from it, and enforce it, without shortening a search.

**Changes:**
- `app/judge.py` (new):
  - FEN validation (`parse_position`): not a FEN, not a legal position, or a finished position is a 422, so an invalid position never reaches Stockfish.
  - The pure verdict rules (`verdicts`, `is_accepted`).
  - The loop with the budget (`judge`).
- `app/engine.py`: `Engine.search_move` searches one root move (`root_moves`, UCI `searchmoves`) at the pinned depth from a cleared state.
- `app/models.py`: `JudgeRequest` (`fen`, at most 100 characters), `Verdict`, `JudgeResponse`.
- `app/main.py`: `POST /judge`. Over budget it is a 503 with `detail.reason = "JUDGE_BUDGET_EXCEEDED"`; a missing engine stays a 503 with a string `detail`.
- `app/config.py`: `JUDGE_BUDGET_SECONDS` (positive number, default 60), also in `.env.example` and `docker-compose.yml`.
- Tests:
  - `test_judge.py` (no engine);
  - `test_judge_engine.py`;
  - `test_judge_golden.py` with `tests/golden/judge/` (4 positions);
  - `test_judge_fuzz.py`.
  - `regenerate.py` gains `--judge NAME FEN` and regenerates the judge files with the others.
- `tests/measure_judge.py`: the measurement below, to run on purpose. It is not a test.
- `analysis-service/README.md` (the endpoint, the budget, the setting, the golden files) and `CHANGELOG.md`.

**Measurement** (`python -m tests.measure_judge`):
- **Setup:** the 20 demo games analysed; both drill positions (before and after the mistake) of each of the 5 hanging-piece findings judged with the budget off. Apple M4, Docker Desktop (aarch64, 10 CPUs), depth 16, 1 thread, 64 MB.

| Game, ply | Find a safe move | See the capture |
|---|---|---|
| 008j6z3b, 9 | 39 moves, 3 accepted, 5.96 s | 43 moves, 1 accepted, 10.92 s |
| 008pkspi, 36 | 35 moves, 1 accepted, 7.35 s | 38 moves, 1 accepted, 11.15 s |
| 00ckuzm1, 66 | 31 moves, 1 accepted, 2.41 s | 8 moves, 1 accepted, 1.84 s |
| 00jay4x6, 22 | 31 moves, 1 accepted, 3.40 s | 43 moves, 1 accepted, 6.47 s |
| 00lv6mdm, 16 | 45 moves, 9 accepted, 5.89 s | 31 moves, 1 accepted, 7.56 s |

- **Summary:** 1.84 to 11.15 s per drill, median 6.22 s. Per search: median 0.182 s, max 0.293 s.
- **Checks:** every mistake rejected (drop 0.51 to 1.49) and every opponent capture accepted.
- On CI (amd64) the analysis service's tests took 3:15, against 1:50 locally.

**Decisions:**
- **Default budget 60 s:** over 5× the slowest measured drill. At the worst per-search time seen (0.29 s), it covers about 200 legal moves, close to the maximum of 218, or about 100 on a machine twice as slow.
  - A tighter budget was rejected: the demo positions have at most 45 legal moves, and a budget that is too tight means a drill is never created.
  - The setting exists so that a slower machine can raise it.
- **The budget is checked between searches, never inside one:** depth stays fixed, so a verdict is reproducible.
  - Rejected: a time limit per search (`Limit(time=...)`), which would make results depend on machine speed.
  - Rejected: cancelling a running search and discarding it (more code, for an overrun of at most one search, about 0.3 s).
- **Over budget is a 503 with a structured `detail`,** not a new status code. It is a server-side condition, and `reason` tells it apart from an engine outage (a string `detail`), so #36 can decide to skip the drill rather than retry forever.
- **The drop is measured against the best judged move,** not against a separate search of the whole position. The best move then always has drop 0, and no extra search is needed.
  - Consequence: a move's `score` comes from a search of the position *before* it, so it differs a little from `/analyze`'s `scoreAfter` for the same move (Qe2 in 008j6z3b: -577 against -613).
  - The backend's sanity rule (#36) compares the drop with the threshold, not scores across endpoints.
- **Field names follow the backend's columns (#36),** not the issue's wording: `refutationUci` (the line *after* the move, space-separated like `evidenceLineUci`) instead of `pv`. `drop` is rounded to 4 decimals for `NUMERIC(5,4)`, which also keeps the golden files stable across platforms.
- **One search per legal move, in UCI order:** the order of searches is the same on every run.
- **Golden positions are derived, not typed.** I typed one FEN by hand at first and it had a stray bishop (`008pkspi-ply36-after`). It was regenerated from the move itself, and `test_every_golden_position_is_a_drill_position_of_a_golden_finding` now fails if a golden position is not one of the golden findings' drill positions.
- **Engine tests read the golden files** instead of judging the same positions again: the golden test already proves the live output equals them. The suite went from 2:40 to 1:50 locally.

**Verification:**
- Local, in the test image: **189 passed** (no-engine, engine, golden, fuzz).
- **The tests can fail** (in a separate worktree from the commit): `drop <= 0.1` fails the threshold test, and a disabled budget check fails both budget tests.
- **CI on PR #80 (6e152e0)**, all jobs green after one re-run: Backend 1m55s, Analysis service 3m56s (189 passed in 3:15), Frontend 23 s, End-to-end 6m04s, and the CodeQL checks.
  - **The Docker Compose stack job failed first** on the known Maven Central error: `spring-boot-starter-parent` could not be resolved in the backend's image build, and the single retry from #71 also failed 30 s later.
  - It is unrelated to this PR (the backend is unchanged) and passed on the re-run of the failed job.

**Open points / risks:**
- **#71's one retry was not enough this time:** Central failed twice, 30 s apart. If it happens again, consider a second retry with a longer wait, or a Maven repository mirror for the image build.
- **Budget failures on slower machines:** the measurement is from one fast machine. CI's engine tests are about 1.8× slower, which still leaves room within 60 s. The backend should log budget failures so a too-tight budget shows up.
- **Strict acceptance:** with drop < 0.1, most demo "Find a safe move" positions accept only one move (4 of 5; one accepts 9). Safe but slightly weaker moves count as wrong. That is the threshold #36 and ADR 0008 chose; watch it when lessons are played.

**Links:** [#78](https://github.com/Gergo019/blindspot-chess/issues/78), [PR #80](https://github.com/Gergo019/blindspot-chess/pull/80), [#36](https://github.com/Gergo019/blindspot-chess/issues/36), [ADR 0008](decisions/0008-learning-journey.md), [#71](https://github.com/Gergo019/blindspot-chess/pull/71)

## 2026-11-21: ADR 0008, the learning journey (#77 / PR #79)

**Goal:** Record the design of the learning journey's first slice (one unit, Hanging Pieces) before any code, as ADR 0007 did for the UI. The design and Gergo's answers to its seven questions are in #74.

**Changes:**
- `docs/decisions/0008-learning-journey.md` (new):
  - **Progress:** the curriculum is defined in code; lesson membership and mastery are stored; per-puzzle progress is derived from `drill_attempts`.
  - **Lessons fill up from findings:** at least 3 practice and 2 check items each, and the map says how many positions are missing.
  - **Tasks:** "Find a safe move", then "See the capture".
  - **Answer checking:** in the backend, by lookup in stored verdicts for every legal move (#78, #36).
  - **Mastery:** 2 check puzzles, both right first try, with an immediate retry; a check item is answered once, enforced by a partial unique index.
  - **Soft locking.**
  - **API:** four endpoints; the POSTs are JSON only until sign-in (#60).
  - **Rejected options**, and an honest statement that slice 1 measures practice, not transfer.
- `docs/decisions/0007-frontend-board-and-visual-identity.md`: an amendment of 2026-11-21.
  - "Drills" becomes "Journey".
  - The map, lesson and result screens.
  - The `PuzzleBoard` (drag, click-click, a typed SAN/UCI move, a promotion choice; correctness decided by the server; axe and the CSP guard on the new screens).
  - What "no gamification" allows and forbids on the map.
  - Pointers to the amendment from the header, Identity and Layout sections.
- `README.md`: the Phase 3 roadmap line names the journey and the slice 1 order (#77 → #78 → #36 → the journey's backend, board and screens).
- `CHANGELOG.md`: both ADR changes under Unreleased.

**Decisions:**
- **The ADR follows Gergo's answers on #74, with no changes.**
- **Strict locking is listed as rejected**, with the proposal's reason: a game mechanic more than a learning aid, which ADR 0007 keeps out.
- **The numbering skips 0006.** ADR 0006 stays reserved for the knight-fork detector (#26), as the devlog of #30 says.
- **One open question is recorded as open, not decided** (#77 allows either): what a mastery retry uses when no unused positions are left. With the demo data this happens on the very first retry, because lesson 1 uses all 5 positions. The options are in ADR 0008, open question (a).
- **The findings screen keeps no "Find a better move" button**, as in the code today; a link from a finding to its lesson is left to the frontend issue.

**Verification:**
- All 34 relative links in the four changed files resolve, including the anchors (`README.md#the-coaching-loop`, `CONTRIBUTING.md#database`, the new ADR 0007 amendment anchor, and the ADR 0002 amendment). Checked with a script that resolves each path from the file's folder and compares anchors with GitHub's heading slugs.
- CI on PR #79 (6425626) was green: Backend 2m10s, Analysis service 1m56s, Frontend 32 s, Docker Compose stack 1m15s, End-to-end (Playwright) 7m16s. The CodeQL checks also passed: they now run on PRs, since CodeQL's default setup was turned on (2026-11-21, 10:24).

**Open points / risks:**
- ADR 0008, open question (a): decide before the backend journey.
- The PR was marked ready before this entry landed. It should be merged only after the final report.

**Links:** [#77](https://github.com/Gergo019/blindspot-chess/issues/77), [PR #79](https://github.com/Gergo019/blindspot-chess/pull/79), [#74](https://github.com/Gergo019/blindspot-chess/issues/74), [#78](https://github.com/Gergo019/blindspot-chess/issues/78), [#36](https://github.com/Gergo019/blindspot-chess/issues/36)

## 2026-11-21: Repository hygiene from the health check (#72 / PR #73)

**Goal:** Close the small gaps the project health check of 2026-11-21 found: an image pinned by tag only, two manifests outside Dependabot, two shipped packages missing from the notices, CONTRIBUTING rules that did not match practice, and done items still open in issues.

**Changes:**
- `docker-compose.yml`: `pgvector/pgvector:pg17@sha256:b513c48566e4777cd3370451400000c78eda6a08131d68f4c31d4a76f27bd8fd` (multi-platform index, amd64 and arm64), with a comment to stay on PostgreSQL 17.
- `.github/dependabot.yml`:
  - a new **`docker-compose`** entry for `/` (monthly, grouped), ignoring major updates of `pgvector/pgvector`;
  - the pip entry now has `directories: [/analysis-service, /tools/demo-data]`.
- `THIRD_PARTY_NOTICES.md`: `scheduler` 0.28.0 (MIT, Copyright Meta Platforms; via React DOM) and `tslib` 2.9.1 (0BSD, Copyright Microsoft Corporation; via @dnd-kit). Versions and copyright lines are taken from `package-lock.json` and their licence files.
- `CONTRIBUTING.md`:
  - the devlog entry goes into the last commit before a PR is marked ready;
  - a new rule **"Merge only after the final report"** (every required check passed on the last commit);
  - Dependabot PRs are exempt from the devlog rule (their PR and CI run are the record; a follow-up PR that needs a decision gets the entry).
  - The devlog header says the same.
- Issues: ticked **#37's N+1 item**, solved in #51 / PR #63 (fetch joins and a query-count test), and **#60's "revisit the CSP"**: #24 draws arrows in SVG, and the Playwright guard (#52) finds no CSP violations. #60's only open item is now Spring Security with sign-up.

**Decisions:**
- **`docker-compose`, not `docker`, for `/`:** the request named "docker (/)", but Dependabot's `docker` ecosystem reads Dockerfiles only, and the root has none, so that entry would find nothing. Compose files have their own ecosystem, `docker-compose`, which the published Dependabot schema lists.
- **The pinned digest is the one everything was tested with:** `b513c485…` was built 2026-11-12, nine days ago, which is newer than the two-week age used for new dependencies. But it is not a new choice: the `pg17` tag has pointed to it since then, and every local run (the fresh-clone checks, the end-to-end runs, the health check) and every CI run used it. Pinning freezes the tested image; an older build is not addressable through the tag.
- **No PostgreSQL major upgrades from Dependabot:** `pg17` reads as version 17, so Dependabot would offer `pg18`. A major PostgreSQL upgrade needs a data migration, so it stays a manual decision, like the Java and Python lines.
- **One pip entry with two directories** instead of a second entry, so both get the same schedule and grouping. The demo-data tool pins only `chess==1.11.2`, the same python-chess as the service.

**Verification:**
- `docker compose config` is valid and resolves the pinned image; `docker pull` of the digest succeeds; the local image has this exact digest.
- `dependabot.yml` validates against SchemaStore's Dependabot 2.0 schema (`check-jsonschema 0.29.4`: "ok -- validation done"). **GitHub's own "Dependabot config file validation" check did not appear on this PR's commit** (on #62 it ran on a merge commit), so the final confirmation is Dependabot's first run after merge (Insights > Dependency graph > Dependabot).
- CI on PR #73 (097589d), all five jobs green. The Docker Compose stack and End-to-end jobs pulled `pgvector/pgvector:pg17@sha256:b513c485…`. Times: Backend 1m32s, Analysis service 1m52s, Frontend 29 s, Docker Compose stack 1m10s, End-to-end (Playwright) 6m35s.

**Open points / risks:**
- Check after merge that Dependabot lists the `docker-compose` and the second pip directory without errors.
- From the health check, still for Gergo to decide: the required checks (Frontend and End-to-end are not required yet), the repository security settings, and the bounded-context boundaries.

**Links:** [#72](https://github.com/Gergo019/blindspot-chess/issues/72), [PR #73](https://github.com/Gergo019/blindspot-chess/pull/73), [#37](https://github.com/Gergo019/blindspot-chess/issues/37), [#60](https://github.com/Gergo019/blindspot-chess/issues/60)

## 2026-11-21: CI resilience against Maven Central "absent" errors (#70 / PR #71)

**Goal:** Stop a brief Maven Central outage from failing CI. On 2026-11-20 three runs failed before any test ran, with `org.springframework.boot:spring-boot-starter-parent:pom:4.1.2 (absent): Could not find artifact … in central`; each passed when re-run unchanged.

**Changes:**
- `.github/workflows/ci.yml`, Backend job: a new step **"Resolve dependencies (one retry)"** before the build runs `mvn -B dependency:go-offline`. On failure it emits a `::warning::`, waits 30 s and runs once more with **`-U`**; a second failure fails the step.
- `backend/Dockerfile`: the same single retry on `dependency:go-offline`, with `-U`. This Dockerfile is built by the Docker Compose and End-to-end (Playwright) jobs.

**Decisions:**
- **The Maven cache was not the cause.** The question was whether `actions/setup-java`'s Maven cache had stored a "not found". The logs of all three failures say no:
  - #64, Docker Compose stack: inside `docker build`, so no CI cache at all;
  - `main` 2eac4e9 (#68 merge), Backend: `maven cache is not found`;
  - #69 (PR), Backend: `maven cache is not found`.
  In each case Maven started from an empty local repository, and Central answered "not found" for an artifact that exists. The cache key is the hash of `pom.xml`, which those PRs had changed. `setup-java` adds `-ntp`, so the logs show no download attempts.
- **The retry must use `-U`.** After a 404, Maven writes `*.lastUpdated` into the local repository and does not ask the remote again until the update interval (daily) has passed. Reproduced locally in the pinned Maven image against a local mirror (`jwebserver`):
  - a 404 left `spring-boot-starter-parent-4.1.2.pom.lastUpdated`;
  - with the POM then served, a plain retry failed with "was cached in the local repository and resolution is not reattempted until the update interval of central has elapsed or updates are forced";
  - the retry with `-U` fetched the POM.
  (That run then stopped at the POM's own parent, which the test mirror did not serve; the fetch past the cached 404 was the point.)
- **One retry after 30 s, not more:** the observed outages were short (each re-run minutes later passed). A longer loop would only delay a real failure, such as a wrong version or an artifact that really is missing.
- **A separate step** makes a retry visible in the run summary (the warning annotation) and keeps the retry out of `mvn verify`, so test failures are never retried.

**Verification:**
- Both scripts were run exactly as they are in the files: the step text extracted from `ci.yml`, and the `RUN` command from the Dockerfile. They ran against a stand-in `mvn` that records its calls:
  - first call fails → second call `mvn -B [-q] -U dependency:go-offline` succeeds → exit 0;
  - both calls fail → exit 1 after exactly one retry.
- `docker build --no-cache backend`: builds (232 s locally).
- CI on PR #71 (160ea8f), all five jobs green: the new step took 34 s with no retry needed, the build step 121 s (Backend job 2m45s); Analysis service 2m14s, Frontend 26 s, Docker Compose stack 1m16s, End-to-end (Playwright) 7m31s.
- Separately, the red `main` run for 2eac4e9 was re-run unchanged: all five jobs green.

**Open points / risks:**
- `mvn verify` can still download things `dependency:go-offline` does not resolve (for example some test-time plugin dependencies). They are not retried; if that ever fails the same way, the first step's local repository already holds everything that was resolved.
- If Central's outages get longer than about half a minute, consider a mirror (a cache proxy) rather than more retries.

**Links:** [#70](https://github.com/Gergo019/blindspot-chess/issues/70), [PR #71](https://github.com/Gergo019/blindspot-chess/pull/71)

## 2026-11-21: Release v0.2.0 (PR #69)

**Goal:** Tag the web app as v0.2.0: everything since v0.1.0, with the README showing the product as it is today and a quick start that works on a fresh clone.

**What v0.2.0 delivers** (since v0.1.0 on 2026-11-16):
- **The web app** (#50, #51, #24): a read-only findings screen on a read-only API.
  - the blind-spot report with its sample size;
  - the findings with their own URLs;
  - the board before the mistake, with your move in orange and the evidence in blue;
  - the evidence line in SAN, stepped by click or keyboard;
  - the best move on request, the game's moves, and the engine and detector behind each finding.
- **Tests that prove it:** Playwright end to end against the real stack with the demo data, including axe in both themes (#52), and the product rules as Cucumber features (#68).
- **Security** (#60, #62): local-only ports, the analysis service unpublished, tested security headers with a CSP, `SECURITY.md` with private reporting, least-privilege CI with actions pinned by SHA, and API errors without internals.
- **Licences** (#59): the analysis service is GPL-3.0-or-later (python-chess); everything else stays MIT. `THIRD_PARTY_NOTICES.md` lists every bundled asset.

**Changes in this PR:**
- `CHANGELOG.md`: Unreleased moved to `[0.2.0] - 2026-11-21`, with a one-line summary, and grouped as **Added / Changed / Security**:
  - **Security:** `SECURITY.md`, local-only ports, the security headers, the API's error handling, and the CI permissions and pins;
  - **Changed:** the licence entry, which moved out of Added, and the JUnit 6.1.3 alignment.
  - Compare links for 0.2.0 and Unreleased.
- `README.md`:
  - the status line for v0.2.0;
  - the dark findings-screen screenshot directly under it, with one line on what it shows (it moved there from the "Web app" section);
  - the roadmap with the v0.2.0 steps ticked and "Next: #26, then #34";
  - the demo paragraph now says to open http://localhost:8081 (the SQL query stays as an alternative);
  - the analysis time corrected from "3 to 4 minutes" to "4 to 8 minutes" (measured below).
- **#68's devlog entry and CHANGELOG line** are included: #68 was merged on 6eed5a2 before that docs commit was pushed, so it is cherry-picked here, with #68's CI result filled in.

**Verification:**
- **Quick start on a fresh clone of `main` (2eac4e9)**, exactly as documented (`cp .env.example .env && docker compose up --build`, run detached). The only addition was `COMPOSE_PROJECT_NAME=blindspot-fresh`, so the clone got its own database volume instead of the existing local demo volume.
  - The stack was up after 3 min 28 s (cold image builds), with http://localhost:8081 serving `<title>BlindSpot</title>`.
  - The demo analysis was complete 11 min after the start, about 7.5 min after the stack was up: 20 games, hanging piece in 5, a pattern. That is why the README's time estimate changed.
  - "Open localhost:8081", checked in a real browser: the **Playwright suite ran against this fresh stack: 10 passed** (including axe in both themes and no CSP violations).
  - The throwaway stack and its volume were removed afterwards (`docker compose down -v` with that project name only).
- CI on PR #69: the first run's Backend job failed after 46 s with "Non-resolvable parent POM … spring-boot-starter-parent:pom:4.1.2 (absent)": Maven Central briefly reported the artifact missing. The PR changes no code; the same glitch hit the Compose job on #64. Re-running the failed jobs: all five green (Backend 1m32s, Analysis service 1m37s, Frontend 23 s, Docker Compose stack 1m15s, End-to-end (Playwright) 5m01s).

**Open points / risks:**
- **Maven Central glitches, twice now** (#64, #69): a parent POM reported "absent" for a minute fails the backend build. If it happens again, make CI resilient: let `actions/setup-java`'s Maven cache cover the parent POM, or retry the dependency step once.

**After merge:** an annotated tag `v0.2.0` on the merge commit and a GitHub release "v0.2.0" with the CHANGELOG section as notes.

**Links:** [PR #69](https://github.com/Gergo019/blindspot-chess/pull/69), [CHANGELOG 0.2.0](../CHANGELOG.md), [v0.1.0](https://github.com/Gergo019/blindspot-chess/releases/tag/v0.1.0)

## 2026-11-20: Product rules as Cucumber features (PR #68)

**Goal:** Write the rules that decide what a player sees as readable specifications that are also tests: the pattern threshold, verified explanations only, and no report for mistakes without a detector (ADR 0007's plan: one or two Cucumber scenarios after Playwright).

**Changes:**
- **Three features** in `backend/src/test/resources/features/`, in product language with no class names, SQL or endpoints:
  - `pattern_threshold.feature`: 2 vs 3 games; two mistakes in one game count once; the 21st-newest game is outside the window; blitz, unanalysed and failed games do not count; the sample size is reported with 7, 4, 25 and 0 analysed games.
  - `verified_explanations.feature`: a template that passed verification is shown. A template that failed or is pending, and facts-only or free AI text, are not. With several explanations only the verified template is shown; without any, the mistake and its moves still are.
  - `undetected_motifs.feature`: allowed knight forks on record are not reported while there is no detector; hanging pieces are listed with 0.
  - 18 scenarios in all, with Scenario Outlines where they read better.
- **Glue** in `src/test/java/.../features/`:
  - `BusinessRulesIT` is a JUnit Platform suite (engine `cucumber`, `features` on the classpath, `pretty` plugin, publishing quiet). Its name ends in IT, so **Failsafe runs it in the existing Backend job**.
  - `CucumberSpringConfiguration`: `@CucumberContextConfiguration` + `@SpringBootTest(RANDOM_PORT)`, PostgreSQL 17 through Testcontainers with `@ServiceConnection`. The container is started in a static block, because the JUnit Testcontainers extension does not run under the Cucumber engine.
  - `BusinessRuleSteps`: each scenario truncates the tables and creates the configured player; data is seeded through the repositories, never the analysis service; every check is an HTTP GET on `/api/patterns` or `/api/findings/{{id}}`. Parameter types turn the product words into the model (`template` / `facts-only AI` / `free AI`; `passed` / `failed` / `is still pending`).
- `backend/pom.xml`: `cucumber-bom` 8.0.4 imported; `cucumber-java`, `cucumber-spring`, `cucumber-junit-platform-engine`, `junit-platform-suite` (test scope); `junit-jupiter.version` 6.1.3.
- README "Product rules as features"; CONTRIBUTING: the features are where rules about what a player sees are specified, and a rule change changes its feature in the same PR. CHANGELOG.

**Decisions:**
- **Cucumber-JVM 8.0.4** (MIT, 2026-10-02); 8.1.0 (2026-11-15) is newer than two weeks. `cucumber-spring` 8.0.4 is built against Spring 7.0.9 with Spring as a provided dependency; Boot 4.1.2 brings 7.0.10.
- **JUnit 6.1.3 instead of Boot's 6.0.3:** every Cucumber 8.x engine (8.0.0 to 8.0.4) is compiled against JUnit 6.1.3, and an engine built for a newer platform API can fail at runtime on an older one. 6.1.3 (2026-08-07) passes the age rule and is a minor upgrade within JUnit 6; the whole backend now uses it (verified below). Rejected: Cucumber 7.x, which targets the JUnit 5 platform. Remove the override when Boot manages 6.1 or later.
- **Through HTTP, not services:** the features state what the player sees, so they check the API the web app uses. Seeding through repositories keeps them independent of the analysis service and Stockfish.

**Verification:**
- `mvn verify -Dit.test=BusinessRulesIT`: 18 scenarios green on the first run.
- **The features can fail:** each mutation was made on a WIP commit with the Edit tool, run, then reverted:
  - run 1, two mutations together: pattern threshold 3 → 2 and the report without the "has a detector" filter. 5 failures: the 2-game example, two mistakes in one game, the 21st game and ineligible games (threshold), and the knight-fork scenario (filter);
  - run 2: showing templates that failed instead of those that passed. 3 failures (the failed-template example, the several-explanations scenario, and the passed-template scenario).
  The working tree was clean after each revert.
- Full `mvn verify` with JUnit 6.1.3: **77 unit tests and 83 integration tests** (the 65 existing ITs plus the 18 scenarios), all green.
- CI on PR #68 (merged commit 6eed5a2), all five jobs green: Backend 2m14s (83 integration tests, of which `BusinessRulesIT` 18), Analysis service 1m36s, Frontend 30 s, Docker Compose stack 1m23s, End-to-end (Playwright) 5m20s. This entry and the CHANGELOG line were pushed after the merge and reached `main` with the v0.2.0 release PR.

**Open points / risks:**
- When #26 adds the knight-fork detector, `undetected_motifs.feature` changes with it (the motif is then reported).
- The JUnit override must be revisited with the next Spring Boot upgrade.
- Cucumber warns that `@SelectClasspathResource("features")` should be `@SelectPackages("features")`; harmless, change it in the next PR that touches the features.

**Links:** [PR #68](https://github.com/Gergo019/blindspot-chess/pull/68), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [Cucumber-JVM](https://github.com/cucumber/cucumber-jvm)

## 2026-11-20: Playwright end-to-end tests (#52 / PR #65)

**Goal:** Prove the findings screen works in a real browser against the real stack and the 20 demo games, in CI, including accessibility and the CSP.

**Changes:**
- `frontend/e2e/` with `playwright.config.ts`:
  - **Chromium only**, no retries (a flaky test fails), `forbidOnly` in CI;
  - traces and screenshots kept on failure; HTML report;
  - base URL from `E2E_BASE_URL`.
- `e2e/fixtures.ts`: an automatic **guard** fixture records `securitypolicyviolation` events (listener injected before the page's scripts), console errors and uncaught exceptions, and fails the test if there are any. Only the error-state scenario allows one console message: the browser's own "Failed to load resource … 500". Also helpers: `pieceOn(square)` reads `data-piece` on a `data-square`; `findingRow(move)` finds a row by role and name.
- **Scenarios** (all locators by role and accessible name, except the board's `data-square`/`data-piece`; no fixed sleeps; pieces checked with `expect.poll`, because the real board animates):
  1. **Blind-spot card:** one motif; "in 5 of your last 20 rapid games", "A pattern"; no knight-fork text.
  2. **Findings list:** 5 rows newest first (18… Rb6, 11… Be7, 8… Bh3, 5. Qe2, 33… Rc3+); the newest is selected into the URL; selecting Be7 changes the URL; reload keeps it; Back returns to Rb6.
  3. **Deep link:** the id of 8… Bh3 from the API; `/findings/<id>` opens it and marks its row.
  4. **Evidence line:**
     - before the move: b8 rook, b6 empty;
     - chip "19. Nxb6": knight on b6, c4 empty;
     - Home: b8 rook; →: rook on b6;
     - End: queen on f6;
     - ←: bishop on f1, f6 empty, knight on d5;
     - the caption at each step.
  5. **Best move and move list:** "Show the best move" gives "18… Nd4" with the arrow c6d4 (kind evidence); the move list marks "18… Rb6, Blunder, the finding"; clicking "19. Nxb6" shows that position.
  6. **Narrow screen (400×900):** the panel's top is below the board's bottom; the board is 300 to 400 px wide; no horizontal overflow (`scrollWidth <= clientWidth`).
  7. **Theme:** `data-theme` dark by default; light after the toggle and after a reload.
  8. **Error state:** `page.route` answers every `/api` call with 500 and a JDBC-like problem detail; the alert says "The list of findings could not be loaded." with "Try again"; neither the server text nor "500" appears.
  9. **Accessibility:** `@axe-core/playwright`, tags WCAG 2.0/2.1 A and AA plus 2.2 AA, on the findings screen with an evidence move shown, in **both themes**: no serious or critical violations.
- `e2e/wait-for-demo.sh`: polls the API until `sampleSize` is 20 (all demo games DONE) and there are 5 findings (timeout 15 min).
- **CI: new job "End-to-end (Playwright)"** (needs backend, analysis-service and frontend):
  - starts the stack with `.env.example` (demo profile), runs the Compose job's health loop, then the wait script;
  - runs the suite in `mcr.microsoft.com/playwright:v1.65.0-noble@sha256:9beb5460…` (`--network host`);
  - on failure uploads `playwright-report/`, `test-results/` (traces, screenshots) and `docker compose logs` with `actions/upload-artifact` v7.0.2, pinned by SHA.
- **Fixed in the app: the board was a keyboard and screen-reader trap** (found by scenario 9):
  - react-chessboard (through dnd-kit) renders every piece as `role="button" tabindex="0" aria-disabled="true" aria-roledescription="draggable"` with drag instructions, even with dragging off. axe: "aria-command-name (serious)"; in the browser, 25 tab stops on this position.
  - `EvidenceBoard` is now one `role="img"` with a label ("Chess board seen from Black: Position before your move 18… Rb6"), and its inside is `inert`. The board caption is `role="status"`. A unit test covers the label, the `inert` wrapper and the status.
- Vitest is limited to `src/**/*.test.{ts,tsx}`. `e2e/tsconfig.json` (Node types); ESLint checks `playwright.config.ts` with it. `.gitignore`, `.prettierignore`, `.dockerignore` and the ESLint ignores cover `playwright-report/` and `test-results/`.
- README "End-to-end tests" (how to run locally), `frontend/README.md`, THIRD_PARTY_NOTICES (test-only tools), CHANGELOG.

**Decisions:**
- **`frontend/e2e/`, not a top-level `e2e/`:** the tests are TypeScript against the frontend, share its `package.json`, lock file, lint and format rules, and Dependabot's npm entry. A separate project would duplicate all of that for no gain; they test the whole stack, but through the web app only.
- **Run in the pinned Playwright image, locally and in CI:** v1.65.0-noble (multi-arch, so arm64 on the Mac, amd64 in CI) brings Chromium and its system libraries, and **Node 26.13.1**, the same version as `.nvmrc`. The alternative, `npx playwright install --with-deps` on the runner, downloads browsers and OS packages unpinned on every run.
- **Versions:** `@playwright/test` **1.65.0** (Apache-2.0, 2026-11-05, 15 days old; 1.65.1 is too new); `@axe-core/playwright` **4.14.0** (MPL-2.0, 2026-10-15); `@types/node` 26.6.6 (MIT). `@axe-core/playwright` accepts any `playwright-core` and `axe-core ~4.14.0`, which pulled in a second `playwright-core` 1.65.1 and `axe-core` 4.14.1 (both too new). **npm `overrides` pin them to 1.65.0 and 4.14.0**, leaving one `playwright-core`. axe-core's MPL-2.0 is a file-level copyleft; it is a test tool and never shipped, noted in THIRD_PARTY_NOTICES.
- **Playwright is updated by hand:** the browser image (digest in `ci.yml`) must match `@playwright/test`, and Dependabot cannot update an image inside a workflow. So `@playwright/test` and `playwright-core` are excluded from Dependabot and upgraded together with the image; a mismatch fails loudly ("Executable doesn't exist"). axe stays under Dependabot.
- **A separate job, not more steps in "Docker Compose stack":** it waits several minutes for the demo analysis, which the smoke test does not need, and a separate name lets it be a required check of its own. It builds its own stack (the jobs run on separate runners).
- **The demo data is the oracle:** five findings and "5 of 20" come from `hanging-0.4` on the 20 demo games. A detector change that changes them must update these scenarios in the same PR, as with the golden files.
- **Accessibility exceptions: none.** After the board fix, axe reports no serious or critical violations in either theme. Minor and moderate results are not part of the gate.

**Verification:**
- Locally against the demo stack in the pinned image:
  - first run: 6 of 10 passed. The failures: the caption locator matched two elements (now `role="status"`); a piece read during the board's animation (now `expect.poll`); axe's real board finding (fixed above).
  - a second run failed with 502s: rebuilding the frontend had restarted the backend and my wait loop only checked nginx; the guard fixture reported it, and the CI job waits for both.
  - one wrong expectation in my test: after 21. Bf1 the f6 square is empty, since 20… Nd5 moved the knight.
  - then **10 of 10, and 50 of 50 with `--repeat-each=5 --workers=4`** (13.6 s).
- Frontend unit tests: 97 green (1 new: the board as a labelled image with an inert inside); lint, types (app and e2e) and Prettier clean.
- CI on PR #65, all five jobs green on the first run. **End-to-end (Playwright) 7m46s**: start the stack 85 s, wait for the demo analysis 342 s, Playwright 33 s with `npm ci` (**10 passed in 7.8 s**). Backend 2m18s, Analysis service 1m56s, Docker Compose stack 1m21s, Frontend 33 s.

**Open points / risks:**
- The suite needs the full demo analysis (a few minutes on the runner); the job has a 30-minute timeout and the wait script 15 minutes.
- Chromium only; Firefox and WebKit are in the image if needed later.
- Cucumber (one or two scenarios of the coaching loop) is next, as planned in ADR 0007.

**Links:** [#52](https://github.com/Gergo019/blindspot-chess/issues/52), [PR #65](https://github.com/Gergo019/blindspot-chess/pull/65), [#24](https://github.com/Gergo019/blindspot-chess/issues/24), [Playwright](https://playwright.dev/), [axe-core](https://github.com/dequelabs/axe-core)

## 2026-11-20: Findings screen (#24 / PR #64)

**Goal:** The first real screen (ADR 0007): see the blind-spot report and every finding on a board, step through the evidence, and check where it came from. Read-only; no drills yet.

**Changes:**
- `src/api/`: `types.ts` mirrors the backend's response records. `client.ts` is the only code that calls the backend: same-origin `/api`, GET only, and an `ApiError` that carries the status code and never the response body. `useApi.ts` loads and cancels requests.
- `src/chess/notation.ts` (chess.js 1.4.0): SAN and the position after each move, from FEN plus UCI; it stops at the first illegal move, so the UI always gets a playable prefix.
- `src/router.ts`: `/` and `/findings` select the newest finding (replacing the URL); `/findings/:id`; `/games`; anything else is "page not found". It uses the History API, so Back and Forward work.
- `src/findings/`:
  - `BlindSpotCard`: per motif, "in N of your last M rapid games", and either "A pattern: 3 or more games." or "Below the pattern threshold of 3 games, so not a pattern yet."; with fewer games than the window, a note on how many are analysed.
  - `FindingList`: newest first, 10 per page, Newer/Older; each row is a button.
  - `FindingPanel`: game line with a Lichess link, the facts, the line as SAN chips (your move orange, evidence blue), "Position before the move", "Show the best move", and "Why" only when the API returns an explanation.
  - `MoveList`: the game with `?`/`??` badges, the finding's move ringed, a click shows that position.
  - `FindingFooter`: engine, depth, threads, hash and detector version.
  - `StatusCard`: loading and error states.
- `src/findings/boardView.ts`: what the board shows for a cursor:
  - **line:** step 0 is before the mistake with your move as the orange arrow and the facts' squares marked; step 1 is after your move; then the evidence moves in blue;
  - **best:** the engine's move from the position before the mistake;
  - **game:** any position of the game, replayed from the start with chess.js.
  The caption is announced in an `aria-live` region.
- `src/findings/factRenderers.ts` (ADR 0007): every fact key has a label, a value and its board marks. `satisfies Record<keyof Facts, FactRenderer>` makes a missing renderer a type error, and a fact without a renderer is never shown.
- `src/components/EvidenceBoard.tsx` replaces `Board.tsx`: squares are ringed with `highlightStyle`; **arrows are drawn in its own SVG layer with a dark halo**; the board is oriented to the player's colour; animations only without `prefers-reduced-motion`.
- `App.tsx` routes between the screens; CSS for the screen.
- `THIRD_PARTY_NOTICES.md`: chess.js. README and `frontend/README.md` show the new screenshots (`docs/images/findings-screen-dark.png`, `-light.png`); the #50 shell screenshots are removed (they showed a screen that no longer exists).

**Decisions:**
- **chess.js 1.4.0:** BSD-2-Clause, Copyright (c) 2025 Jeff Hlywa, released 2025-06-14, no dependencies, and no `eval` or `new Function` in its build, so it runs under the CSP of #62.
- **Arrows with a halo, drawn by us.** react-chessboard's arrows are a flat colour with no outline option, and orange or blue on the blue-grey squares reaches only 1.0 to 1.9:1 (#50). An SVG overlay over the board draws each arrow as a dark halo with the colour on top, the same rule as the square rings and the legend swatches.
- **No router library.** Three views and one parameter are about 30 lines with the History API; nginx and Vite already serve `index.html` for every path. Revisit when drills add nested routes.
- **The move list comes from `/api/games/{id}/moves` and is replayed from the start** with chess.js for SAN and positions (the endpoint gives UCI, as decided in #51). The finding's own position comes from its `fenBefore`, so it does not depend on that replay.
- **Departures from the mockup in ADR 0007:**
  - "Find a better move" is not built: judging another move needs the engine, so it belongs to drills.
  - "Play the reply" became the chips, the arrow keys and "Position before the move", which do the same step by step.
  - "Show the best move" draws the engine's move in blue, the evidence colour: it is the engine's evidence, and a third colour would break "two colours carry the meaning".
- **Errors never show server details:** the client keeps only the status. The screen says "could not be loaded … try again" (with a retry button), or for a 404 "does not exist, or it is not one of yours" (no retry). A test feeds a 500 whose body contains a JDBC message and checks that neither it nor the status code appears.
- **Animations follow `prefers-reduced-motion`.** The first test run crashed with react-chessboard's "Square width not found": it measures squares to animate, and jsdom has no layout. Not animating when the user asks for reduced motion, or when `matchMedia` does not exist, fixes that and is the right accessibility default.
- **The test fixture is a real game** (the backend's TestData game: 4. Nxe5? Qg5 5. Nxf7 Qxg2), so every SAN in the tests is what chess.js derives. Its first facts ("knight on e5 lost") contradicted its own evidence line; the "captured by" renderer found no capture on e5 and the test caught it. The facts now say the pawn on g2 is lost to the queen.
- **State without effects:** React's hooks lint forbids setting state synchronously in an effect. `useApi` tags each result with its key and attempt, and the board cursor with its finding id, so "loading" and "back to step 0" are derived during render.

**Verification:**
- Frontend in the Node 26 container: lint and type check clean; **9 test files, 95 tests** (31 new):
  - **screen tests** (`FindingsScreen.test.tsx`, 16, with a mocked API):
    - threshold display: 2 games are "below the pattern threshold", 5 are "a pattern", and the note for 7 of 20;
    - URL: the newest finding is selected into the URL; a deep link to a finding not on the page loads it; selecting changes the URL and Back returns; empty state;
    - board: the start before the mistake with the orange arrow; chips with derived SAN (`4. Nxe5`, `4… Qg5`, `5. Nxf7`, `5… Qxg2`), where a chip shows its position; ← → Home End stepping, clamped at both ends; the best move drawn as `4. Nxd4`, with no "Find a better move" button; a move-list click and arrow-key stepping through the game;
    - panel: facts and footer; no "Why" without an explanation, "Why" with one;
    - errors: a 500 without the server's text or status, with a working retry; a 404 without retry;
  - fact renderers (3); notation (3); router (8); the shell test updated for routing.
- **Real stack with the demo data in headless Chrome** (http://localhost:8081):
  - `/findings/1` opens Rb6 (Black, board seen from Black) with the orange arrow b8→b6 and the capturing knight on c4 ringed in blue;
  - the chips read `18… Rb6`, `19. Nxb6`, `19… axb6`, `20. Rfe1`, `20… Nd5`, `21. Bf1`, `21… Qf6`;
  - after a reload in the light theme (the deep link survives), two → presses show "Evidence move 1 of 6: 19. Nxb6" with the blue arrow c4→b6;
  - `/` selects `/findings/1`; `/findings/999999` shows "This finding does not exist, or it is not one of yours.";
  - **0 CSP violations**; the only console entry is the browser's own network log of that deliberate 404.
- Screenshots: `docs/images/findings-screen-dark.png` (before the mistake) and `findings-screen-light.png` (one evidence move in).
- CI on PR #64, green on the first run: Frontend 25 s (lint, Prettier, types, 95 tests, build), Backend 1m53s, Analysis service 2m05s, Docker Compose stack 1m16s.

**Review fixes before merge** (Gergo's review of PR #64):
- **No line for a motif without a detector.** The card showed "Allowed knight fork: in 0 of your last 20 rapid games", which reads as "you never allow forks", while no knight-fork detector exists (#26).
  - Decision: **`/api/patterns` omits** such motifs rather than flagging them (`detectorAvailable=false` would only make every client filter them out).
  - `Motif.hasDetector()` is the switch, set to true for HANGING_PIECE and false for ALLOWED_KNIGHT_FORK; #26 flips it in the PR that adds the detector.
  - New IT: three games with knight-fork findings in the data still list only HANGING_PIECE. The existing "listed even with zero findings" test now applies to motifs with a detector.
  - The card renders what the API lists; a screen test checks there is no knight-fork line. README API table updated.
- **"Material lost: 4" for 18… Rb6, where the visible line Nxb6 axb6 is rook for knight (2).** Confirmed against ADR 0004 and recomputed with Stockfish 19 at the service's settings (depth 16, 1 thread, 64 MB), from the position before Rb6 over the same 7-ply window:
  - the best line `c6d4 a6e6 d4e2 g1h1 d7e6 c4e5 b8c8` leaves Black **+2**;
  - the played line `b8b6 c4b6 a7b6 f1e1 f6d5 e2f1 e6f6` leaves Black **−2**;
  - so materialLost = best − played = **4**: 2 actually lost plus 2 the best move would have won. That is rule 3 ("measured against the engine's best line"), and ADR 0004's Consequences name this case ("rook for knight while the best line wins a pawn: 4").
  The detector and its numbers are unchanged; the label now says what is measured, and it follows the rule that produced the number:
  - **rule 3** (default): "Material lost compared with the best move", hint "How far your line ends behind the engine's best line over the same moves … It includes what the best move would have won."
  - **rule 2** (your move captures and the reply recaptures on the same square, which the frontend recognises from the line): "Material lost in the exchange on d5", hint "What you gave up on that square minus what you took back there".
  The findings list no longer shows a bare "−4". The hint is its own row spanning both columns, and long labels wrap (13em), after the first screenshot showed the value squeezed into a one-word column. Tests cover both labels (exchange fixture: 3. Nxd5 exd5) and the hint row.
- Verification of the fixes: frontend **96 tests** green, lint and types clean; backend `mvn verify` 77 unit and **65** integration tests green. On the real stack in headless Chrome, the card shows only "Hanging piece: in 5 of your last 20 rapid games, A pattern"; the fact reads "Material lost compared with the best move: 4 points" with the hint; **0 CSP violations**. Screenshots in `docs/images/` retaken.
- CI after the fixes, all four jobs green on the first run (Analysis service (install + smoke test): 114s, Backend (build + tests): 92s, Frontend (lint + test + build): 27s, Docker Compose stack: 83s).

**Open points / risks:**
- **Playwright (#52)** will cover the same flows in a real browser in CI; the screen tests here run in jsdom with react-chessboard's layout stubbed.
- On narrow screens the panel stacks under the board as in #50; the findings screen was not screenshot-checked at phone width yet. #52 adds a narrow-viewport scenario.
- The move list replays the game from the start; a game that does not start from the standard position (none are imported today) would show no SAN there, while the finding itself still works from its `fenBefore`.

**Links:** [#24](https://github.com/Gergo019/blindspot-chess/issues/24), [PR #64](https://github.com/Gergo019/blindspot-chess/pull/64), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [#51](https://github.com/Gergo019/blindspot-chess/issues/51), [#52](https://github.com/Gergo019/blindspot-chess/issues/52), [chess.js](https://github.com/jhlywa/chess.js)

## 2026-11-20: Read-only findings and patterns API (#51 / PR #63)

**Goal:** Everything the findings screen (#24) needs, as a read-only JSON API under `/api`, with no N+1 queries, errors without internals, and the security items of #60 that belong to the API.

**Changes:**
- **Endpoints** (in the analysis context, `analysis/api`):
  - `GET /api/patterns`: the blind-spot report. For every motif: `gamesWithFinding` among the last 20 eligible games, `sampleSize`, and `pattern` (at least 3 games). Every motif is listed, also with 0, and the sample size is always given.
  - `GET /api/findings?motif=&page=&size=`: newest game first; `size` 1 to 50 (default 20), `page` from 0; optional `motif`.
  - `GET /api/findings/{id}`: `fenBefore`, `played` (UCI and SAN), `best` (UCI; `san` null), `evidenceLineUci` (continues after the played move), `facts`, `classification`, `detectorVersion`, the engine (version, depth, threads, hash), the game (Lichess id and link, date, colour, result, opponent, ratings, opening), and `explanation`, **only for a TEMPLATE explanation that PASSED** (via `ExplanationRepository.findShowable`), otherwise null.
  - `GET /api/games/{id}/moves`: every half-move with ply, move number, side, played move, best move UCI and classification, plus the game's analysis status.
- **Read side:**
  - `FindingReadService`, `PatternReportService` and `GameMovesReadService` are `@Transactional(readOnly = true)` and map to records (`FindingResponses`); the controllers only validate parameters and call them.
  - `PatternRule` (window 20, threshold 3) is the one place for the rule that was only in the README so far.
  - `CurrentPlayer` (account context) resolves the player: the `demo` user with the demo profile, otherwise `LICHESS_USERNAME`.
- **Queries** (all take a user id):
  - `MistakeFindingRepository.findPageForUser` / `findPageForUserAndMotif` / `findForUser` fetch-join the move and the game;
  - `countGamesByMotif` counts `distinct` games per motif in one grouped query;
  - `GameRepository.findEligibleForReport` (RAPID and DONE, newest first) and `findForUser`.
- **Errors:**
  - `common/api/ApiExceptionHandler` (extends `ResponseEntityExceptionHandler`) answers in RFC 9457 problem details. A type mismatch gives 400 "Invalid value for 'motif'. Allowed: …"; a violated constraint gives 400 "size must be less than or equal to 50"; anything unexpected is logged with its stack trace and answered with a generic 500.
  - `NotFoundException` gives 404 for an unknown id and for another player's id alike.
  - `application.yml`: `server.error.include-stacktrace: never`, `include-message: never`, `include-exception: false`, `include-binding-errors: never`.
- **OpenAPI:** `springdoc-openapi-starter-webmvc-api` **3.2.0** serves `/api/docs` (JSON only, no Swagger UI).
- **CI:** the Compose job's proxy check now expects the backend's problem detail (`"instance":"/api/proxy-check"`) instead of Spring's old error body (`"path"`).
- README "Read API" section, CHANGELOG; #60's two API items are marked done.

**Decisions:**
- **Moves are UCI plus the FEN they are played from; SAN only where stored** (decided with Gergo): the API gives the played move's stored SAN, and `best.san` is null. Notation is presentation, derived in the frontend with chess.js in #24, which #24 needs anyway to step through evidence lines and which drills will need for move legality. **The analysis service owns the facts; notation is derived for display.** Rejected:
  - storing a best-move SAN (contract change, V5, regenerated golden files) for display alone;
  - a JVM chess library.
  chess.js's licence and release age are checked in #24.
- **The move list is its own endpoint**, `GET /api/games/{id}/moves`, not part of the finding detail: the detail stays small; the list is per game and serves the future Games screen too, and the client caches it once for several findings of the same game. **Its controller lives in the analysis context**, because classifications are analysis results. A controller in the game context would make game depend on analysis while analysis already depends on game.
- **Eligible games** are the player's games with speed RAPID and analysis DONE, newest first, the 20 newest. Every imported game is finished and standard (the importer skips the rest), so those are the remaining conditions. FAILED, PENDING and RUNNING games are neither counted nor part of the sample.
- **No configured player means empty, not an error:** the report has sample size 0 and the list is empty, so the screen can say "no games yet". A detail or move list for any id is then 404.
- **Another player's id is a plain 404**, so the API does not reveal which ids exist; this keeps the behaviour right when sign-up adds users.
- **springdoc fits the dependency policy:** Apache-2.0, released 2026-10-24 (27 days old), built against Spring Boot 4.1.2 (the version used here; checked in its POM on Maven Central). The API module only: Swagger UI's inline scripts would be blocked by the frontend's CSP (#62), and the JSON is enough for tooling.
- **Pages are not Spring's `Page`** but a `PageResponse` record (`items`, `page`, `size`, `totalItems`, `totalPages`), because `PageImpl`'s JSON is not a stable contract.

**Verification:**
- `mvn verify` in Docker (repository mounted, so `AnalysisEndToEndIT` can build the analysis image): **77 unit tests and 64 integration tests green**. New: `PatternRuleTest` and `ReadApiIT` (38 tests over real HTTP and PostgreSQL):
  - **report:** 2 games are not a pattern (sample size still shown); 3 are; two findings in one game count once; 7 eligible games give a sample of 7; with 21 eligible games only the 20 newest count (a finding in the 21st is ignored); BLITZ, PENDING and FAILED games and another player's games are ignored; every motif is listed; no player data gives an empty report;
  - **list:** newest first with paging and only the player's findings; motif filter; summary fields; `size=51`, `size=0`, `page=-1` are 400 naming the parameter; `motif=FORK`, `page=one`, `size=1e9` are 400 "Invalid value", and the motif error lists the allowed values;
  - **N+1:** a page with 1 finding and a page with 11 findings cost the same number of statements (Hibernate statistics), at most 3: user lookup, page, count. **Checked that the test can fail:** without `join fetch`, the 11-finding page took 24 statements instead of 4, and the test failed.
  - **detail:** all fields; an LLM explanation that passed and a TEMPLATE that failed both give `explanation: null`; a TEMPLATE that passed is shown; unknown and foreign ids are 404; a non-numeric id is 400; corrupt facts give a **generic 500 without the parser's message**;
  - **moves:** classifications in ply order; an unanalysed game gives `PENDING` and no moves; unknown and foreign games are 404;
  - **boundaries:** POST/PUT/PATCH/DELETE on every endpoint give 405; a cross-origin preflight and a cross-origin GET get no `Access-Control-Allow-*` headers; an unknown `/api` path is a 404 problem detail with `instance`; `/api/docs` lists the four paths, each with GET only.
  - Every error response is checked to be `application/problem+json` with no `trace`, `exception` or `message` and no stack-trace text.
- **Demo stack through nginx** (http://localhost:8081, demo data analysed):
  - `/api/patterns`: `HANGING_PIECE` in **5 of 20** games, `pattern: true`; `ALLOWED_KNIGHT_FORK` 0 of 20.
  - `/api/findings?size=2`: newest first, 5 in total, with Lichess links such as `https://lichess.org/008pkspi/black`.
  - `/api/findings/1`: Rb6 (ply 36) with `fenBefore`, best `c6d4`, a 6-move evidence line, Stockfish 19 at depth 16 with 1 thread and 64 MB, and `explanation: null`.
  - `/api/games/8/moves`: 39 moves, ply 36 BLUNDER.
  - `/api/docs`: OpenAPI 3.1.0 with the four paths; `POST /api/findings` gives 405.
- CI on PR #63, green on the first run: Backend 2m30s (with the 38 new integration tests), Analysis service 2m48s, Frontend 22 s, Docker Compose stack 1m26s (the proxy check now matches the backend's problem detail).

**Open points / risks:**
- The report reads up to 20 game ids per request, then runs one grouped count. Existing indexes cover both (V1, checked): `games_account_played_at_idx` on `games (account_id, played_at DESC)`, the unique `(game_id, ply)` on `move_evaluations`, and the unique `(move_evaluation_id, motif)` on `mistake_findings`. Revisit only with many users.
- `CurrentPlayer` looks the user up on every request (one indexed query); it goes away with sign-up.
- `facts` are typed for HANGING_PIECE; a new fact type (#34) extends `Facts` together with its renderer in the frontend (ADR 0007).

**Links:** [#51](https://github.com/Gergo019/blindspot-chess/issues/51), [PR #63](https://github.com/Gergo019/blindspot-chess/pull/63), [#24](https://github.com/Gergo019/blindspot-chess/issues/24), [#60](https://github.com/Gergo019/blindspot-chess/issues/60), [springdoc-openapi](https://springdoc.org/)

## 2026-11-20: Local-only ports, least-privilege CI, pinned actions, SECURITY.md (PR #62)

**Goal:** Basic security hygiene before the first API (#51): nothing of the local stack is reachable from the network, CI has only the rights it needs and runs exactly the action code that was reviewed, there is a private way to report problems, and the web app sends tested security headers.

**Changes:**
- `docker-compose.yml`: db, backend and frontend publish on `127.0.0.1` only. **The analysis service publishes no port**; the backend reaches it at `http://analysis-service:8000` on the Compose network. `ANALYSIS_SERVICE_PORT` is removed from `.env.example`. A header comment says the stack is for local use and to change `POSTGRES_PASSWORD` before any deployment.
- **README:** the stack is for local use; change `POSTGRES_PASSWORD` before any deployment. The analysis service's health is read with `docker compose exec`. Running the backend from the IDE now needs the analysis service started with `-p 127.0.0.1:8000:8000`, as documented. The `docker run -p` lines in `analysis-service/README.md` and `tools/demo-data/README.md` are now bound to `127.0.0.1` too.
- **CI** (`.github/workflows/ci.yml`):
  - top-level `permissions: contents: read`;
  - every action pinned by full commit SHA with its version as a comment: `actions/checkout` v7.0.1, `actions/setup-java` v6.2.0, `actions/setup-node` v7.1.0 (no other actions are used; there is no setup-python);
  - the Compose job checks the analysis service through `docker compose exec` and its health status;
  - the Compose job checks that no port is bound to `0.0.0.0` or `[::]` and that the analysis service publishes none;
  - the Compose job checks the security headers on the running frontend, including that `Server` carries no nginx version.
- **`SECURITY.md`:** report privately through GitHub's private vulnerability reporting, **which was off for the repository and is now enabled**. Also: scope, out of scope, supported versions, and that the project is a local-use portfolio app without authentication yet.
- **nginx security headers** (`frontend/nginx/security-headers.conf`, included at server level and in every location that sets its own headers):
  - `Content-Security-Policy`: `default-src 'self'`; the inline theme script allowed by its SHA-256 hash; `style-src 'self'`; `img-src 'self' data:`; `font-src 'self'`; `connect-src 'self'`; `object-src 'none'`; `base-uri 'self'`; `form-action 'self'`; `frame-ancestors 'none'`;
  - `X-Content-Type-Options: nosniff` and `Referrer-Policy: same-origin` (both already in #50, now in the snippet);
  - `X-Frame-Options: DENY`, `Permissions-Policy`, and `server_tokens off`.
- **Test** `frontend/src/security.test.ts` (8 tests, node environment):
  - every inline script in `index.html` is allowed by its hash, and there is no `'unsafe-inline'` or `'unsafe-eval'`;
  - the required directives are present;
  - `nosniff`, `DENY` and `same-origin` are set;
  - the snippet is included at server level and in **every location that has its own `add_header`**;
  - `server_tokens off` is set.
- `frontend/src/test/setup.ts` skips the DOM cleanup in node-environment tests.
- Issue [#60](https://github.com/Gergo019/blindspot-chess/issues/60) "Security for the web app": the headers are listed as done, with the open items (same-origin `/api` without CORS and no stack traces in errors, both in #51; Spring Security when sign-up arrives).
- CHANGELOG.

**Decisions:**
- **What #50 already shipped:** `X-Content-Type-Options` and `Referrer-Policy`, repeated by hand in two locations, with no test. CSP, `frame-ancestors`, `X-Frame-Options` and hiding the version were missing. All headers now come from one snippet, and the nginx inheritance trap (a location with its own `add_header` drops all inherited ones) is covered by a test instead of by care.
- **The CSP hash is checked against `index.html`, not hard-coded twice.** Vite copies the inline script unchanged into `dist/index.html` (checked: identical bytes, same hash `sha256-cAFnl6AY…`), so the test hashes the source file. Changing the script without updating the hash fails CI.
- **No `'unsafe-inline'` for styles:** React and react-chessboard set inline styles through the CSSOM, which CSP does not block. Checked in Chrome: zero violations (see Verification).
- **Pinned to release SHAs at least two weeks old.** `setup-java`'s `v6` tag points to v6.3.0 (2026-11-14), so v6.2.0 (2026-11-04) is pinned instead; checkout's `v7` is v7.0.1 and setup-node's `v7` is v7.1.0. Each comment names the exact release tag.
- **Dependabot keeps updating SHA-pinned actions.** GitHub's docs say nothing about SHA pins or comments, so this was checked in dependabot-core:
  - `github_actions/update_checker.rb`: for a ref that looks like a commit SHA, it proposes the commit of the newest release;
  - `file_updater/workflow_updater/version_commenter.rb`: it finds the old version from the most specific version tag of the old SHA and replaces it in the trailing comment.
  So the comment must be the exact tag (`# v7.0.1`), as used here. The `github-actions` entry in `dependabot.yml` is unchanged; the first monthly run will confirm it.
- **Private vulnerability reporting was enabled** (a repository setting, `PUT /repos/…/private-vulnerability-reporting`). Without it, the reporting route in `SECURITY.md` would not exist.

**Verification:**
- Frontend in the Node 26 container: lint and type check clean; 5 test files, 64 tests passed (8 new).
- Full stack locally:
  - `docker compose ps`: `127.0.0.1:5432`, `127.0.0.1:8080`, `127.0.0.1:8081`; the analysis service shows only `8000/tcp`, unpublished, and `curl localhost:8000` from the host fails.
  - `docker compose exec` health: Stockfish 19, depth 16, 1 thread, 64 MB.
  - The headers are present on `/`, on hashed assets and on proxied `/api` responses; `Server: nginx` carries no version.
- **Headless Chrome against the running stack:** with "light" stored, the page comes up light (the hashed inline script ran under the CSP), with 32 pieces and Inter loaded; **0 `securitypolicyviolation` events** and no console messages.
- CI on PR #62, green on the first run (after merging `main`: the PR at first conflicted with #59 in CHANGELOG and devlog, and GitHub runs no `pull_request` checks on a conflicting PR): Frontend 23 s, Backend 1m36s, Analysis service 2m19s, Docker Compose stack 1m18s. The Compose job printed `backend 127.0.0.1:8080->8080/tcp`, `db 127.0.0.1:5432->5432/tcp`, `frontend 127.0.0.1:8081->8080/tcp` and `analysis-service 8000/tcp` (unpublished), read the analysis service's health through `docker compose exec`, and passed the header checks.
- **Follow-up from #59:** no `@dependabot recreate` was needed. Dependabot closed #58 by itself once the TypeScript rule was on `main` and opened **#61**, the same npm group without TypeScript 7 (8 updates, typescript-eslint 8.72.1 → 8.73.0, TypeScript stays at 6.0.3). All four CI jobs on #61 are green.

**Open points / risks:**
- A developer who called `localhost:8000` directly against the Compose stack now has to use `docker compose exec` or run the service on its own (documented).
- The first Dependabot `github-actions` run after this PR shows whether SHA updates arrive as expected.
- Testcontainers still maps random host ports on all interfaces during backend tests; that is a test-time, short-lived exposure and out of scope here.

**Links:** [#60](https://github.com/Gergo019/blindspot-chess/issues/60), [PR #62](https://github.com/Gergo019/blindspot-chess/pull/62), [SECURITY.md](../SECURITY.md), [dependabot-core version commenter](https://github.com/dependabot/dependabot-core/blob/main/github_actions/lib/dependabot/github_actions/file_updater/workflow_updater/version_commenter.rb)

## 2026-11-20: Hold TypeScript 7 updates, GPL-3.0-or-later for the analysis service (PR #59)

**Goal:** Two follow-ups from #50 before #51: unblock Dependabot's grouped npm PR (#58), and settle the licence question raised there (python-chess is GPL and imported by the analysis service).

**Changes:**
- `.github/dependabot.yml` (npm, `/frontend`): ignore `typescript` major updates, with the reason and "remove when typescript-eslint supports TypeScript 7".
- `analysis-service/LICENSE`: the GPL version 3 text from gnu.org (SHA-256 `3972dc97…`). It is identical, apart from whitespace, to the `COPYING.txt` that ships with Stockfish in the image.
- Licence notes: a "Licence" section in `analysis-service/README.md`, the root README's licence section split by directory, `THIRD_PARTY_NOTICES.md` (intro and the python-chess row), and an **amendment section in ADR 0002**. No other ADR was edited.
- Docs fix on the side: in `analysis-service/README.md` the "needs a Stockfish binary, set `STOCKFISH_PATH`" paragraph had ended up after "Golden files" (#33). It is back under "Run locally without Docker", where it belongs.
- CHANGELOG.
- Deleted the remote branch `feat/50-frontend-scaffold`, which a push after #54's merge had re-created (fully merged, approved).

**Decisions:**
- **Why #58 failed:** Dependabot grouped `typescript` 6.0.3 → 7.0.2 with `typescript-eslint` 8.72.1 → 8.73.0. typescript-eslint 8.73.0 still declares `typescript: ">=4.8.4 <6.1.0"` (npm registry), so `npm ci` stops with ERESOLVE ("While resolving: typescript-eslint@8.73.0, Found: typescript@7.0.2"). Ignoring only TypeScript's *major* updates keeps 6.0.x patches and every other update flowing. The alternative, `--legacy-peer-deps`, was rejected: it would hide the incompatibility and break type-aware linting.
- **The analysis service is GPL-3.0-or-later; everything else stays MIT.** python-chess 1.11.2 declares `License: GPL-3.0+` (classifier "GPLv3 or later") and is imported into the service's code, so the service is a work based on it. The backend and the frontend only call it over HTTP and contain none of its code, so they stay MIT, the same separation that already covers Stockfish. Details are in the ADR 0002 amendment.
- **"or later":** the request said "GPL-3.0". The SPDX identifier `GPL-3.0` is deprecated because it leaves the version question open. I chose `GPL-3.0-or-later` to match python-chess's own terms. `GPL-3.0-only` would also be compatible; switching is a one-line change in the README and notices (the LICENSE text is the same).
- **Rewriting on an MIT chess library was rejected:** python-chess's PGN parsing, move generation and UCI handling are what the service is built on.

**Verification:**
- #58's failing job log: `npm error ERESOLVE could not resolve … While resolving: typescript-eslint@8.73.0 … Found: typescript@7.0.2`.
- `dependabot.yml` parses; the npm entry has the new ignore rule.
- GPL text: `diff -w` against Stockfish's `COPYING.txt` from the analysis-service image shows no difference.
- CI on PR #59, green on the first run: Frontend 22 s, Backend 1m50s, Analysis service 1m54s, Docker Compose stack 1m15s.
- After merge: `@dependabot recreate` on #58 (or closing it for a fresh Dependabot PR). Its result is reported on #58 and recorded in the next devlog entry, since it can only happen once this PR is on `main`.

**Open points / risks:**
- When typescript-eslint supports TypeScript 7, remove the ignore rule and upgrade TypeScript (and check the `tsconfig` options).
- ADR 0007's "the project's own code stays MIT" now reads as "the frontend stays MIT"; per the instruction, ADR 0007 was not edited, and the ADR 0002 amendment is the record.

**Links:** [#58](https://github.com/Gergo019/blindspot-chess/pull/58), [PR #59](https://github.com/Gergo019/blindspot-chess/pull/59), [ADR 0002](decisions/0002-python-analysis-service.md#amendment-2026-11-20-licence-of-the-analysis-service), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)

## 2026-11-20: Frontend scaffold, theme and app shell (#50 / PR #54)

**Goal:** The foundation of the web app (ADR 0007): a strict React + TypeScript build with lint, tests and CI, the dark and light theme with tested contrast, the app shell with a working board, and an nginx container in the Compose stack. No API calls and no findings yet (#51, #24).

**Changes:**
- `frontend/`: Vite 8, React 19.3, TypeScript 6.0 (strict, plus `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes`), ESLint 10 with typescript-eslint's strict type-checked rules and the React hooks rules, Prettier, Vitest 5 + Testing Library + jsdom. Exact versions in `package.json`, `package-lock.json` committed. Node pinned to **26.13.1** in `.nvmrc` and `"engines": ">=26.13.1 <27"`.
- **Theme:** every colour is a CSS custom property in `src/theme/theme.css`, one block per theme, switched by `data-theme` on `<html>`. Dark is the default; the choice is stored in `localStorage` (`blindspot.theme`). An inline script in `index.html` applies it before the first paint. Every storage access is in try/catch, including touching `localStorage` itself, which throws in some browsers with site data blocked. Inter is self-hosted from `@fontsource-variable/inter`, so there are no requests to font CDNs.
- **Contrast test** (`src/theme/contrast.test.ts`, 40 checks): it parses `theme.css` and checks text, muted and disabled text on all three backgrounds (4.5:1), coordinates on both squares (4.5:1), the focus ring on all backgrounds (3:1), and the highlight halo on both squares plus the meaning colours on the halo (3:1), in both themes. It also checks that both themes define the same tokens and that the agreed meaning colours are unchanged.
- **Highlight style** (`src/theme/highlight.ts`): an orange or blue ring between two dark halo rings, never a fill. A test pins that shape; ADR 0007 now records why.
- **App shell:** a header with the name and mark, and navigation Findings / Games / Drills, with Drills disabled. The board column (max 760 px, about two thirds) and the side panel stack below 900 px. The theme toggle has an accessible name ("Switch to light theme"). react-chessboard 5.12.1 shows the starting position, read-only, with coordinates inside the edge squares and square colours taken from the tokens. The legend ("Your move", "Evidence line") and the keyboard hint sit under the board. The panel shows an empty state ("No findings yet" / "No games yet") instead of fake data.
- **Serving:** `frontend/Dockerfile` has a Node 26 build stage and an nginx-unprivileged 1.30 runtime (uid 101, port 8080), both pinned by digest. `nginx/default.conf.template` provides `/healthz`, a single-page-app fallback, long caching for hashed assets, `no-cache` for `index.html`, and `nosniff`. `/api/` is proxied to `${BACKEND_ORIGIN}`, resolved per request through Docker's DNS, so nginx starts without the backend.
- `docker-compose.yml`: a `frontend` service on `${FRONTEND_PORT:-8081}` with a healthcheck (busybox `wget` on `/healthz`). `FRONTEND_PORT` added to `.env.example`.
- **CI:** a new job **"Frontend (lint + test + build)"** (setup-node from `.nvmrc`, `npm ci`, lint, Prettier check, type check, tests, build). The Compose job now also waits for the frontend's `/healthz`, checks that `/` serves the app, checks that `/api/proxy-check` through nginx gives the backend's own answer, and checks that Compose reports the frontend healthy.
- **Dependabot:** `npm` in `/frontend` (weekly, grouped like the others), `/frontend` added to the docker entry, and Node major updates ignored (LTS upgrades are done by hand, like Java and Python).
- `THIRD_PARTY_NOTICES.md`: react-chessboard, the Cburnett pieces (BSD option, author credited), Inter, React, dnd-kit, Stockfish, python-chess, Lichess open database. Copyright lines were copied from the packages' licence files.
- README (web app URL, screenshot, licence pointer), `frontend/README.md`, ADR 0007 (contrast results), CHANGELOG.

**Decisions:**
- **Node 26, not 24.** The official release schedule (`nodejs/Release`, `schedule.json`) puts Node 26 "Lithium" in Active LTS since 2026-10-28; Node 24 entered maintenance on 2026-10-20. **26.13.1 (2026-11-10) is newer than the two-week age the project otherwise waits for**, but it is a security release (`"security": true` in nodejs.org's `index.json`); the previous one, 26.13.0, is not patched. All npm packages are the newest versions released before 2026-11-06.
- **TypeScript 6.0.3, not 7.0.** typescript-eslint 8.72 supports TypeScript `>=4.8.4 <6.1.0`, so TypeScript 7 would break type-aware linting. Revisit when typescript-eslint supports 7.
- **Highlights as rings, not the colours changed.** As a plain fill, orange and blue reach only 1.02 to 1.87:1 on the squares (blue on the light theme's light square: 3.41). Changing the meaning colours would break ADR 0007; a dark halo ring around the colour ring carries the contrast instead (4.20 to 14.34:1). The full table is below.
- **Disabled text adjusted, not exempted.** WCAG exempts disabled controls, but the disabled "Drills" link should still be readable. The first `--text-disabled` reached only 4.13 to 4.42:1 on some backgrounds; it was nudged to `#848ea0` (dark) and `#646d79` (light), and the test treats it like other text.
- **Port 8081, not 3000.** 3000 is a common default (Grafana uses it, and on the development Mac it was taken). 8081 sits next to the backend's 8080; 5173 stays free for `npm run dev`.
- **The proxy check compares with the backend, not with a fixed body.** The same request straight to the backend must give the same status, and the body through nginx must be Spring's JSON naming the path. The first attempt compared whole bodies, which never match because of the timestamp. Before that, a 404 with `{"message":"Not found"}` turned out to come from Grafana on port 3000, which is what showed the port clash.
- **The backend's name is resolved per request** (`resolver 127.0.0.11`, `resolver_timeout 2s`), because a fixed `proxy_pass http://backend:8080` makes nginx refuse to start whenever the backend is not resolvable. Outside Compose, `/api` answers 502 after 2 s instead.
- **Navigation without a router yet.** Findings and Games switch the panel's empty state; routes come with real screens (#24).

**Contrast results** (WCAG ratio; needed: 4.5 for text and coordinates, 3 for graphics):

| Pair | Dark | Light |
|---|---|---|
| text on bg / surface / raised | 15.17 / 14.05 / 12.52 | 15.13 / 16.22 / 14.31 |
| muted text on bg / surface / raised | 7.32 / 6.77 / 6.04 | 5.95 / 6.38 / 5.63 |
| disabled text on bg / surface / raised | 5.59 / 5.18 / 4.61 | 4.89 / 5.24 / 4.62 |
| coordinates on light / dark square | 9.52 / 4.72 | 14.34 / 7.50 |
| focus ring on bg / surface / raised | 7.31 / 6.77 / 6.03 | 4.32 / 4.63 / 4.09 |
| halo on light / dark square | 9.52 / 4.72 | 14.34 / 7.50 |
| orange / blue on halo | 7.69 / 7.70 | 7.69 / 4.20 |
| orange as fill on light / dark square (not used) | 1.24 / 1.63 | 1.87 / 1.02 |
| blue as fill on light / dark square (not used) | 1.24 / 1.63 | 3.41 / 1.79 |

**Verification:**
- In the Node 26.13.1 container: `npm run lint`, `format:check` and `typecheck` are clean; `npm test` passes 4 files and 56 tests (40 contrast checks, theme storage including throwing and missing storage, the highlight shape, and the shell); `npm run build` gives 297 kB of JS (91 kB gzipped) plus the Inter subsets.
- Image: `/healthz` answers `ok`; `/` serves the app; `/games` falls back to `index.html`; `Cache-Control: no-cache` and `nosniff` are set; it runs as `uid=101(nginx)`; without a backend, `/api` answers 502.
- Full stack locally: frontend healthy; `/api/proxy-check` through nginx and straight to the backend both give Spring's 404 JSON with `"path":"/api/proxy-check"`.
- Screenshots with headless Chrome against the stack (dark, light, and 420 px wide): the stored theme is applied, 32 pieces are on the board, and the font in use is Inter Variable. Dark and light are in `docs/images/`.
- CI on PR #54, green on the first run: **Frontend (lint + test + build)** 21 s, Backend 1m31s, Analysis service 1m32s, Docker Compose stack 1m29s. In the Compose job the frontend's `/healthz` answered `ok`, and `/api/proxy-check` through nginx returned the backend's own 404 JSON (`"path":"/api/proxy-check"`), with the same status as asking the backend directly.

**Open points / risks:**
- **python-chess is GPL-3.0 and is imported by the analysis service's code**, unlike Stockfish, which runs as a separate program. ADR 0002 treats the analysis service as part of an MIT project. Whether that service must itself be GPL (it is a separate program from the backend and the frontend) needs a decision; it is listed accurately in `THIRD_PARTY_NOTICES.md` meanwhile.
- No Content-Security-Policy yet. The inline theme script would need a hash; add it with the findings screen.
- The halo is dark in both themes, which reads well on the board but looks heavy on the light panel; revisit when real highlights appear in #24.
- The required status check "Frontend (lint + test + build)" has to be added to branch protection by hand.

**Links:** [#50](https://github.com/Gergo019/blindspot-chess/issues/50), [PR #54](https://github.com/Gergo019/blindspot-chess/pull/54), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md), [Node release schedule](https://github.com/nodejs/Release)

## 2026-11-16: ADR 0007, frontend decisions, and UI before Phase 2 (#49 / PR #53)

**Goal:** Settle the frontend's board component, licences, layout and theme before any frontend code, and record the new order of work.

**Changes:**
- [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md): react-chessboard (MIT) instead of Chessground (GPL-3.0); the Cburnett piece set under its BSD option, with attribution; chess.js (BSD-2-Clause); Inter (OFL 1.1), self-hosted; Lichess's principles but not its look; no gamification; the layout of the findings screen; how evidence is drawn; the dark and light theme and the two meaning colours (orange `#F0883E` for "your mistake", blue `#58A6FF` / `#1F6FEB` for evidence).
- README roadmap: Phase 1 ticked (v0.1.0), and a "Next, in this order" list. CHANGELOG.
- Issues: #49 (this ADR), #50 (scaffold and theme), #51 (read-only findings and patterns API, split out of #24), #24 narrowed to the frontend screen with the layout from the ADR, #52 (Playwright).

**Decisions:**
- **UI before Phase 2.** The order is now ADR 0007 → scaffold and theme (#50) → findings and patterns API (#51) → findings screen (#24) → Playwright (#52) → one or two Cucumber scenarios → knight fork (#26). Reasons: the screen is demoable from the data that already exists (the demo's 5 hanging-piece findings), so the pipeline's output can be seen and checked on a board rather than in SQL; and the React frontend becomes visible in the repo. Phase 2's detectors then land in a UI where each new finding can be checked by eye.
- **#24 split.** The backend API (#51) and the screen (#24) are separate PRs: each is reviewable on its own, and the API's query-count test (the N+1 item of #37) does not depend on any frontend.
- **The piece set's licence was checked, not assumed.** react-chessboard's package is MIT but does not name its default pieces. Their SVG paths are the Cburnett set from Wikimedia Commons, which is offered under GFDL (relicensed to CC BY-SA 3.0), BSD or GPL. Using it under BSD keeps the frontend permissive; the attribution goes into `THIRD_PARTY_NOTICES.md` with the scaffold (#50). Alternative rejected: drawing our own pieces now, which is work with no product value at this stage.
- **`EvidenceBoard` draws only today's facts** (piece and square, moved piece, evidence line). New fact types bring their renderer in the same PR (#34); a test keeps "every fact type has a renderer" true.
- **The mockup stays private.** The ADR describes its decisions in words; from now on the implementation is the reference.

**Verification:**
- Versions and licences from the npm registry on 2026-11-16: react-chessboard 5.12.1 (MIT, released 2026-08-16, peer React 19), Chessground 9.2.1 (GPL-3.0-or-later), chess.js 1.4.0 (BSD-2-Clause), `@fontsource-variable/inter` 5.3.0 (OFL-1.1).
- Piece set: the default pawn in react-chessboard 5.12.1 (`dist/index.esm.js`, `wP`, a 45×45 viewBox) has the path of Commons' `Chess_plt45.svg` by Cburnett; the Commons licence template is `{{self|GFDL|migration=relicense|BSD|GPL}}`.
- Docs only; CI runs as usual.

**Open points / risks:**
- The light theme's contrast for the orange and blue highlights on the blue-grey squares is checked in #50; if one falls short, the highlight style changes, not the colours.
- react-chessboard is maintained by one person. The board is wrapped in our own `EvidenceBoard`, so a replacement would touch one component.

**Links:** [#49](https://github.com/Gergo019/blindspot-chess/issues/49), [PR #53](https://github.com/Gergo019/blindspot-chess/pull/53), [ADR 0007](decisions/0007-frontend-board-and-visual-identity.md), [#50](https://github.com/Gergo019/blindspot-chess/issues/50), [#51](https://github.com/Gergo019/blindspot-chess/issues/51), [#24](https://github.com/Gergo019/blindspot-chess/issues/24), [#52](https://github.com/Gergo019/blindspot-chess/issues/52), [#26](https://github.com/Gergo019/blindspot-chess/issues/26)

## 2026-11-16: Release v0.1.0 (PR #48)

**Goal:** Close Phase 1 with a tagged release: a fresh clone runs end to end with one command, and the CHANGELOG, README and this log say exactly what v0.1.0 does and does not do.

**What Phase 1 delivered:**
- **Import:** recent finished Lichess rapid games, fetched in the background in bounded batches, stored as PENDING (#5).
- **Analysis:** a FastAPI service with one pinned, checksum-verified Stockfish 19 binary, single-threaded at a fixed depth and hash. `POST /analyze` evaluates every half-move and classifies it by the drop in winning chances (Lichess formula) (#2). The backend analyses PENDING games in a background job, one at a time, and stores evaluations and findings (#4, #22).
- **Hanging-piece detection** with an evidence line and typed facts, now `hanging-0.4` ([ADR 0004](decisions/0004-hanging-piece-detector.md)) (#3, #31).
- **Demo data:** 20 real rapid games from the Lichess open database (2013-01, CC0), loaded by the `demo` profile, so the whole pipeline runs without a Lichess account (#23).
- **Schema:** Flyway V1 to V4. **Tests:** unit and Testcontainers integration tests, an end-to-end test through the real analysis image, and analysis-service tests inside the image. **CI** for all three jobs.

**Hardening after the 2026-11-14 code review (H1 to H4):**
- **#30, failures by kind** ([ADR 0005](decisions/0005-failure-handling-in-background-analysis.md)): a rejected game or an unreadable or unstorable response is handled without losing data; an outage of the analysis service no longer fails games; games are claimed with one conditional update.
- **#31, hanging-piece baseline:** the loss is measured against the engine's best line, through forcing sequences, and an exchange on the moved piece's square is judged as a whole (`hanging-0.3`, `hanging-0.4`).
- **#32, PGN validation:** every malformed or impossible game is a 422, never a 500; a property-based test guards this.
- **#33, reproducibility:** golden files pin the full `/analyze` output, dependencies are locked with hashes, base images pinned by digest, and threads and hash size are stored with every evaluation ([ADR 0002](decisions/0002-python-analysis-service.md)).

**Changes in this PR:**
- `CHANGELOG.md`: everything under Unreleased moved to `[0.1.0] - 2026-11-16`, regrouped as Added / Changed / Fixed (the hardening items that corrected wrong behaviour are under Fixed), an empty Unreleased section above it, and compare links.
- `README.md`: status line for v0.1.0; the analysis-service health row also names threads and hash size.
- `.env.example`: two stale comments fixed. The analysis job takes the *newest* PENDING games (since #30, the comment still said oldest), and evaluations record threads and hash size too (since #33).

**Verification:**
- **Getting started on a fresh clone**, run exactly as written (fresh `git clone` of main at 87295fe into a temp folder, `cp .env.example .env`, `docker compose up --build`, here with `-d`), on an Apple Silicon Mac: images built in about a minute (with the local Docker layer cache; the clone itself was fresh); both `/health` endpoints UP (the analysis service reports Stockfish 19, depth 16, 1 thread, 64 MB). The `demo` profile loaded 20 games as PENDING; all 20 were DONE about 3.5 minutes after they were created (17:43:26 to 17:47:04 UTC), none FAILED.
- The README's findings query returned 5 `hanging-0.4` findings, as documented: 008j6z3b (White, ply 9, Qe2), 008pkspi (Black, ply 36, Rb6), 00ckuzm1 (Black, ply 66, Rc3+), 00jay4x6 (Black, ply 22, Be7), 00lv6mdm (Black, ply 16, Bh3). The first two are the golden-file games of #33.
- All 1,238 stored evaluations record 1 thread and 64 MB (V4). No WARN or ERROR lines in the backend log.
- CI on PR #48 green on the first run: analysis service 2m20s, backend 1m38s, Compose stack 1m26s.

**Known limits:**
- Low-severity review items are collected in [#37](https://github.com/Gergo019/blindspot-chess/issues/37): mate handling in the classifier, `engine_version` width, `BaseEntity` clock, the classification formula not re-checked against lila, an N+1 on the future findings screen, per-account Lichess rate limiting, and the 75-move rule.
- [#41](https://github.com/Gergo019/blindspot-chess/issues/41): a line still forcing at the 8-ply cap is not judged, so some real hung pieces are missed (known case: Qc2).
- No user interface yet; findings are visible only in the database.

**What Phase 2 starts with:**
- [#26](https://github.com/Gergo019/blindspot-chess/issues/26): knight-fork detector (`knight-fork-0.1`, ADR 0006), the second motif.
- [#34](https://github.com/Gergo019/blindspot-chess/issues/34): cause and defence facts for HANGING_PIECE (already attacked, defended, why lost), which typed claims need before any explanation.
- [#35](https://github.com/Gergo019/blindspot-chess/issues/35): decide whether a loose piece lost to a check or double attack is a HANGING_PIECE sub-type or a third motif.

**Links:** [CHANGELOG 0.1.0](../CHANGELOG.md), [PR #48](https://github.com/Gergo019/blindspot-chess/pull/48), release v0.1.0 (tagged on the merge commit after merging)

## 2026-11-16: Golden-file reproducibility test, pinned dependencies, engine threads and hash size (#33 / PR #46)

**Goal:** Make "analysis is reproducible" (product rule 4) checkable instead of assumed. Phase 1 hardening item H4 from the 2026-11-14 code review.

**Changes:**
- **Golden files:** `analysis-service/tests/golden/` holds the full `POST /analyze` output (request and response) for two demo games: `008j6z3b` (user White, 42 plies, a hanging-piece finding at ply 9) and `008pkspi` (user Black, 39 plies, a hanging-piece finding at ply 36). `tests/test_golden.py` compares the live output exactly: engine block first, then ply by ply, then the findings, then the whole response. `tests/golden/regenerate.py` rewrites them only with `--write`; without it, it only reports which files would change and exits 1 if any would.
- **Hashed Python dependencies:** `requirements.in` and `requirements-dev.in` hold the direct dependencies at their existing exact versions; `requirements.txt` and `requirements-dev.txt` are compiled by pip-compile with `--generate-hashes` (the command is in each file's header). The Dockerfile installs both with `--require-hashes`.
- **Base images pinned by digest** in both Dockerfiles: `debian:bookworm-slim`, `python:3.13-slim`, `maven:3.9-eclipse-temurin-25` and `eclipse-temurin:25-jre`, each `tag@sha256:<index digest>`. The digests are those of the multi-platform image index, so the same pin builds on amd64 (CI) and arm64 (Mac).
- **Backend build image back to `maven:3.9-eclipse-temurin-25`** (Dependabot had moved it to `-26`, a non-LTS JDK, in #18), and `.github/dependabot.yml` now ignores every tag change of `maven` (see Decisions).
- **Threads and hash size recorded:** the `/analyze` engine block and `/health` return `threads` and `hashMb`. Flyway `V4__engine_settings.sql` adds `engine_threads` and `engine_hash_mb` to `move_evaluations` (nullable: NULL means "stored before V4, not recorded"; positive if set; both set or both NULL). `EngineRun` in the backend carries them, validates them, and `isComplete()` says whether a stored run records every setting. V1 to V3 are unchanged.
- Docs: ADR 0002 (what reproducibility guarantees and what it does not), CONTRIBUTING (golden-file regeneration needs a devlog entry; dependencies are edited in the `.in` files), analysis-service README, CHANGELOG.

**Decisions:**
- **Exact comparison, not a tolerance.** With a single thread, a fixed hash, `ucinewgame` before every position and a pinned binary, Stockfish is deterministic, so any difference is a real change (engine, settings, detector or dependency). A tolerance would hide exactly the drift the test is for.
- **Golden games from the demo data**, because they are real games already in the repo under CC0, and both have a finding, so the files pin the detector too, not only the evaluations.
- **What the `maven` Dependabot rule does.** From dependabot-core's Docker tag parser (`docker/lib/dependabot/docker/tag.rb`): a tag like `3.9-eclipse-temurin-25` matches its `WORD_WITH_BUILD` pattern (`-words-<number>`), so the whole tag is the "version", words are stripped and it is compared as **3.9.25**; the format `<version>-eclipse-temurin-<build_num>` is kept. A JDK change from `-25` to `-26` is therefore a semver **patch** update (3.9.25 to 3.9.26), which is why ignoring major updates did not stop #18, and a Maven 3.10 with JDK 25 would be a minor update. The rule now ignores major, minor and patch updates of `maven`.
  - It **does** stop Dependabot from changing the tag at all: no JDK change in the suffix, no Maven minor upgrade.
  - It **does not** stop digest updates of the same tag: `maven:3.9-eclipse-temurin-25` is a moving tag, and its new digests (Maven 3.9.x patches, JDK 25.0.x patches, OS fixes) still arrive as explicit PRs. That is intended.
  - It **does not** upgrade Maven or the JDK for us: those are manual changes now, as for the Java LTS and Python versions. And it does not cover other images: `eclipse-temurin` still ignores only major updates, `python` major and minor.
  - The alternative, a `versions` range, was rejected: the "version" Dependabot compares mixes Maven and JDK numbers, so no range expresses "same JDK".
- **pip-tools version.** pip-compile 7.5.3 (the version Dependabot runs) and 7.6.0 fail with the image's pip 26.2.2 (`make_requirement_preparer() missing … 'allow_editables'`). The files were compiled with pip-tools 7.7.0 in a throwaway container. Because 7.7.0 was released the same day, I cross-checked with pip-tools 7.6.0 on pip 25.3 (released 2025-10-25): identical pins and hashes, only the header differs. pip-tools is never installed in the image; it only writes the lock files.
- **Dependabot and the lock files:** Dependabot's pip ecosystem recognises pip-compile output (the header and the `.in` next to it), updates the `.in` pin and recompiles with the options in the header, so `--generate-hashes` is kept. The pip entry in `dependabot.yml` is unchanged.
- **Threads and hash size are nullable**, not backfilled with 1 and 64: the service probably ran with those values, but a default would claim something that cannot be proven per row. `EngineRun` requires both or neither, and so does a check constraint.

**Verification:**
- **arm64 (this Mac, Apple Silicon, Stockfish `linux-arm64-universal`):** the golden files were generated here; afterwards, in a freshly built test image, `regenerate.py` without `--write` reports both files unchanged, and the full analysis-service suite passes: 148 passed in 90 s, including the 3 golden tests (`uname -m`: `aarch64`).
- **amd64:** CI on PR #46 ran the same golden tests on the x86-64 binary: both games match the files generated on arm64 exactly, 148 passed in 75 s. Both lock files installed with `--require-hashes` on the runner. First run green, about 3m20s in all: analysis service 2m06s, backend 1m21s, Compose stack 1m06s.
- Analysis-service image builds with `--require-hashes` for both lock files.
- Backend `mvn verify` in Docker: 76 unit tests and 26 integration tests green, including the new `SchemaIT` tests (threads and hash size stored; a pre-V4 row with NULLs loads with `isComplete() == false`; one without the other is rejected by the database) and `DomainRulesTest` for `EngineRun`.

**Open points / risks:**
- The first monthly Docker run of Dependabot should show digest-update PRs for the pinned tags and no `maven` tag change. If it proposes a tag change, or no digest updates at all, revisit the ignore rule.
- The first weekly pip run should produce a PR with regenerated hashes. If Dependabot's pip-compile (7.5.3) cannot compile with the current pip, the PR fails visibly; recompile by hand then.
- Every intended output change (Stockfish upgrade, other defaults, a new detector version) now has to regenerate the golden files in the same PR, with a devlog entry. That is the point, but it is extra work.
- Golden files cover two games. They catch drift in the engine, the settings, the classifier and the hanging-piece detector, but not every code path.

**Links:** [#33](https://github.com/Gergo019/blindspot-chess/issues/33), [PR #46](https://github.com/Gergo019/blindspot-chess/pull/46), [ADR 0002](decisions/0002-python-analysis-service.md), [#18](https://github.com/Gergo019/blindspot-chess/pull/18), [dependabot-core docker tag.rb](https://github.com/dependabot/dependabot-core/blob/main/docker/lib/dependabot/docker/tag.rb), the code review of 2026-11-14

## 2026-11-16: PGN validation, no 500 from /analyze (#32 / PR #45)

**Goal:** Every malformed or impossible game is a 422 with a clear message, and no input can make `POST /analyze` answer 500. Phase 1 hardening item H3 from the 2026-11-14 code review (A6).

**Changes:**
- `analysis-service/app/pgn.py` rejects with `InvalidGameError` (422):
  - null moves (`--`);
  - a start position that is not `is_valid()`;
  - more than one game in the PGN (trailing plain text is still ignored);
  - a movetext result that contradicts the `Result` header. A small `GameBuilder` subclass keeps the movetext's termination marker, which python-chess otherwise drops when a header exists;
  - moves after checkmate, stalemate, insufficient material or the 75-move rule, with "after the game ended by …". Moves after checkmate and stalemate were already illegal for python-chess, but are now named as such.
- **Fivefold repetition ends the game for analysis:** later moves are dropped, and `ParsedGame.ended_by_fivefold_at` records where.
- Any other exception while parsing becomes an `InvalidGameError` ("The PGN could not be read").
- `app/engine.py`: the analysis loop raises `InvalidGameError` instead of reading a missing best move. `app/main.py` maps that to 422 too.
- Tests:
  - `test_pgn.py`: one test per case, with the review's examples. These cover null moves (`1. e4 -- 2. d4 -- 3. Nf3 e5 1-0`), a FEN without a white king, two games, `*` against `1-0`, a move after mate, after stalemate and after insufficient material, the fivefold case (knight shuffle, analysed to ply 16), the 75-move rule, and an unexpected parser failure.
  - `test_engine_guard.py`: the loop never reads a missing best move. It needs no Stockfish.
  - `test_api.py`: the fivefold and 75-move games through the API.
  - `test_api_fuzz.py`: Hypothesis, pinned `hypothesis==6.168.5`, released 2026-10-05. It sends random text, every truncation of four real games, huge and unclosed comments up to past the 100,000-character limit, and junk headers, and asserts the status is always 200 or 422. It is derandomized so CI is reproducible, and runs the engine at depth 1, because the property is about errors, not analysis.
  - Backend `AnalysisEndToEndIT`: a null-move game through the real image ends FAILED after 1 attempt, nothing is stored, and the log has the 422 and "null move".
- Analysis-service README (the 422 list, fivefold) and CHANGELOG.

**Decisions:**
- **Fivefold repetition: end of game, not a rejection.** I ran the complete new validation, locally and never in CI, over the 2013-01 open database (`tools/demo-data/cache`):

  | Finished games | Games | Fivefold, game ends there | Fivefold, game continues | 75-move position reached |
  |---|---|---|---|---|
  | Rapid, by the demo tool's header rules | 39,080 | 9 | **79** | 0 |
  | All rated standard | 121,332 | 23 | **213** | 0 |

  Real games continue after a fivefold repetition, so rejecting them would mark 0.2% of real rapid games FAILED. They are analysed up to the fivefold position instead: the game is over by the rules there, and the engine has no best move after it.
- **The 75-move rule stays a rejection.** No game in the month reaches such a position, so there is no evidence that real games continue past it. If one ever does, the 422 says so plainly.
- **The whole new validation accepts all 39,080 rapid games;** 79 of them end at the fivefold position. The 26 recorded Lichess and demo games also pass, except the one unfinished game that the importer skips anyway. No real game continues after insufficient material.
- **Trailing text that is not a game** (for example a note after the result) is ignored, but a second game with its own tags or moves is rejected. Requests should be one game each.
- **The reason for a 422 is logged, not stored.** ADR 0005 already settled this: the game is FAILED at once and the service's message appears in the backend's WARN log with the game id. No backend change was needed.

**Verification:**
- Analysis-service tests in the Docker test image: 145 passed in 37 s, the fuzz tests about 15 s of that.
- Backend `mvn verify` in Docker: 75 unit tests and 23 integration tests green, including the new rejection test through the rebuilt image.
- CI on PR #45, first run green, **3m04s** in all. Analysis-service job 1m51s, up from about 1m05s: its 145 tests take 76 s on the runner, against 37 s locally, and the fuzz tests account for most of the increase. Backend job 1m29s: 75 unit tests and 23 integration tests, `AnalysisEndToEndIT` (3 tests) 36.2 s. Compose stack 1m08s.

**Open points / risks:**
- The fuzz test runs a fixed, derandomized sample (60 examples per strategy) so CI stays reproducible. It is a guard rail, not an exhaustive search.
- A fivefold game's moves after the repetition get no evaluations, so they can never produce a finding. That is correct by the rules, but the stored game has fewer evaluations than half-moves.

**Links:** [#32](https://github.com/Gergo019/blindspot-chess/issues/32), [PR #45](https://github.com/Gergo019/blindspot-chess/pull/45), [ADR 0005](decisions/0005-failure-handling-in-background-analysis.md), the code review of 2026-11-14 (A6)

## 2026-11-16: Exchange on the square summed over all captures, hanging-0.4 (#31 follow-up / PR #44)

**Goal:** Close the known gap left by PR #43. The exchange on the square stopped at the first recapture, so Nxd5 exd5 Qxd5 (the knight bought two pawns, a net 1) was still reported as a loss of 2.

**Changes:**
- `hanging_piece.py`: when M is a capture and the opponent's first PV move recaptures on M's square, every capture on that square inside the played window is summed from the user's side. The window is rule 3's window, computed from the played line alone, because the best line plays no part in this case. The finding needs a net loss of at least 2. The loss is that net loss, and the evidence line is the played window. A window that ends unfinished or in mate gives no finding. Version `hanging-0.4`.
- Tests:
  - Nxd5 exd5 Qxd5 with pawns on d5 (net 1): no finding.
  - Nxd5 exd5 with no retake: knight, loss 2.
  - Nxd5 exd5 Rxd5 Rxd5: net loss 6.
  - A line that stops right after a retake on the square: not judged.
  - The existing exchange cases still pass, and `hanging-0.4` is expected in `test_api.py`, `test_findings_engine.py` and `AnalysisEndToEndIT`.
- ADR 0004: rule 2 text, version table (`hanging-0.4`), and the known-gap note on the first recapture removed. Analysis-service README, README, demo notes, CHANGELOG.
- `CONTRIBUTING.md` (Workflow): pull requests are opened as drafts and marked "Ready for review" only with the final report. This PR is the first one opened that way.
- Backlog issue #37: re-detect findings when the detector version changes.

**Decisions:**
- **A new version, not a change to 0.3.** `hanging-0.3` is on main (PRs #42 and #43), and a stored finding must say which rules produced it.
- **The window comes from the played line alone** in this case. The best line would only make the window longer without adding anything to the exchange on the square.
- **An exchange still going at the end of the window is not judged,** the same rule as elsewhere.

**Demo check:** all 20 demo games through `POST /analyze` of the new image. **The table is unchanged:** `008j6z3b` (knight d4, 2), `008pkspi` (rook b6, 4), `00ckuzm1` (rook c3, 6), `00jay4x6` (bishop b7, 5) and `00lv6mdm` (bishop h3, 3), now with `hanging-0.4`. No other game has a finding. None of the 20 games has a capture that is recaptured on its square with a net loss of 2 or more. The README example (the Nd4 game) is unchanged apart from the version.

**Verification:**
- Analysis-service tests in the Docker test image: 115 passed.
- Backend `mvn verify` in Docker: 75 unit tests and 22 integration tests green, including `AnalysisEndToEndIT` through the rebuilt analysis image (`hanging-0.4`).
- CI on PR #44, first run green, **3m01s** in all. Analysis-service job 1m05s (115 tests in the image). Backend job 1m50s: 75 unit tests and 22 integration tests, `AnalysisEndToEndIT` 54.1 s. Compose stack 1m07s.

**Open points / risks:**
- Material lost elsewhere in a line that starts with a recaptured capture is still not attributed (known gap, ADR 0004).
- Stored findings keep their `detectorVersion` until the games are analysed again (#37).

**Links:** [#31](https://github.com/Gergo019/blindspot-chess/issues/31), [PR #44](https://github.com/Gergo019/blindspot-chess/pull/44), [ADR 0004](decisions/0004-hanging-piece-detector.md), [#37](https://github.com/Gergo019/blindspot-chess/issues/37)

## 2026-11-16: Hanging-piece loss measured against the engine's best line (#31 / PR #42, #43)

**Goal:** `hanging-0.3`. Measure what a move cost compared with the engine's choice, never judge a line in the middle of an exchange, and run the window through checks. Phase 1 hardening item H2 from the 2026-11-14 code review (A2, A7, the window part of A4).

**Changes:**
- `analysis-service/app/detectors/hanging_piece.py`, rules as in ADR 0004:
  - **Baseline.** The detector takes the engine's best line (the PV of the position before M, starting with the best move) as a new argument. It compares that line with the played line (M and the PV after M), both from the position before M, over the same window. `materialLost` = balance at the end of the best line minus balance at the end of the played line.
  - **Window.** At least 4 plies; extended while the last ply of either line was forcing (a capture, a check, or the reply to a check); cap 8. A window that still ends on a forcing ply (PV ran out, or cap) means no finding.
  - **Exchange on the square** (rule 2): if M is a capture and the opponent's first PV move recaptures on M's square, only that exchange is judged. It fires if value(moved piece) - value(piece M captured) is at least 2, with the moved piece as `piece`, the difference as `materialLost`, and the recapture as the evidence line.
  - **Played-line guard** (rule 4): otherwise, the played line itself must end at least 2 below the balance right after M.
  - **Evidence:** the played window without M.
  - Version `hanging-0.3`.
- `app/engine.py` passes the position-before PV (`before.pv`, already kept, 8 plies) to the detector. No change to the search or its settings.
- Tests (`test_hanging_piece.py`):
  - new `TestBaseline` (Qxf3 with the engine lines, loss 4; the same with a hand line, loss 3; a loss shared by the best line is not blamed);
  - `TestWindow` reworked: mid-exchange and A7 cases give no finding, the check and its reply are one unit, the 008pkspi best line is not cut at the reply, the cap, an equal-length extension, and Qc2 as a known miss;
  - new `TestGuards` (a quiet move followed by an even trade; demo game 001c7wqq, a queen trade);
  - new `TestExchangeOnTheSquare` (a knight takes a defended pawn: knight, loss 2; rook for knight: 2; demo game 00hjmrjd, an even trade: no finding; later losses elsewhere in the line are not counted);
  - every case now passes a best line.
- `test_findings_engine.py`: Qxf3 fires with the real engine, Qc2 does not; games from a FEN start position.
- `test_api.py` and the backend's `AnalysisEndToEndIT` expect `hanging-0.3`.
- ADR 0004: rules, the reasoning for the baseline, version table, known misses; open question (a) closed. Analysis-service README, README (demo: 5 games), `tools/demo-data/README.md`, CHANGELOG.
- Issues: #41 (follow-up: a longer window for forcing lines; Qc2), and #26 notes that its N10 belongs to HANGING_PIECE.

**Decisions:**
- **Best line as the baseline, equal windows.** v0.2 compared with the balance before M. It missed a piece lost inside an exchange: Qxf3 (instead of gxf3) leaves the balance the same after Qxf3 Qxd4. It also blamed moves for pieces lost in every line. The engine already searches the position before M, so its PV is free. Equal windows keep either line from getting extra plies to win material back. Rejected: the value of the first captured piece (open question (a)), which ignores what is won back.
- **Replies to checks are forcing too.** This came from the demo check. In `008pkspi` the best line Nd4 Qxe6 Nxe2+ Kh1 Bxe6 recaptures the queen after the reply Kh1. A capture-or-check rule cut it at Kh1, measured the best line 7 points down, and lost a real finding. A check and its reply are one unit.
- **No finding when a window ends on a forcing ply** (review A7). The test `test_cut_after_four_plies_the_same_exchange_looks_level` asserted that a line cut after four plies of an exchange should be judged "level". It is replaced by tests that such lines are not judged at all; the A7 line (Ke2 with only Nxb5) fired with loss 3 in v0.2 and no longer does.
- **Exchange on the square, and a played-line guard, both from the demo check.** The best-line baseline mixes "missed a win" with "hung a piece":
  - In `001c7wqq` the user traded queens (Qxd8+ Bxd8) instead of winning a rook (Qxa8), and v0.3 without a rule for it reported "queen hanging on d8, lost 6". When the opponent recaptures on the square the user's move captured on, only that exchange is judged: queen for queen is 0, no finding.
  - A plain "no finding on a recapture" guard was tried first and merged with PR #42. It also dropped the most common hung piece of all, a piece taking a defended pawn, so it was replaced in review by judging the exchange on the square (PR #43, pushed after #42 was merged).
  - A quiet move followed by an even trade, with a best line that wins something, would fire the same way. The played-line guard stops it.

  `materialLost` stays the loss against the best line, so it can include a missed gain (008pkspi: rook for knight, while the best line ends a pawn up: 4).
- **`00hjmrjd` no longer fires**, on purpose. There Nxd5 exd5 is an even knight-for-bishop trade (0 on the square), and Black's material is lost later, when Nxc5 takes the c5 bishop. Reporting "knight lost on d5" (v0.2) was wrong about the piece; the later loss is a documented known miss. An alternative was considered that measures the played line from before M after a recapture. It would have kept this finding, with the same wrong facts. It was rejected after checking the position: the first reading of it, mine, wrongly took d5 for a pawn.
- **Qc2 is a known miss, not a fixture that fires.** With the real engine lines, both windows are still forcing at the cap: the played line ends on the check Ne1+, the best line on the reply Bc8 to Qb8+. Making it fire needs a longer window and more PV plies, a change measured on real games first (#41).
- **Rule 2 is unchanged:** a double attack that starts with a check (A4, the motif part) stays out; that is #35.

**Demo check** (all 20 demo games through `POST /analyze` of the new image, against the same games through main's image):

| Game (ply, `demo` plays) | `hanging-0.2` | `hanging-0.3` | Why |
|---|---|---|---|
| `008j6z3b` (9, W) | knight d4, 3 | knight d4, 2 | the best line keeps less than the static baseline |
| `008pkspi` (36, B) | rook b6, 2 | rook b6, 4 | the best line ends a pawn up; window runs through the check reply |
| `00ckuzm1` (66, B) | rook c3, 5 | rook c3, 6 | longer window (7 plies) |
| `00hjmrjd` (20, B) | knight d5, 3 | none | exchange on the square: knight for bishop, 0 |
| `00jay4x6` (22, B) | bishop b7, 5 | bishop b7, 5 | same |
| `00lv6mdm` (16, B) | bishop h3, 3 | bishop h3, 3 | same |
| `00mq9lvs` (47, W) | bishop f4, 2 | none | the best line loses the a4 pawn too: the move costs 1 |

No new finding appears in the other 13 games. **5 distinct games** keep a finding, above the pattern threshold of 3, so the demo selection is not re-run (`tools/demo-data/README.md` says so). The selection itself was made with `hanging-0.2`.

**Verification:**
- Analysis-service tests in the Docker test image: 112 passed (engine tests included).
- Each new rule is pinned: with no rule for recaptures on the square, 2 tests fail; with the played-line guard removed, 1 test fails; without check replies as forcing, 2 tests fail. (Checked with the first version of the recapture rule; the exchange-on-the-square tests then pin the replacement.)
- Backend `mvn verify` in Docker: 75 unit tests and 22 integration tests green, including `AnalysisEndToEndIT` through the rebuilt analysis image (the knight game still gives `e5d4 ...`, now `hanging-0.3`).
- CI on PR #42, first run green, **2m59s** in all. Analysis-service job 1m08s (109 tests in the image). Backend job 1m47s: 75 unit tests and 22 integration tests, `AnalysisEndToEndIT` 55.1 s. Compose stack 1m06s.

**Open points / risks:**
- **Known misses:** forcing lines longer than 8 plies (Qc2, #41), and material lost later in a line the user started with a capture that was recaptured (00hjmrjd).
- **The exchange on the square stops at the recapture:** Nxd5 exd5 Qxd5 (knight for two pawns, a net 1) would still be reported as 2. No demo game has such a case.
- **The golden files of #33** will be taken with `hanging-0.3`; any later detector change regenerates them on purpose.
- **Stored demo findings** in an existing database keep `hanging-0.2` until the games are analysed again. A fresh `docker compose down -v` gives `hanging-0.3`.

**Links:** [#31](https://github.com/Gergo019/blindspot-chess/issues/31), [PR #42](https://github.com/Gergo019/blindspot-chess/pull/42), [PR #43](https://github.com/Gergo019/blindspot-chess/pull/43) (exchange on the square), [ADR 0004](decisions/0004-hanging-piece-detector.md), [#41](https://github.com/Gergo019/blindspot-chess/issues/41), the code review of 2026-11-14 (A2, A4, A7)

## 2026-11-16: Transient analysis-service failures no longer fail games (#30 / PR #38, #39)

**Goal:** A short outage of the analysis service must not fail games for good. Only a game the service rejects is FAILED at once. The same PR claims games atomically, analyses the newest games first, and makes only template explanations showable. This is the first Phase 1 hardening item from the 2026-11-14 code review (A1, A8, A9), to be done before `v0.1.0`.

**Changes:**
- `AnalysisFailedException.Kind`: `REJECTED`, `UNAVAILABLE`, `TIMEOUT`, `INVALID_RESPONSE`. `AnalysisClient` decides the kind from the exception type and the status code, never from a message:
  - 422 is `REJECTED`; every other error status is `UNAVAILABLE`;
  - for an I/O error, a read timeout (`HttpTimeoutException`, but not its subclass `HttpConnectTimeoutException`) is `TIMEOUT`, and anything else (connection refused, host not found, connect timeout, connection reset) is `UNAVAILABLE`;
  - a 2xx with no body or an unreadable body is `INVALID_RESPONSE`, and so is readable content the backend cannot store (decided in `AnalysisService`, see below).
- `Game`:
  - `releaseAnalysis()`: RUNNING -> PENDING, the attempt given back;
  - `retryOrFailAnalysis()` (for a timeout or an invalid response): PENDING while attempts remain, otherwise FAILED. It shares the rule with `recoverStuckAnalysis()`.
- `GameRepository.claimForAnalysis(id, now)`: a conditional JPQL update, PENDING -> RUNNING with attempts + 1, the start time and `updated_at`. It returns whether exactly one row changed. `findByAnalysisStatusOrderByPlayedAtDesc` replaces the ascending query.
- `AnalysisService.analyzeGame` claims through the query and returns an `Outcome`: `DONE`, `FAILED`, `RETRY`, `INVALID_RESPONSE_RETRY`, `INVALID_RESPONSE_FAILED`, `SERVICE_UNAVAILABLE` or `NOT_CLAIMED`. It acts on the kind and logs the kind every time: an invalid response at ERROR, the rest at WARN. Storing first turns the response into entities in memory, then saves and flushes everything in one transaction; anything the backend or the database rejects becomes `INVALID_RESPONSE` and rolls back.
- `AnalysisJob`:
  - newest PENDING games first;
  - stops the run at the first `SERVICE_UNAVAILABLE` or invalid response (with several workers, games not yet started are skipped);
  - `nextDelay()` is the interval, or the back-off while the service is unavailable;
  - `RunResult` gains `failed`, `retried` and `serviceUnavailable`.
- `AnalysisJobScheduler`: a `SchedulingConfigurer` trigger instead of `@Scheduled(fixedDelay)`. Each run starts `job.nextDelay()` after the previous one ended, and the first run starts after `initial-delay`.
- `Explanation.isShowable()` and `ExplanationRepository.findShowable`: `TEMPLATE` and `PASSED`.
- `docker-compose.yml`: a healthcheck on the analysis service (`/health` must report `engine: UP`; the image has Python but no curl), and the backend `depends_on` it being healthy.
- [ADR 0005](decisions/0005-failure-handling-in-background-analysis.md) "Failure handling in background analysis"; ADR 0003 gains the showable rule. README (architecture notes) and CHANGELOG.
- Tests:
  - New `AnalysisFailureHandlingIT` (PostgreSQL, the real HTTP client, a stub analysis service on a fixed port).
  - New `AnalysisJobSchedulerTest`.
  - `AnalysisClientTest` gains classification tests, including the real client against a closed port, an unresolvable `.invalid` host and a server that does not answer.
  - `AnalysisServiceTest` and `AnalysisJobTest` cover each outcome, the stopping, the back-off sequence and newest-first.
  - `DomainRulesTest` gains the new lifecycle methods and the showable rule; `SchemaIT` checks `findShowable` on PostgreSQL.

**Decisions:**
- **Failure kinds and what they do:**

  | Kind | Cause | Game | Attempt |
  |---|---|---|---|
  | `REJECTED` | 422 | FAILED at once, reason logged | counted |
  | `UNAVAILABLE` | connection refused, connect timeout, DNS failure, 5xx, other error statuses | PENDING | given back |
  | `TIMEOUT` | read timeout | PENDING, FAILED on the 2nd | counted |
  | `INVALID_RESPONSE` | 2xx without a readable body, or content that cannot be stored | PENDING, FAILED on the 2nd; logged at ERROR; the run stops, no back-off | counted |

  An outage of any length therefore never fails a game. A timeout may be the game's own fault (pathological length), so it counts against the existing limit of 2. Rejected alternative: a separate retry counter for outages, which would still fail games during a long outage.
- **Two kinds beyond the three in the task.** `INVALID_RESPONSE`, a 2xx the backend cannot read, was first FAILED at once. In review it was changed to behave like `TIMEOUT`: back to PENDING, counted, FAILED after the second, and logged at ERROR with the game id. It most likely means a contract mismatch between backend and service, which would hit every game, so failing at once would fail a whole run. A second review change gave a readable response that cannot be stored (an unknown classification or motif, values the domain rules or the database reject) the same handling, with nothing partial stored. Invalid responses now also stop the run, like an unavailable service, but without the back-off and with the attempt counted, so one mismatch costs one game an attempt instead of a whole batch. Other storing errors (for example, the database being down) still mark the game FAILED. Error statuses other than 422 and 5xx (400, 404, ...) count as `UNAVAILABLE`, because they come from a wrong URL or a contract mismatch and would fail every game.
- **Back-off:** twice the interval, doubling after each further unavailable run, capped at 10 minutes and never below the interval. It resets when a game ends DONE or FAILED, because the service answered (a 422 shows the service is up too). A run with only timeouts leaves it unchanged. The cap is a constant (`AnalysisJob.MAX_BACKOFF`), not a setting, because nobody needs to tune it yet. The schedule follows the back-off exactly through a trigger. Rejected alternative: keeping the fixed delay and skipping runs, which only rounds to multiples of the interval.
- **The claim is a query, not an entity method.** `Game.startAnalysis` checks the status in memory, so two workers that both loaded the game as PENDING under READ COMMITTED could both commit RUNNING. The `UPDATE ... WHERE analysis_status = 'PENDING'` is re-checked by PostgreSQL on the locked row, and the second worker changes nothing. `Game.startAnalysis` keeps the same transition for in-memory use (and the manual retry from FAILED); both are documented to stay in step. Rejected alternatives: `@Version` (a retry path, and the losing worker still logs a failure) and `SKIP LOCKED` (a lock held across the HTTP call, or released before it).
- **A game that cannot be claimed is `NOT_CLAIMED`, not an exception.** Before, `startAnalysis` threw `IllegalStateException` for a non-PENDING game, and the job logged it as "skipped". Now the losing worker sends nothing and logs at info level. A game that does not exist is also `NOT_CLAIMED`.
- **Newest first:** the pattern report reads a player's last 20 games, so they matter most after an import. Batches stay bounded (`ANALYSIS_BATCH_SIZE`).

**Verification:**
- `mvn verify` in Docker: 75 unit tests and 22 integration tests, all green (after the review changes; 67 and 19 before them). `AnalysisFailureHandlingIT` has 11 tests:
  - **An outage:** connection refused for one run, then 503 for the next, then working. All three games end DONE with `analysis_attempts` = 1, each failing run stops after one game, and the back-off goes 60 s, 120 s, then back to 30 s.
  - **Newest first** on PostgreSQL.
  - **A real read timeout twice** (1 s timeout): PENDING with 1 attempt, then FAILED with 2.
  - **An unreadable 2xx body** (`{"engine": [`) twice: PENDING with 1 attempt, then FAILED with 2, and nothing stored.
  - **An unknown motif** in an otherwise valid response: the run stops after the newest game, which is PENDING with 1 attempt. The next game is untouched (0 attempts), no evaluations or findings are stored, and there is no back-off.
  - **Two moves with ply 3**, accepted in memory and rejected by PostgreSQL's `move_evaluations_game_ply_uq` on the flush: the whole store rolls back (0 evaluations), then FAILED on the second attempt.
  - **A 422** is FAILED at once with 1 attempt.
  - **No transaction is active during the HTTP call.** An interceptor on every application `RestClient` records `TransactionSynchronizationManager.isActualTransactionActive()` on the calling thread. The test also checks that the same probe does see a transaction inside one.
  - **A FAILED game** (with a start time far beyond the stuck timeout) stays FAILED, with the same attempt count and start time, through three job runs, three recovery passes and a direct `analyzeGame`. The service never receives it.
  - **Two concurrent claims:** both workers first read the game as PENDING in their own open transaction, then claim it. Exactly one wins, and the game ends RUNNING with 1 attempt.
  - **An unclaimed game** is not sent to the service.
- **The transaction test fails when it should.** With `@Transactional` added to `AnalysisService.analyzeGame` as a check, `noTransactionIsActiveDuringTheHttpCall` failed; the annotation was removed again.
- **Full stack:** with the `demo` profile and a fresh build, the backend started only after the analysis service was healthy. After 3 games were DONE, I stopped the analysis service (`docker compose stop analysis-service`):
  - The game being analysed went back to PENDING with 0 attempts. The runs at 11:04:34, 11:05:34 and 11:07:34 each stopped after one game and logged "next run in PT1M", "PT2M", "PT4M". The cause was first a dropped connection, then "host not found" once the container was gone.
  - The 17 remaining games stayed PENDING with 0 attempts.
  - After `docker compose start analysis-service`, the run at 11:11:34 (4 min after the last) analysed 10 games, and the next one, 30 s after it ended, the last 7. All 20 games were DONE with `analysis_attempts` = 1, with the same 7 findings on the same plies as in #23.

- CI on PR #38, first run green, **2m51s** in all. Backend job 1m32s: 67 unit tests; `AnalysisFailureHandlingIT` 4.7 s, `AnalysisEndToEndIT` 43.1 s, `SchemaIT` 13.3 s, `LichessImportIT` 2.2 s, `DemoDataIT` 2.0 s. Analysis-service job 1m10s; Compose stack 1m15s, now including the wait for the healthcheck.

- **Follow-up PR #39** (unreadable responses retried once), before the second review change: CI green on the first run, **2m56s** in all. Backend job 1m45s: 69 unit tests and 20 integration tests, `AnalysisFailureHandlingIT` 9 tests in 5.5 s. Analysis-service job 1m01s; Compose stack 1m07s.

**Open points / risks:**
- **Newest first can starve old games** if imports outpaced analysis for a long time. It is bounded today: the importer fetches at most the newest 20 games per account and run, and one game takes seconds.
- A late store after recovery (a game recovered from RUNNING while its original call is still running) is still unhandled. It needs a read timeout longer than `stuck-after`, which the startup check prevents. Listed in the review backlog (#37).
- `TIMEOUT` cannot tell a slow game from an overloaded service. If timeouts cluster across games, the read timeout or the number of workers is wrong; the log shows the kind each time.
- **ADR numbering:** this PR takes ADR 0005, so the knight-fork ADR (#26) will be 0006.

**Links:** [#30](https://github.com/Gergo019/blindspot-chess/issues/30), [PR #38](https://github.com/Gergo019/blindspot-chess/pull/38), [PR #39](https://github.com/Gergo019/blindspot-chess/pull/39) (follow-up: invalid responses), [ADR 0005](decisions/0005-failure-handling-in-background-analysis.md), the code review of 2026-11-14 (A1, A8, A9)

## 2026-11-14: Seeded demo data from the Lichess open database (#23 / PR #29)

**Goal:** A demo that works without live Lichess imports and shows the pipeline on real games: `cp .env.example .env && docker compose up --build` gives a reviewer analysed games with findings, with no Lichess account.

**Changes:**
- `tools/demo-data/select_demo_games.py`, `requirements.txt` (`chess==1.11.2`), `README.md` (source URL, checksum, CC0, selection rules, exact steps, the result) and `selection-2013-01.json` (the run's report). The downloaded file lives in the git-ignored `tools/demo-data/cache/`.
- `backend/src/main/resources/demo/games.ndjson`: the 20 selected games in the Lichess export format.
- `backend/.../demo/DemoDataLoader.java`: with the `demo` profile and no user `demo`, it creates the user and a Lichess account `demo`, then imports the file through `LichessImportService.importGames`. That is the importer's own mapping, skip rules and storing, so the games are PENDING and the normal `AnalysisJob` analyses them. It runs in one transaction, and fails startup if any demo game is not importable.
- `LichessImportService.importGames(accountId, games)` (public; `importRecentGames` now uses it) and `LichessNdjson.parse` (shared with `LichessClient`).
- `application-demo.yml`: switches the live Lichess import off.
- `docker-compose.yml`: `SPRING_PROFILES_ACTIVE` passed to the backend. `.env.example`: `SPRING_PROFILES_ACTIVE=demo` with a comment.
- `DemoDataIT` (demo profile, PostgreSQL): 20 games for `demo`, PENDING, rapid, no duplicate ids, both colours, opponents are placeholders; loading again adds nothing; the Lichess import job does not exist in the profile.
- `README.md` (status, Getting started, roadmap), `CHANGELOG.md`.
- PR #28 entry: clarified that startup recovery uses the stuck timeout (below).

**Decisions:**
- **Month 2013-01** (`lichess_db_standard_rated_2013-01.pgn.zst`, 17.8 MB, SHA-256 `aa40b367…3fd1635`, matching Lichess's `sha256sums.txt`). It is small, and the earliest months are as real as any. Downloaded once locally; CI never touches the database.
- **Rapid by time control,** `480 ≤ initial + 40 × increment < 1500` seconds, Lichess's definition. The 2013 `Event` tags only know Bullet, Blitz and Classical, so 5+5 games say "Classical" there. Finished = result 1-0/0-1/½-½ and termination `Normal` or `Time forfeit`. 20 to 300 half-moves.
- **Deterministic selection:**
  - candidates sorted by Lichess game id;
  - the user's colour alternates White/Black along that order;
  - games analysed in order by our own analysis-service image (depth 16);
  - the first 7 games with a hanging-piece finding on the user's side, and the first 13 with no finding, taken; the run stops when both quotas are full.
  
  Seven, so the pattern threshold (3 distinct games) is met with room to spare; thirteen, so most games show that the detector stays quiet. Rejected: random sampling (not reproducible), and analysing both colours of every game (twice the engine time for no gain).
- **Anonymisation:** players become `demo` and `opponent_01`…`opponent_20`. The original Lichess game id stays as `id`, and in the `Site` and `GameId` PGN tags, so every game is traceable; `source` names the database month. Ratings, date, time control, opening and termination are kept. Comments and clocks are dropped. Keeping the original id as `id`, rather than a separate field, also makes it the external id that deduplication uses.
- **No special analysis path:** the loader only stores PENDING games through the importer, and `AnalysisJob` does the rest. Rejected: shipping precomputed evaluations, which would bypass the pipeline the demo is meant to show and would go stale with a new engine or detector version.
- **The demo profile switches the live import off.** The demo account is a Lichess account named `demo`, and the job must never ask Lichess for that name's games.
- **`SPRING_PROFILES_ACTIVE=demo` is the default in `.env.example`, not in `docker-compose.yml`.** A fresh clone following the README gets the demo. The CI Compose job, which has no `.env`, keeps the plain profile, and so does anyone who leaves the variable empty.

**Selection run:** 121,332 games in the file; 39,080 passed the header rules; 21 analysed, 7 with a hanging-piece finding and 14 without. 20 selected: 10 games each with `demo` as White and as Black; the findings are 5 as Black, 2 as White. **194 s** for the whole run, 191 s of it engine analysis (3.7 to 14.6 s per game). Per-game table: `tools/demo-data/README.md`.

**Verification:**
- `mvn verify` in Docker: 44 unit tests and 11 integration tests (`DemoDataIT` 2 new), all green.
- Full stack with `SPRING_PROFILES_ACTIVE=demo`, built from scratch:
  - "Demo data: user 'demo' with 20 games"; two analysis runs of 10; all 20 games DONE **247 s** after `docker compose up` (image build included).
  - The stored findings are exactly the 7 from the selection run, on the same plies (9, 36, 66, 20, 22, 16, 47), all `hanging-0.2`.
  - A backend restart logged "user 'demo' exists, nothing loaded", and the game count stayed 20.
- CI on PR #29, first run green, **2m54s** in all. Backend job 1m35s: 44 unit tests; `DemoDataIT` 2.7 s, `LichessImportIT` 2.8 s, `SchemaIT` 14.9 s, `AnalysisEndToEndIT` 53.8 s (includes the analysis image build). Analysis-service job 58s; Compose stack 1m08s.

**Clarification for PR #28 (crash recovery):** startup recovery does not ignore the stuck timeout; it applies the same `stuck-after` rule as every run. The live test in #28 used `ANALYSIS_STUCK_AFTER=30s` (and a 20 s read timeout) and restarted 32 s after the kill, which is why the game was recovered at startup. With the default 30 min, a crashed game is recovered by the first check after 30 minutes.

**Open points / risks:**
- The demo and the findings depend on the engine and the detector. A Stockfish or detector change can move findings; then rerun the tool and update the file, `DemoDataIT.DEMO_GAMES` and the numbers in its README.
- Switching a database that holds the demo to live imports would make the import job ask Lichess for the user `demo`. Use a fresh database (`docker compose down -v`) or keep the demo profile.
- No screen shows the findings yet (#24); the README gives a SQL query.

**Links:** [#23](https://github.com/Gergo019/blindspot-chess/issues/23), [PR #29](https://github.com/Gergo019/blindspot-chess/pull/29), [Lichess open database](https://database.lichess.org/), [tools/demo-data](../tools/demo-data/README.md)

## 2026-11-13: Background analysis of imported games (#22 / PR #28)

**Goal:** Every imported game gets analysed without anyone triggering it: one game at a time, oldest first, recovering games left RUNNING by a crash, and never retrying failures forever.

**Changes:**
- `backend/.../analysis/AnalysisJob.java`: `runOnce()` recovers stuck games, then takes the oldest PENDING games (by `played_at`, at most `batch-size`) and analyses them with `workers` threads (one: the job's own thread, in order). `recoverStuckGames()` handles RUNNING games whose attempt started more than `stuck-after` ago. A game that throws (for example, no longer PENDING) is logged and skipped; the batch goes on.
- `AnalysisJobScheduler.java`: recovery at `ApplicationReadyEvent`, then `runOnce()` every `interval` after the previous run ends. Switched off with `blindspot.analysis.job.enabled=false` (the integration tests do this and call the job directly).
- `AnalysisJobProperties.java`: `ANALYSIS_WORKERS` (1), `ANALYSIS_BATCH_SIZE` (10), `ANALYSIS_INTERVAL` (30s), `ANALYSIS_STUCK_AFTER` (30m), `ANALYSIS_JOB_ENABLED`. Startup fails if `stuck-after` is not longer than the read timeout, or workers or batch size is below 1.
- `Game`: `startAnalysis(Instant)` counts the attempt and records its start; `isAnalysisStuck(now, timeout)`; `recoverStuckAnalysis()` (PENDING while attempts < `MAX_ANALYSIS_ATTEMPTS` = 2, otherwise FAILED). `AnalysisService` reads the time from the `Clock` bean.
- `V3__analysis_attempts.sql`: `analysis_attempts INTEGER NOT NULL DEFAULT 0` and `analysis_started_at TIMESTAMPTZ` on `games`. Games already RUNNING get one attempt, started at `updated_at`. Check constraints: attempts ≥ 0, and RUNNING requires a start time. V1 and V2 untouched.
- `GameRepository.findByAnalysisStatusAndAnalysisStartedAtBefore`.
- `application.yml`: the job settings; `spring.task.scheduling.pool.size: 2`. `docker-compose.yml`, `.env.example`.
- Tests:
  - `AnalysisJobTest` (6): order, batch, the worker cap, one failure not stopping the batch, recovery once then FAILED, settings checks.
  - `DomainRulesTest` (+4) and `AnalysisServiceTest`: attempt and start time.
  - `SchemaIT` (+3): the stuck query on PostgreSQL, and the V3 constraints.
  - `AnalysisEndToEndIT` (+1): import fixture → PENDING → `AnalysisJob.runOnce()` → DONE, with the HANGING_PIECE finding.
- Fixtures:
  - `lichess/knight-game.ndjson`: a hand-written record in the export format, labelled as not recorded.
  - The players of the recorded game in progress are replaced with `tv_white_player` and `tv_black_player`, and their flair is removed.

**Decisions:**
- **Concurrency is capped in the backend, at one game at a time by default.** Reason: Stockfish runs single-threaded on purpose (reproducible results), each `/analyze` call starts its own engine, and the analysis container should not be overloaded. The backend is the analysis service's only caller and already owns the queue (PENDING games), so a cap there is enough today. Rejected for now: a cap inside the analysis service (a semaphore or a 429). It would also protect against other callers, but there are none, and the backend would then need retry logic for refused calls. Revisit if the service gets a second caller or the backend runs as several instances. The single-worker case runs on the job thread, so no thread pool is created.
- **Read timeout stays at 180 s, now from a measurement** (below). At about 165 ms per half-move in the worst observed case, the longest game the service accepts (300 half-moves) takes about 50 s. 180 s leaves a margin of about 3.6× for slower hardware such as CI runners.
- **Stuck = RUNNING longer than `stuck-after` (30 min), checked at startup and on every run,** as specified. A crashed attempt sends the game back to PENDING once (attempt 1), and a second stuck attempt marks it FAILED. Because `stuck-after` must exceed the read timeout, a live call has always timed out (and marked the game FAILED) before recovery could touch it. Rejected: resetting every RUNNING game at startup. That is simpler with one instance, but wrong as soon as two instances share the database.
- **FAILED stays FAILED.** The job only selects PENDING games, and the reason is in the log (`AnalysisService` logs the status code and the service's message). The domain still allows a manual retry from FAILED, but nothing does it automatically.
- **Oldest first by `played_at`,** the game's own date, using the existing `findByAnalysisStatusOrderByPlayedAtAsc`. Rejected: import order (`created_at`). Within one import the two differ only by the batch's internal order.
- **Two scheduler threads.** Spring's default scheduler has one thread, so a ten-game analysis run (about a minute or more) would delay the Lichess import.
- **The end-to-end test calls the job directly** with scheduling switched off, instead of waiting for the schedule. Reason: a deterministic test; the scheduling itself is a single annotation.

**Timing (one real game at depth 16):** the analysis service's runtime image (Stockfish 19, Threads=1, Hash 64 MB, depth 16), on Docker Desktop on an Apple M4 (arm64). The four finished fixture games, each analysed twice:

| Game | Half-moves | Run 1 | Run 2 | ms per half-move |
|---|---|---|---|---|
| `aDN8u0zd` (rapid) | 40 | 6.6 s | 6.6 s | 165 |
| `ZlkPN7gH` (rapid) | 56 | 6.2 s | 7.0 s | 110 to 125 |
| `k8OVq8Y5` (rapid) | 77 | 9.0 s | 9.0 s | 117 |
| `v31fmkvX` (blitz, longest available) | 226 | 26.7 s | 23.6 s | 105 to 118 |

Through the backend in the Compose stack, the same machine gave 6.9 s, 9.2 s and 6.2 s for the first three. Not measured on the CI runner (x86-64, slower per core); the end-to-end test's knight game is too short to tell.

**Verification:**
- `mvn verify` in `maven:3.9-eclipse-temurin-25` with the Docker socket, green on the first run. Surefire: 44 unit tests (10 new). Failsafe: 9 integration tests (`AnalysisEndToEndIT` 2, `SchemaIT` 6, `LichessImportIT` 1). Flyway applied V1 to V3.
- `AnalysisEndToEndIT`, new test: the knight fixture was imported as `knightE2` (White, LOSS, PENDING); one `runOnce()` analysed 1 game, DONE, attempt 1; 6 evaluations; one `HANGING_PIECE` finding on ply 5 with `hanging-0.2`, evidence starting `e5d4`; a second run analysed nothing.
- Manual, full Compose stack against live Lichess (`LICHESS_USERNAME=thibault`, import batch 3, then 6; for the test only: read timeout 20 s, `stuck-after` 30 s):
  - Three games were imported and analysed one after another, oldest first, all DONE.
  - Restarted with batch 6: three more were imported. I killed the backend (`docker kill`) while game 6 was RUNNING, and restarted it 32 s later.
  - At startup: "Game 6 was RUNNING since 16:46:26 (attempt 1); back to PENDING". The run then analysed games 6, 5 and 4 in order, all DONE; game 6 with 2 attempts.
  - Clarification (added in #23): startup recovery does **not** ignore the stuck timeout. It applies the same `stuck-after` rule as every run. The live test only worked quickly because `ANALYSIS_STUCK_AFTER` was shortened to 30 s and the restart came 32 s after the kill. With the default 30 min, a game left RUNNING by a crash is recovered by the first check after 30 min (at startup or on a run), not straight away at startup.
- CI on PR #28, first run green, **3m01s** in all (PR #27: 3m09s). Backend job 1m28s: 44 unit tests; `SchemaIT` 13.4 s, `AnalysisEndToEndIT` 54.0 s for both tests, including the analysis image build (was 49.4 s with one test), `LichessImportIT` 2.8 s. Analysis-service job 1m06s; Compose stack 1m28s.

**Open points / risks:**
- When the backend dies mid-call, the analysis service finishes that game anyway (nothing cancels it). After a fast restart, its engine can overlap for a few seconds with the next call, so the cap is "one per backend", not a hard limit in the service.
- One backend instance is assumed. Two instances could pick the same PENDING game: `startAnalysis` would fail for the second, which is logged and skipped. No locking (`SELECT ... FOR UPDATE SKIP LOCKED`) yet.
- The batch size bounds a run, not the backlog: with 1 worker and about 7 s a game, a run of 10 games takes about 70 s, plus the 30 s pause, which is roughly 360 rapid games an hour. That is plenty for one account's 20-game imports.
- Timing is from one Apple M4. A CI-runner measurement would firm up the 3.6× margin.

**Links:** [#22](https://github.com/Gergo019/blindspot-chess/issues/22), [PR #28](https://github.com/Gergo019/blindspot-chess/pull/28), [#2 devlog on unbounded engines](#2026-11-13-post-analyze-with-pinned-stockfish-2--pr-16)

## 2026-11-13: Lichess import of recent completed rapid games (#5 / PR #27)

**Goal:** Import a user's recent completed rapid games from Lichess in the background, bounded and deduplicated, and store them as PENDING. Analysing them is #22.

**Changes:**
- `backend/.../lichess/`: `LichessClient` and `LichessClientConfig` (RestClient: base URL, `User-Agent`, bearer token only when set, connect 5 s, read 60 s); `LichessGame` (the NDJSON fields used); `LichessGameMapper` (skip rules and mapping, no Spring); `LichessImportService` (`importRecentGames(accountId)`); `LichessImportJob` (`@Scheduled`, every Lichess account, one failure does not stop the others); `LichessAccountSetup` (creates the account named by `LICHESS_USERNAME`); `LichessProperties`; `LichessException`.
- `backend/.../common/SchedulingConfig.java`: `@EnableScheduling` and a `Clock` bean.
- `ChessAccountRepository.findByPlatform`.
- `application.yml`, `docker-compose.yml`, `.env.example`: `LICHESS_USERNAME`, `LICHESS_IMPORT_BATCH_SIZE` (20), `LICHESS_IMPORT_INTERVAL` (1h), `LICHESS_IMPORT_ENABLED`, `LICHESS_USER_AGENT`, `LICHESS_BASE_URL`.
- Tests: `LichessGameMapperTest` (8), `LichessClientTest` (4), `LichessImportServiceTest` (3), `LichessImportIT` (PostgreSQL plus a local HTTP server answering with the recorded export). The other integration tests switch the job off.
- `backend/src/test/resources/lichess/`: the recorded export and a README on how each line was recorded.
- `README.md`, `CHANGELOG.md`.

**Decisions:**
- **Endpoint and format from the current API spec,** not memory: `GET /api/games/user/{username}` with `Accept: application/x-ndjson` (lichess-org/api, `doc/specs/tags/games/api-games-user-username.yaml`, last changed 2026-05-18). Parameters: `max`, `perfType=rapid`, `finished=true`, `ongoing=false`, `pgnInJson=true`, `opening=true`, `clocks=false`, `evals=false`, `sort=dateDesc`. The stored PGN is the full `pgn` field with tags; the analysis service reads it as is.
- **An identifying `User-Agent` on every request.** The documented endpoint answered with Lichess's generic HTML 404 page until a `User-Agent` was sent; a Lichess maintainer gives that as the cause in lichess-org/api#667. Default `blindspot-chess (+https://github.com/Gergo019/blindspot-chess)`, configurable. The client turns an HTML answer into a `LichessException` rather than storing nothing silently.
- **Filters checked again in the backend.** Lichess filters by speed and finished state on its side, but product rule 1 must not depend on a query parameter: the mapper skips the statuses `created`, `started`, `aborted`, `noStart` and `unknownFinish` (no reliable result), any speed but rapid, and any variant but standard (the analysis service handles standard chess only). The status check comes first, so a game in progress is always reported as unfinished.
- **Each run asks for the newest `batchSize` games, with no `since`.** Deduplication by `(account, Lichess game id)` (existing unique constraint, checked before saving) makes re-runs import nothing twice. Rejected: `since=lastSyncedAt`. A game that started before the last sync but finished after it would be missed for good. Cost: each run re-reads up to 20 known games, about a second at the anonymous rate (20 games/s). The batch size is also enforced in the backend, in case the server sends more.
- **The HTTP call runs outside the transaction** that stores the games, as in `AnalysisService`. A Lichess failure stores nothing and leaves `lastSyncedAt` unchanged.
- **Result from `winner`:** no winner on a finished game is a draw; otherwise WIN or LOSS from the user's colour. The user is matched on the Lichess user id (the lower-cased name).
- **`LICHESS_USERNAME` creates a user and a Lichess account at startup.** Not asked for in #5, but without it a running stack has no account to import for until there is sign-up. Empty by default: no account, no requests to Lichess.
- **Local HTTP stub instead of WireMock** in the integration test: the JDK's `com.sun.net.httpserver` serves the recorded file, so no new dependency. The unit test binds `MockRestServiceServer` to the same builder configuration.
- **Test fixtures are real, unedited records** (2026-11-13): three finished rapid games of the public account `thibault`, one of his blitz games, and a rapid game in progress recorded from Lichess TV (another player's game). Lichess's filters would not send the last two; they are mixed in to prove the backend skips them.

**Verification:**
- `mvn verify` in `maven:3.9-eclipse-temurin-25` with the Docker socket: Surefire 34 unit tests (15 new), Failsafe 5 integration tests (`LichessImportIT` 1, `AnalysisEndToEndIT` 1, `SchemaIT` 3), all green.
- `LichessImportIT`: first run received 5, imported 3, skipped `NOT_FINISHED=1` (`IVGlNazQ`) and `NOT_RAPID=1` (`v31fmkvX`); the three stored games are PENDING with the right colours. Second run: 0 imported, `ALREADY_IMPORTED=3`. Both requests carried `max=10&perfType=rapid&finished=true&ongoing=false`, the `User-Agent` and `Accept: application/x-ndjson`.
- Manual smoke test against live Lichess (not part of CI): `docker compose up db backend` with `LICHESS_USERNAME=thibault` and batch size 5. The account was created at startup; 10 s later "5 received, 5 imported, skipped {}"; all five rows PENDING, with colour, result, `600+0` and the opening name.
- CI on PR #27, first run green, **3m09s** in all (#21's last run on `main`: 2m58s). Backend job 1m28s: 34 unit tests; `LichessImportIT` 2.4 s, `SchemaIT` 16.3 s, `AnalysisEndToEndIT` 49.4 s (includes the analysis image build). Analysis-service job 1m05s; Compose stack 1m35s (runs after both).

**Open points / risks:**
- No sign-up or account API yet; one account through `LICHESS_USERNAME`.
- Lichess's rate limit (HTTP 429) is logged as a failure and the account is retried on the next run; there is no back-off beyond the interval.
- Correspondence and classical games are never imported (rapid only, as specified).
- The importer does not check the PGN itself; the analysis service rejects an illegal or unfinished PGN with 422, and the game is then marked FAILED (#22).

**Links:** [#5](https://github.com/Gergo019/blindspot-chess/issues/5), [PR #27](https://github.com/Gergo019/blindspot-chess/pull/27), [Lichess API: export games of a user](https://lichess.org/api#tag/games/GET/api/games/user/{username}), [lichess-org/api#667](https://github.com/lichess-org/api/issues/667)

## 2026-11-13: End-to-end analysis, backend to analysis service (#4 / PR #21)

**Goal:** The backend analyses a stored game through the analysis service and stores the result; a known game is tested end to end (the Phase 1 exit criterion).

**Changes:**
- `backend/.../analysis/AnalyzeApi.java`: records mirroring the `/analyze` JSON (request, response, engine, moves, scores, findings, facts).
- `backend/.../analysis/AnalysisClient.java`, `AnalysisClientConfig.java`, `AnalysisFailedException.java`: RestClient against `blindspot.analysis-service-url`; connect timeout 2 s, read timeout `blindspot.analysis-service-read-timeout` (env `ANALYSIS_SERVICE_READ_TIMEOUT`, default 180 s); any error status, connection failure or timeout becomes `AnalysisFailedException` with the status and the service's message.
- `backend/.../analysis/AnalysisService.java`: `analyzeGame(gameId)` in three steps: short transaction (load, `startAnalysis()`, save); the HTTP call outside any transaction; short transaction (one `MoveEvaluation` per ply with `EngineRun("Stockfish 19", 16)`, one `MistakeFinding` per finding with its facts as JSON, `completeAnalysis()`). Any failure in the call or the store marks the game FAILED in a third transaction and logs the reason.
- `backend/src/main/resources/db/migration/V2__mistake_finding_facts.sql`: `facts JSONB NOT NULL DEFAULT '{}'` on `mistake_findings`; `MistakeFinding.facts` mapped like `Explanation.facts`. V1 untouched.
- `backend/pom.xml`: `spring-boot-starter-restclient`; `maven-failsafe-plugin` for `*IT`.
- Tests: `AnalysisClientTest` (4) and `AnalysisServiceTest` (3) with `MockRestServiceServer`, no Docker; `AnalysisEndToEndIT` (Testcontainers: PostgreSQL and the analysis service built from `../analysis-service/Dockerfile`, runtime target); `SchemaIntegrationTest` renamed to `SchemaIT`.
- `application.yml`, `docker-compose.yml`, `.env.example`: the read-timeout setting. `README.md`, `CHANGELOG.md`.

**Decisions:**
- **HTTP call outside transactions,** between two short ones. Reason: one call can take minutes; holding a database transaction (and a pooled connection) that long is wasteful and risks timeouts. Rejected: `@Transactional` on the whole method.
- **FAILED on any error, in its own transaction,** including errors while storing (for example a classification the backend does not know). Reason: never leave a game RUNNING. The game can be retried from FAILED.
- **A finding for a move that is not the user's MISTAKE or BLUNDER is skipped with a warning,** not stored. The analysis service never sends one; `MistakeFinding` would reject it anyway.
- **Engine version stored as name and version together** (`"Stockfish 19"`), matching the column's example in V1.
- **Facts stored as the JSON the detector reported,** serialised with Spring Boot's Jackson 3 `JsonMapper`, so new fact fields need no migration.
- **`spring-boot-starter-restclient` added.** Reason: in Spring Boot 4 the auto-configured `RestClient.Builder` is its own module; without it the context does not start. Rejected: `RestClient.builder()` by hand (would bypass Boot's JSON configuration).
- **JDK `HttpClient` request factory** for the timeouts (`JdkClientHttpRequestFactory`). Reason: plain Spring Framework API, no extra HTTP library.
- **Evidence-line legality through a second call to the analysis service.** Reason: no maintained Java chess library is published on Maven Central (`chesslib` is on JitPack only; the libraries on Central are small or unmaintained). The test sends the game up to ply 5 plus the evidence line, in UCI, as a PGN; the service rejects any illegal move with 422, and the test asserts that every move comes back in order. The PGN gets a draw result only because the service requires a finished result; it is not a real game.
- **`TARGETARCH` passed as a build argument** when Testcontainers builds the analysis image, from the Docker host's architecture. Reason: only BuildKit sets `TARGETARCH` automatically, and a build through the Docker API (as Testcontainers does) may use the classic builder; without the argument the Dockerfile falls back to the x86-64 Stockfish, which does not run natively on Apple Silicon. Passing it works with either builder. (Not confirmed which builder Testcontainers used locally: it does not log build steps.)

**Verification:**
- Locally with Maven in `maven:3.9-eclipse-temurin-25` (no JDK on the host) and the Docker socket for Testcontainers: `mvn verify` green. Surefire: 19 unit tests (including the 7 new ones). Failsafe: `AnalysisEndToEndIT` 1 and `SchemaIT` 3.
- The end-to-end test stored the knight game (`1. e4 e5 2. Nf3 d6 3. Nd4 exd4 0-1`, user White), ran `analyzeGame`, and found: status DONE; 6 move evaluations, all `Stockfish 19` at depth 16; one `HANGING_PIECE` finding on ply 5 with `hanging-0.2`, `movedPiece` knight, evidence starting `e5d4`; the evidence line accepted move by move by the analysis service.
- Flyway applied V1 and V2 in both integration contexts.
- The first local run failed to start the context (no `RestClient.Builder` bean); fixed by adding the starter. Before that, a field name clash in the test (`analysisService` for both the container and the service) failed compilation.
- CI on PR #21, first run green. Backend job **1m33s** (was 27 to 47 s before this PR): 19 unit tests; `AnalysisEndToEndIT` 46.1 s including the analysis image build on the runner; `SchemaIT` 14.0 s. Analysis-service job 1m09s, Compose stack 1m06s (runs after both). Whole run 2m44s (was 2m11s to 2m28s on recent `main` runs).

**Open points / risks:**
- The backend CI job now builds the analysis image (Stockfish download and pip install) inside `mvn verify`, so it is slower; the Compose job builds the same image again. Caching or sharing the image between jobs would save time.
- Nothing calls `analyzeGame` yet; the background job that picks PENDING games comes with the Lichess import (#5).
- Two games analysed at the same time would each start an engine in the analysis service; no concurrency limit yet (noted in #2).
- `MistakeFinding` still has a constructor without facts (`"{}"`) for existing test data.

**Links:** [#4](https://github.com/Gergo019/blindspot-chess/issues/4), [PR #21](https://github.com/Gergo019/blindspot-chess/pull/21), [ADR 0003](decisions/0003-facts-first-explanations.md), [ADR 0004](decisions/0004-hanging-piece-detector.md)

## 2026-11-13: Hanging-piece detector v0.2 (#3 / PR #20)

**Goal:** Address the open points of v0.1 before merging: mates beyond the window, exchanges cut off by the window, and facts that name the moved piece.

**Changes:**
- `analysis-service/app/detectors/hanging_piece.py`: `DETECTOR_VERSION = "hanging-0.2"`. New input `score_after` (engine score after M, White's view) and `is_mate_against()`; window of 4 plies extended one ply at a time while the last ply was a capture, up to `MAX_WINDOW_PLIES = 8`; finding gains `moved_piece`, `moved_from`, `moved_to`.
- `analysis-service/app/engine.py`: `PV_PLIES = 8` (was 4); passes the score after M to the detector. Search settings unchanged.
- `analysis-service/app/models.py`: `facts` gains `movedPiece`, `movedFrom`, `movedTo`.
- Tests: new pure tests for the mate score (mate on ply 5, a Black user, `is_mate_against` for both colours and non-mate scores), the extended window (an exchange that is level after 4 plies but loses 3 after the captures end; the same exchange with only 4 plies available; the cap, checked by lowering it to 5) and the moved-piece facts (discovered loss: `movedPiece` knight, `piece` queen). Version and fact-set assertions updated to `hanging-0.2`; the engine test's evidence-length bound follows the new window (at most 8).
- Docs: [ADR 0004](decisions/0004-hanging-piece-detector.md) (rules, version history, "Open questions"), `analysis-service/README.md` example, `CHANGELOG.md`.

**Decisions:**
- **Rule 3 unchanged** (net loss of at least 2). Whether to measure net loss or the captured piece's value is open question (a) in ADR 0004, to be reviewed against real-game findings in Phase 2. Whether hung pieces in already-decided positions should count toward the pattern report is open question (b).
- **Mate beyond the window:** a mate score against the user after M blocks the finding, however many moves away. Reason: v0.1 reported a capture followed by a mate on ply 5 as a hanging piece. `mate == 0` after M can only mean the user mated, so it never blocks. Rejected: a longer board-only window (still misses longer mates and costs nothing less).
- **Window extension while captures continue, cap 8.** Reason: an exchange cut at ply 4 can look level although it loses material on ply 5. Rejected: a fixed longer window (would include quiet moves that do not change material and make evidence lines longer than needed).
- **Moved piece in the facts.** Reason: in a discovered loss the piece that moved is not the piece that is lost; typed claims (ADR 0003) need both.

**Verification:**
- 94 tests pass in the Docker `test` image on arm64 and on amd64, including both determinism tests (moves and findings).
- Hand-made positions were checked with python-chess before use. The exchange position first had White's bishop already giving check to the black king on g8 (invalid FEN); the king was moved to h8.
- Real games, identical on amd64 and arm64:

  | Game | v0.1 | v0.2 |
  |---|---|---|
  | `1. e4 e5 2. Nf3 d6 3. Nd4 exd4`, ply 5 (Nd4, BLUNDER, score after -720 cp) | evidence `e5d4 c2c3 d6d5 c3d4`, materialLost 2 | evidence `e5d4 c2c3 d6d5 c3d4 d5e4 d1b3`, **materialLost 3**; movedPiece knight f3→d4 |
  | `1. e4 d5 2. Qg4 Bxg4`, ply 3 (Qg4, BLUNDER, score after -955 cp) | evidence `c8g4 e4e5 b8c6 f1b5`, materialLost 9 | unchanged; movedPiece queen d1→g4 |

  The knight finding changed because ply 4 (`c3xd4`) was a capture, so the window extended: `d5xe4` on ply 5 is another capture, `Qb3` on ply 6 ends it. With the pawn trade finished, the loss is the whole knight. The queen line's ply 4 is quiet, so its window stays at 4. Neither game has a mate score, so the new mate rule did not affect them.
- CI on PR #20 after the v0.2 commits, first run green: 94 passed in the image on the runner (amd64), backend and Compose stack green.

**Open points / risks:**
- Open questions (a) and (b) in ADR 0004.
- The 8-ply cap is not reached by any test line; it is checked by lowering the cap in a test.
- Findings stored with `hanging-0.1` (none yet; nothing is persisted before #4) would need recomputing.

**Links:** [#3](https://github.com/Gergo019/blindspot-chess/issues/3), [PR #20](https://github.com/Gergo019/blindspot-chess/pull/20), [ADR 0004](decisions/0004-hanging-piece-detector.md)

## 2026-11-13: Hanging-piece detector v0.1 (#3 / PR #20)

**Goal:** Detect when a user's move leaves one of their pieces to be won, with an evidence line the player can replay.

**Changes:**
- `analysis-service/app/detectors/hanging_piece.py` (new): the pure detector, `DETECTOR_VERSION = "hanging-0.1"`.
- `analysis-service/app/engine.py`: each analysed position keeps the first 4 plies of the principal variation (`PV_PLIES`); `analyze_game` returns moves and findings and runs the detector on the user's moves only. Search settings unchanged.
- `analysis-service/app/models.py`, `app/main.py`: `POST /analyze` returns `findings` (`ply`, `motif`, `evidenceLineUci`, `detectorVersion`, `facts` with `piece`, `square`, `capturedBy`, `materialLost`); `moves` unchanged.
- Tests: `tests/test_hanging_piece.py` (20 pure tests, hand-written positions and lines), `tests/test_findings_engine.py` (5 engine tests), one API contract test; `tests/conftest.py` gains an `analyze_full` fixture, the existing `analyze` fixture behaves as before.
- Docs: [ADR 0004](decisions/0004-hanging-piece-detector.md), `analysis-service/README.md`, `CHANGELOG.md`.

**Decisions:**
- **Definition** as in ADR 0004: user move classified MISTAKE or BLUNDER; the engine's PV after it starts by capturing a user knight, bishop, rook or queen; net loss of at least 2 points over up to 4 PV plies; no checkmate within those plies. Reason: rules 1 and 2 let the engine judge whether the loss is real (sound sacrifices and refuted captures drop out), rule 3 drops even trades. Rejected: a static "attacked and undefended" check (misses discovered attacks, fires on sacrifices and on pieces that cannot safely be taken).
- **Pure detector, no engine calls.** Reason: every rule is unit-testable with hand-written lines. Rejected: letting the detector query the engine.
- **The material window ends after the user's second reply** (plies: capture, reply, opponent, reply), so the first recapture is always counted.
- **Mate is checked on the board inside the window only** (a checkmate after any window ply). The detector does not look at the engine's mate score, because its inputs are the board, the move, the classification and the PV.
- **Facts name the captured piece**, which in a discovered loss is not the piece that moved.
- **Illegal input raises** (`ValueError`) instead of returning no finding: engine lines are always legal, so an illegal line is a bug to surface.

**Verification:**
- Pure tests: fire for a knight moved onto a pawn-attacked square (3 points), a rook defended once but attacked by a bishop (exchange, 2), a discovered loss (queen for rook, 4) and a Black user; do not fire for an even trade (BxN, bxc6), a BEST sacrifice, GOOD or INACCURACY moves, a hanging pawn, a positional mistake (1. f3), a loose-looking piece the engine does not take, a capture that mates at once (back rank), a capture followed by mate on ply 3, a capture of the opponent's own piece, and an empty PV.
- While writing the mate test, the first hand-made position was wrong (after Qa5 the queen still covered e1, so Rxe1 was not mate); the position was checked with python-chess and replaced with Qa2. The detector was right.
- In the Docker `test` image: 81 passed on arm64 and on amd64, including the existing determinism test.
- Real findings, identical on amd64 and arm64: `1. e4 e5 2. Nf3 d6 3. Nd4 exd4` gives ply 5 (Nd4, BLUNDER), evidence `e5d4 c2c3 d6d5 c3d4`, knight on d4 taken by a pawn, materialLost 2 (White wins a pawn back in the line). `1. e4 d5 2. Qg4 Bxg4` gives ply 3 (Qg4, BLUNDER), evidence `c8g4 e4e5 b8c6 f1b5`, queen on g4 taken by a bishop, materialLost 9.
- CI on PR #20, first run green: 81 passed in the image on the runner (amd64), backend 15 passed, Compose stack healthy.

**Open points / risks:**
- **Net loss counts material won back in the window.** The hung knight above scores exactly 2 because the engine line regains a pawn; a knight lost for two pawns would not fire. Revisit the threshold (or measure the piece's value instead of the net) with real games.
- **The mate rule only sees the 4-ply window.** A capture followed by a mate on ply 5 or later is reported as a hanging piece. Using the engine's score after M (a mate against the user) would catch it, but that is an input the detector does not take yet.
- **Exchange sequences longer than 4 plies** are cut off; the net loss is whatever stands after ply 4.
- **Hopeless positions:** a piece hung when the game is already lost (or still won) is usually classified GOOD, so no finding. Intended by the classification design, but a coach might still want to mention it.
- **Promotions in the window** count against the user like any other material change.

**Links:** [#3](https://github.com/Gergo019/blindspot-chess/issues/3), [PR #20](https://github.com/Gergo019/blindspot-chess/pull/20), [ADR 0004](decisions/0004-hanging-piece-detector.md), [ADR 0003](decisions/0003-facts-first-explanations.md)

## 2026-11-13: Post-merge cleanup (PR #17)

**Goal:** Repair what the dependency merges and the PR #16 conflict resolution left behind, and put the backend on one Java LTS.

**What went wrong:**
- Dependabot opened ten separate PRs (#6 to #15), one per dependency, and they were merged before PR #16. Two of them touched files that #16 also changed (`.github/workflows/ci.yml` and `analysis-service/Dockerfile`).
- Resolving the resulting conflict kept both sides. The analysis-service CI job ran the new Docker-based tests and then the old host steps as well (a second checkout, `setup-python`, `apt-get install stockfish`, `pip install ... httpx`, a health check on the host), so CI also exercised an unpinned Stockfish from Ubuntu. The Dockerfile kept a stray first line `FROM python:3.15-slim`: an unused build stage, harmless at build time but misleading.
- The Java images drifted to non-LTS versions on both sides: `maven:3.9-eclipse-temurin-26` to build and `eclipse-temurin:24-jre` to run, while `pom.xml` and CI compiled for Java 21. CI stayed green, which hid the mismatch.

**Changes:**
- `.github/workflows/ci.yml`: the analysis-service job is only `actions/checkout@v7`, build `--target test`, run. Job name unchanged (required check). Backend job on `java-version: "25"`.
- `analysis-service/Dockerfile`: stray `FROM python:3.15-slim` removed; runtime stays on `python:3.13-slim`.
- Java 25 LTS everywhere: `<java.version>25</java.version>` in `backend/pom.xml`, `maven:3.9-eclipse-temurin-25` (build) and `eclipse-temurin:25-jre` (runtime) in `backend/Dockerfile`, `README.md`, [ADR 0001](decisions/0001-monorepo-and-service-split.md). The 2026-11-12 entry below keeps "Java 21" as history, annotated.
- `.github/dependabot.yml`: one grouped PR per ecosystem (`groups: all: patterns: ["*"]`); for docker, major updates of `eclipse-temurin` and `maven` and minor and major updates of `python` are ignored.
- `CHANGELOG.md` under Unreleased.

**Decisions:**
- **Java 25 LTS** for compile, test, build image and runtime image. Reason: one LTS version end to end; 24 and 26 are non-LTS releases with short support. Rejected: staying on Java 21 (older LTS, and the merged images had already moved past it) and following Dependabot to each new feature release.
- **Java and Python upgrades by hand.** Reason: a base-image upgrade changes the platform the tests ran on and deserves its own PR and devlog entry. Rejected: letting Dependabot propose them (that is how 24, 26 and 3.15 arrived).
- **Grouped Dependabot PRs**, one per ecosystem. Reason: fewer PRs, merged as one unit, and fewer chances for overlapping changes to conflict with feature branches. Rejected: ungrouped PRs.
- **Python stays on 3.13**, the version all analysis-service tests ran on.

**Verification:**
- Locally: the backend image builds with `maven:3.9-eclipse-temurin-25`; it runs on Temurin 25.0.5 LTS; the compiled classes are class file version 69 (Java 25).
- CI on PR #17, first run green. The backend job ran on Temurin 25.0.5: 15 tests, 0 failures, 0 skipped, the same test classes and timings as the last `main` run on Java 21 (`SchemaIntegrationTest` 14.69 s vs 14.94 s). The analysis-service job ran only checkout, image build and pytest in the image. The Compose stack reported Stockfish 19, depth 16, and database UP.
- One difference on Java 25, a warning only: JNA (`jna-5.18.1`, used by Testcontainers to talk to Docker) calls a restricted method (`System::load`) and the JVM suggests `--enable-native-access=ALL-UNNAMED`. The existing warnings (Mockito's dynamic agent, the intended duplicate-key violation in a constraint test) are unchanged.

**Open points / risks:**
- Dependabot reads a Docker tag's leading number as its version. For `maven:3.9-eclipse-temurin-25` that is the Maven version (3.9), not the JDK, so ignoring major updates of `maven` may not stop a JDK change in the tag suffix (the earlier `-21` to `-26` bump changed only the suffix). Watch the next docker PR; if it proposes a new JDK suffix, add an explicit `versions` ignore.
- Review Dependabot PRs before merging when a feature branch touches the same files; rebase the feature branch instead of merging both sides.
- Java 25 warns that restricted native calls (JNA in the tests) will be blocked in a future release. Not urgent; when it matters, pass `--enable-native-access=ALL-UNNAMED` to the test JVM (Surefire `argLine`) or follow a Testcontainers/JNA update.

**Links:** [PR #17](https://github.com/Gergo019/blindspot-chess/pull/17), [PR #16](https://github.com/Gergo019/blindspot-chess/pull/16), Dependabot PRs [#6](https://github.com/Gergo019/blindspot-chess/pull/6) to [#15](https://github.com/Gergo019/blindspot-chess/pull/15)

## 2026-11-13: POST /analyze with pinned Stockfish (#2 / PR #16)

**Goal:** The analysis service evaluates one finished game with a pinned, reproducible Stockfish and classifies every half-move.

**Changes:**
- `analysis-service/app/config.py`: settings from `ENGINE_DEPTH` (16), `ENGINE_THREADS` (1), `ENGINE_HASH_MB` (64), `STOCKFISH_PATH`; 300-ply limit.
- `analysis-service/app/classify.py`: winning chances and classification, pure functions.
- `analysis-service/app/pgn.py`: PGN parsing and the completed-games-only validation (added beside the planned modules so it can be tested without an engine).
- `analysis-service/app/engine.py`: python-chess UCI wrapper, one engine per request, and the per-ply analysis loop.
- `analysis-service/app/models.py`: Pydantic request and response models (camelCase JSON), mirroring the `move_evaluations` table.
- `analysis-service/app/main.py`: `POST /analyze`; `GET /health` now reports engine name, version and depth.
- `analysis-service/Dockerfile`: pinned Stockfish 19 release binary with SHA-256 check (stage `stockfish`), `test` stage with pytest, `runtime` as the default target; `.dockerignore`.
- `analysis-service/tests/`: 55 tests; `requirements-dev.txt`, `pytest.ini`.
- `.github/workflows/ci.yml`: the analysis-service job builds the `test` image and runs pytest in it; the apt Stockfish on the runner is gone. The job name is unchanged because it is a required check on `main`.
- `docker-compose.yml`, `.env.example`: engine settings.
- Docs: `analysis-service/README.md`, `README.md`, `CHANGELOG.md`, [ADR 0002](decisions/0002-python-analysis-service.md).

**Decisions:**
- **Pinned binary:** Stockfish 19 (latest stable, released 2026-09-05), asset `stockfish-linux-x86-64-universal.tar.gz`, SHA-256 `9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f`, verified in the Dockerfile. Since Stockfish 19 the official Linux binaries are "universal" (CPU features detected at runtime); no plain non-AVX x86-64 asset exists any more, and the universal one meets the goal of running on any runner. Rejected: Stockfish 18's separate x86-64 build (an older engine) and the Debian package (version tied to the base image). The arm64 universal binary (SHA-256 `fe26cfd1d9db4c8af3d21e24d9ff34cacb31c1f940085a7583da11796f2bac01`) is pinned as well, only so the image builds natively on Apple Silicon; CI uses x86-64.
- **Reproducible search:** `Threads=1`, `Hash=64` MB, fixed depth 16. Reason: multi-threaded search is not deterministic. Rejected: time-based limits (depend on machine speed).
- **One engine process per request, `ucinewgame` before every position** (clears hash and history). Reason: a position's evaluation must not depend on what was searched before, in this request or an earlier one. Rejected: a pooled engine (would carry its hash between requests). Cost: one engine start per request.
- **Classification by drop in winning chances** with the Lichess formula `2 / (1 + exp(-0.00368208 * cp)) - 1` ([scalachess eval.scala L106-110](https://github.com/lichess-org/scalachess/blob/fbb8f2c75d25b64cb4c9995d867e46a877e1f418/core/src/main/scala/eval.scala#L106-L110)) and thresholds 0.1 / 0.2 / 0.3, inclusive, from the mover's side ([lila Advice.scala L45-58](https://github.com/lichess-org/lila/blob/3e79a4579cb02b83d6fc7fe2e855cf8ff5949e20/modules/tree/src/main/Advice.scala#L45-L58)). Reason: moves in already-won or already-lost positions are not flagged. Rejected: raw centipawn thresholds. Like Lichess's move judgements, centipawns are not capped at ±1000 before the formula.
- **Mate scores count as winning chances ±1.** Lichess handles moves that create or lose a forced mate with separate rules (`MateAdvice`, same file). Rejected for now to keep one rule; differences are small (for example, Lichess calls losing a mate while still +10 an inaccuracy; here it is GOOD).
- **BEST** = the engine's best move was played (takes precedence); **GOOD** = drop below 0.1.
- **Final move:** after checkmate, `scoreAfter` is `{"mate": 0}` = the side to move is mated (the Lichess convention, `Score.mated` in scalachess); after stalemate or any other draw by the rules, `{"cp": 0}`. No search runs on a finished position. Reason: the schema requires a score after every move.
- **Completed games only:** 422 for result `*` or missing, illegal moves, no moves, non-standard variants (Chess960), a result contradicting a checkmate on the board, more than 300 plies, and request bodies over 100,000 characters (Pydantic).
- **Analyse every half-move of both sides.** Reason: detectors need the opponent's reply as evidence.
- **Synchronous, one game per call.** The backend will call it from a background job.
- **Test client:** `httpx2`, which current Starlette requires for `TestClient` (`httpx` is deprecated there).

**Verification:**
- Locally in the `test` image: 55 passed on arm64 and 55 passed on amd64 (emulated). Classification unit tests (formula, inclusive thresholds, mate handling, BEST vs GOOD, won and lost positions); PGN tests; engine tests (hung queen is BLUNDER, Fool's mate ends with mate 0 and `g4` is BLUNDER, Loyd's stalemate ends with cp 0, determinism: same game twice gives identical output); API tests (422 for `*`, an illegal PGN, a 301-ply game and an unknown colour; 503 without engine; response contract; health).
- UCI traffic logged in the image: `setoption name Hash value 64`, then `ucinewgame`, `isready`, `position`, `go depth 16` for every position. `Threads` is not sent because python-chess skips options equal to the engine default (1).
- The Blackburne Shilling game analysed with the x86-64 and the arm64 binary gave byte-identical JSON.
- **Worked example, 1. f3** (Stockfish 19, depth 16, Threads 1, Hash 64 MB; identical on amd64 and arm64):

  | | Score (White's view) | Winning chances (White's view) |
  |---|---|---|
  | Before 1. f3 (best move e2e4) | +39 cp | +0.071677 |
  | After 1. f3 | -71 cp | -0.129974 |

  Drop for the mover (White): 0.071677 - (-0.129974) = **0.201652**, at least 0.2 and below 0.3, so **MISTAKE**. Computed the way lila's `CpAdvice` does it ([Advice.scala L51-58](https://github.com/lichess-org/lila/blob/3e79a4579cb02b83d6fc7fe2e855cf8ff5949e20/modules/tree/src/main/Advice.scala#L51-L58)): the previous position's eval against this position's eval, both from White's view, with `delta = current - prev` negated when the mover is White (`info.color.fold(-d, d)`). lila's `Info` is the position after the move and `color = prevPly.turn` is the mover ([Info.scala L7-14](https://github.com/lichess-org/lila/blob/3e79a4579cb02b83d6fc7fe2e855cf8ff5949e20/modules/tree/src/main/Info.scala#L7-L14)). An independent re-implementation of that expression gave the same delta and the same judgement. Sensitivity: with -70 cp after the move the drop would be 0.199841 (INACCURACY).
- Runtime image smoke test: `/health` reports Stockfish 19, depth 16; `POST /analyze` returns the contract; an unfinished game returns 422.
- CI on PR #16, first run green: the runner's image build verified the x86-64 checksum (`/tmp/stockfish.tar.gz: OK`); `Analysis service (install + smoke test)` ran 55 passed in the image; `Backend (build + tests)` passed; `Docker Compose stack` started and `/health` reported Stockfish 19, depth 16.

**Open points / risks:**
- Not yet measured: time per position at depth 16, single-threaded. The whole test suite, including nine engine analyses of short games, runs in about 12 s in the image; a long game will take much longer. Fine for a background job; the backend client needs a generous timeout.
- Concurrent requests each start an engine process; there is no limit on concurrency yet. Worth a cap when the backend job runs in parallel.
- The mate rule differs slightly from Lichess's `MateAdvice` (see Decisions).
- 1. f3 is classified MISTAKE, but only just (worked example below): one centipawn less loss (-70 instead of -71) would make it an INACCURACY. Moves near a threshold can change class with a different engine version, depth or hash size. Thresholds stay as they are; worth reviewing with real games. Lichess's own analysis may label the same move differently because its server analysis uses its own engine settings.
- Upgrading Stockfish changes evaluations; stored rows keep their engine version.

**Links:** [#2](https://github.com/Gergo019/blindspot-chess/issues/2), [PR #16](https://github.com/Gergo019/blindspot-chess/pull/16), [ADR 0002](decisions/0002-python-analysis-service.md)

## 2026-11-12: Project foundation (PR #1)

**Goal:** Lay the foundations for a chess coach that finds one recurring mistake in a player's own games, drills it, and tests whether the lesson transfers.

**Changes:**
- Pivot from the earlier idea, an achievement and trophy tracker, to a chess coach. The project was renamed from OneMore% to BlindSpot; the GitHub repository `onemore-percent` was renamed to `blindspot-chess`.
- Monorepo: `backend/` (Java 21 at the time, Java 25 since the post-merge cleanup; Spring Boot 4.1), `analysis-service/` (Python, FastAPI, python-chess, Stockfish), `frontend/` (placeholder for Phase 3), `docker-compose.yml` with PostgreSQL 17.
- Backend skeleton with `GET /health` reporting database status.
- Flyway migration `backend/src/main/resources/db/migration/V1__initial_schema.sql`: users, chess accounts, games, move evaluations, mistake findings, explanations, drills, drill attempts.
- Domain entities with their rules (analysis lifecycle, evidence-backed findings, explanation verification, own-game and transfer drills with SM-2 scheduling) and repositories.
- Analysis service stub with `GET /health`.
- CI (`.github/workflows/ci.yml`): backend build and tests, analysis-service smoke test, full Docker Compose stack; Dependabot; PR and issue templates; `CONTRIBUTING.md`; `CHANGELOG.md`.
- Decision records `docs/decisions/0001` to `0003`.

**Decisions:**
- **The coaching loop:** import completed games → engine analysis → detect motifs → pattern report → drills on the player's own positions → transfer test on unseen puzzles with the same motif. Reason: replaying your own mistakes already exists elsewhere; the transfer test checks whether the pattern was learned, not whether one move was memorised. Rejected: a generic puzzle trainer.
- **v1 scope:** Lichess rapid games only, two motifs that code detects reliably (allowing a knight fork, leaving a piece hanging), no opening analysis. Reason: a narrow loop that works end to end beats broad, shallow coverage. Rejected: multiple platforms and time controls from the start.
- **Product rules** (in `CONTRIBUTING.md`): completed games only; every coaching claim has board evidence the player can play through; only verified explanations are shown; analysis is reproducible (engine version and depth are recorded).
- **Explanations from validated typed claims** ([ADR 0003](decisions/0003-facts-first-explanations.md)): code produces typed claims, validates them by replaying the evidence line, and templates render them. Free-form AI text is only an experiment (`LLM_FREE`, `LLM_FACTS`) measured on held-out positions. Reason: a checker that only matches moves, squares and motifs misses sentences that reverse who threatens whom. Rejected: showing LLM text with a keyword check.
- **Service split** ([ADR 0001](decisions/0001-monorepo-and-service-split.md)) and **chess computation in Python** ([ADR 0002](decisions/0002-python-analysis-service.md)): python-chess is the most complete chess library. Rejected: move generation in Java.
- **Schema rules in the database:** check constraints (one score per position, valid classifications), unique keys (one evaluation per game and ply), cascades; Hibernate in `validate` mode only.

**Verification:**
- CI green on the first run of PR #1: backend `mvn -B verify` with 15 tests, 0 failures, 0 skipped, including Testcontainers on PostgreSQL 17 (Flyway applied V1); analysis-service install and health check; Docker Compose stack started and both health endpoints answered.
- A follow-up commit removed leftovers from the earlier idea (issue template wording, a test username); CI green again with the same 15 tests.

**Open points / risks:**
- The analysis service was a stub with Stockfish from Debian's package repository, so the engine version depended on the base image. Addressed in #2.
- Branch protection on `main`: PR required, the three CI checks required, force pushes and deletion blocked, squash merge only, head branches deleted automatically. Admins can still bypass; no approvals required (solo project).

**Links:** [PR #1](https://github.com/Gergo019/blindspot-chess/pull/1), [ADR 0001](decisions/0001-monorepo-and-service-split.md), [ADR 0002](decisions/0002-python-analysis-service.md), [ADR 0003](decisions/0003-facts-first-explanations.md)
