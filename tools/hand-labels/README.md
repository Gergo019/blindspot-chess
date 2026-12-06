# Hand labels: real-game positions for precision and recall

The tool for [ADR 0009](../../docs/decisions/0009-detector-evaluation.md), test set 2 (#140): real-game mistakes, labelled blind by a person, to measure the **precision and recall** of `hanging-0.4` and `knight-fork-0.1`. The detectors are not changed. Every analysis goes through the analysis service's real `POST /analyze`. It is run by hand, never in CI.

## Source and licence

- **February 2013 of the [Lichess open database](https://database.lichess.org/)** (CC0), the month ADR 0009 names. The demo uses January 2013, so the two sets don't overlap.
- **The file:** `lichess_db_standard_rated_2013-02.pgn.zst`, 18,151,480 bytes, SHA-256 `c136acdf343293c45252906fee91e3b561fb26a936979f52dbe04bb649a2fd86` (as in Lichess's `sha256sums.txt`).
- **No personal data:** the games are public, and nothing about the players is used.
- **The candidates and the user's colour are those of `tools/demo-data`,** whose header scan is reused: finished rated standard rapid games of 20 to 300 half-moves, in game-id order, the user White at even and Black at odd positions.

## What gets labelled

- **The population:** the user's moves the pinned engine rates `MISTAKE` or `BLUNDER` (rule 1), in the analysed games.
- **The sample,** drawn with its own seed (`blindspot-labels-sample-v1`), smallest `sha256(seed + ":" + id)` first, with the id `<game id>:<ply>`:
  - **precision sample:** about 40 positions where `hanging-0.4` fired, and about 30 where `knight-fork-0.1` fired (all there are, if fewer);
  - **recall sample:** about 60 mistakes where nothing fired.
- **Split:** each position goes to development or test by ADR 0009's hash, `sha256("blindspot-eval-v1:" + id)`, with this set's **50% development share** (ADR 0009, third amendment; the puzzles keep 20%). The sample is drawn before the split, so the share changes only which positions are development, not which are drawn.
- **Two files, both in the git-ignored `cache/`:**
  - `positions.json`, the **blind file** the page loads: position, move and order only;
  - `verdicts.json`, which only `score.py` reads: the stratum, the detector verdict and the split of each position, and the population counts the recall arithmetic needs.

  A unit test checks the blind file and the page's code for any forbidden field (motif, detector, verdict, finding, sample, and similar). `draw_sample.py` refuses to write a blind file that contains one.

## Steps

From the repository root, with Docker and [uv](https://docs.astral.sh/uv/):

```bash
R="--no-project --with-requirements tools/hand-labels/requirements.txt"

# 1. Download and verify February 2013
uv run $R python -I tools/hand-labels/download_games.py --dir tools/hand-labels/cache

# 2. Start the analysis service from its Dockerfile
docker build --target runtime -t blindspot-analysis-eval analysis-service
docker run -d --rm --name blindspot-analysis-eval -p 127.0.0.1:58000:8000 blindspot-analysis-eval

# 3. Analyse the first N games. Resumable: run it again and it skips the games already done.
uv run $R python -I tools/hand-labels/analyse_games.py --pgn tools/hand-labels/cache/lichess_db_standard_rated_2013-02.pgn \
  --games 200 --workers 4 --out tools/hand-labels/cache/games.jsonl

# 4. Draw the sample: the blind file and the verdicts file
uv run $R python -I tools/hand-labels/draw_sample.py --games tools/hand-labels/cache/games.jsonl \
  --positions tools/hand-labels/cache/positions.json --verdicts tools/hand-labels/cache/verdicts.json
```

## Labelling (Gergo)

Start the page; it runs offline, on 127.0.0.1 only:

```bash
uv run --no-project --with-requirements tools/hand-labels/requirements.txt python -I tools/hand-labels/serve.py \
  --positions tools/hand-labels/cache/positions.json \
  --progress tools/hand-labels/cache/labels-progress.json \
  --export tools/hand-labels/cache/labels-real-games-2013-02.json
```

Then open http://127.0.0.1:8765/.

- **Exactly what the page shows,** one position at a time (ADR 0009, "Labelling protocol"):
  - **a header:** "N of 130 labelled";
  - **a title:** "Position K of 130: White (or Black) to move plays <move>", the move in SAN;
  - **the board** in the position before the move, from the mover's side, with plain Unicode pieces. The move played is shown by an orange outline on its from-square and its to-square, not by an arrow; the caption says "Before the move. The move played, <move>, is marked in orange.";
  - **three buttons:** "Position before the move", "Play the move", and "Take back a try-out move";
  - **a try-out board:** click a piece, then a square, to play any legal move. The caption then lists the moves played, such as "Try-out line: Nxe5 dxe5". The local helper only checks that a move is legal (with python-chess) and plays it; a pawn reaching the last rank becomes a queen;
  - **the two questions** of ADR 0009, each with yes / no / unsure, and the reason tags for "no" and "unsure";
  - **a note field,** Previous / Next / First unlabelled, **Export label file**, and a line saying whether the last answer was saved.
- **No engine line is shown,** nor anything else from the engine: no evaluation, no best move, no line, no move classification. Also never shown: a detector verdict or finding, the game's continuation, the players, and which sample or split a position is in. The page loads only the blind file (id, position, move, order) and has no other source.
- **Per position, two questions,** answered yes, no or unsure: the hanging-piece question and the knight-fork question of ADR 0009.
  - **For "no" and "unsure",** tick the reasons that apply, so a label can tell "the detector is wrong" from "the rule leaves this out on purpose":
    - the line ends in mate;
    - it happens later, in a forcing line (check, sacrifice, attraction);
    - the line is longer than 8 half-moves;
    - the loss is smaller than 2 points;
    - other (say it in the note).
  - **A note** is optional.
- **Keys:** `1` `2` `3` answer the first question (yes, no, unsure), `4` `5` `6` the second. `→` or `Enter` goes to the next position, `←` to the previous one.
- **Every answer is saved at once,** to `cache/labels-progress.json` and as a copy in the browser. Closing the browser or stopping the helper loses nothing: start it again, and it opens where you left off. "First unlabelled" jumps to the next open position, and you can go back and change any answer.
- **Time:** about 130 positions at about 40 seconds each, about 1.5 hours. One or two sittings.
- **When done,** press **Export label file**. It writes `cache/labels-real-games-2013-02.json` in ADR 0009's label format (`labeller: {"type": "human", "id": "gergo"}`), after checking it. The file names its three seeds: `sampleSeed` (`blindspot-labels-sample-v1`), `splitKey` (`blindspot-eval-v1`) and `orderSeed` (`blindspot-labels-order-v1`). That file is committed in phase 2 of #140.

## Scoring

```bash
uv run --no-project --with-requirements tools/hand-labels/requirements.txt python -I tools/hand-labels/score.py \
  --labels tools/hand-labels/cache/labels-real-games-2013-02.json \
  --verdicts tools/hand-labels/cache/verdicts.json --output tools/hand-labels/cache/score-development.md
```

- **What it reports** (development split by default):
  - **precision per detector:** TP / (TP + FP) on its precision sample;
  - **the share q of the recall sample labelled as each motif;**
  - **recall:** F × p / (F × p + U × q), with ADR 0009's conservative interval from the Wilson bounds.
- **The unsure flag:** a cell where more than 10% of the labels are "unsure" is flagged, in the JSON output (`unsureFiredOver10`, `unsureRecallOver10`) and in the report ("more than 10% unsure"), as ADR 0009 requires.
- **What it leaves out:** "unsure" answers (counted and reported), positions labelled "yes" to both questions (listed), and LLM labels (never mixed in).
- **The test split** (`--split test`) is scored once per detector version: it shares the committed ledger `tools/detector-eval/test-runs.json`, under the set name `real-games-2013-02`.

## Tests

```bash
uv run --no-project --with-requirements tools/hand-labels/requirements.txt python -m pytest tools/hand-labels/tests
```

The tests cover the sample's determinism and split (50% for this set, 20% kept for the puzzles), the leak check on the blind file and the page, the three seeds in the exported file, label validation, the scoring arithmetic against a hand-computed example, and the unsure flag just under and just over 10%. Like the other tools, they are not part of CI.
