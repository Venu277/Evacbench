<p align="center">
  <img src="src/evacbench/assets/logo.png" width="140" alt="EvacBench logo">
</p>

<h1 align="center">EvacBench</h1>

<p align="center">
  A floor-plan benchmark with independently verified answers, for testing how well multimodal AI models read and reason over plans.<br>
  Innodata AI Hackathon, Challenge 02 (Visual Task Factory). Team SpideyCat.
</p>

EvacBench draws floor plans, asks questions about them, and computes every reference answer from the plan's own room graph, never from a model. Each task is then re-checked from its rendered pixels, and the tasks are used to measure where models succeed and fail.

**Why floor plans.** Building inspectors, fire-safety reviewers, accessibility tools and emergency-response assistants all depend on reading plans correctly. A wrong answer to "how many doorways to the nearest exit?" is a safety error, and a model that places the exit too close makes a building look safer than it is.

**Start here:** [Technical documentation](TECHNICAL_DOCUMENTATION.md) | [Evaluation report](data/full/report.md) | Results dashboard: open `data/full/dashboard.html` in a browser after cloning | [Human audit](reports/human_audit.csv)

## Results at a glance

![Results summary](docs/results_summary.png)

*Real-image condition. Error bars are 95% Wilson intervals. Black lines mark the score from always guessing the most common answer.*

| Question | Guessing | gemini-3.1-flash-lite | gemini-3.5-flash-lite | Qwen via Groq (small sample) |
|---|---|---|---|---|
| Count exits | 47% | 100% | 100% | 94% |
| Count doorways | 33% | 29% | 32% | 27% |
| Avoid a room | 52% | 49% | 49% | 55% |
| Distance to the exit | 20% | 36% | 36% | 30% |
| **All questions** | 38% | **54%** (n=384) | **54%** (n=317) | **53%** (n=60) |

- Marked exits are counted perfectly. Doorway counting and avoid-a-room are no better than guessing.
- Route accuracy is about 88% at one or two doorways and falls to about 10% at four or five, and the models tend to place the exit closer than it is.
- With a blank image, or the wrong plan, `gemini-3.1-flash-lite` scored 38% (50 tasks each), the same as guessing, so the questions depend on the image.
- Failed API calls are excluded from accuracy and reported separately. The Qwen sample is small (60 answers), so it supports the pattern and is not a ranking. See the [technical documentation](TECHNICAL_DOCUMENTATION.md) for all tables, controls and limits.

## Architecture

![EvacBench architecture](docs/architecture.png)

Reference answers come only from the room graph and are re-derived from the image pixels. Models only answer; they never create the answer key.

## Quick start

Requires Python 3.10 or newer. On Windows, use `py -3.13` in place of `python` if needed.

```bash
pip install -e ".[plots]"                         # pillow + numpy (+ matplotlib for figures)
python -m unittest discover -s tests              # 11 unit tests
python -m evacbench demo --out data/demo          # about 10-20 s: generate, validate, mutate, stats
python -m evacbench generate --out data/full --per-cell 3 --seed 0    # the 96-image dataset
python -m evacbench validate --data data/full     # re-validate the saved PNGs
python -m evacbench mutate --data data/full --n 60
python -m evacbench dashboard --data data/full    # offline results page
```

Or with Docker: `docker build -t evacbench . && docker run --rm evacbench`. The `Makefile` has `make test`, `make demo`, `make full` and `make docker`. The same seed and code always produce the same plans, questions and answers.

## How answers are established and validated

1. **Source of truth:** the generator's room graph. `solve.py` computes every answer from the graph only.
2. **Pixel reconstruction:** the plan is rebuilt from the rendered image alone (every wall segment is classified as wall or gap) and must equal the truth. This shows the image holds enough evidence to answer. Walls measured at least 78% dark and gaps 0%.
3. **Answer recomputation:** every question is re-answered on the pixel-derived plan and must match the stored key.
4. **Ambiguity filters:** unique labels, connected plan, at least one exit, legible labels, no ambiguous strips.
5. **Mutation tests:** dropped doors, phantom doors, removed exits and corrupted keys must be caught. 240 of 240 were caught on `data/full`.
6. **Human audit:** one person answered 16 tasks from the images alone. 15 of 16 matched as entered, and 16 of 16 after one self-reported typing correction (made after the key was shown). It covers exit and doorway counts only.

## Dataset and variation

96 images and 384 tasks (four questions per image) over a full factorial grid of 32 cells, with 3 images per cell:

| Factor | Levels |
|---|---|
| Plan size | 3x3, 4x4, 5x5, 6x6 rooms |
| Image style | clean, noisy scan (tint, uneven light, blur, sensor noise, JPEG) |
| Topology | tree (one route) or looped (alternative routes) |
| Clutter | none, or furniture decoys |

| Question | Skill |
|---|---|
| Q1 How many exits does the building have? | perception |
| Q2 How many doorways does room X have? | perception |
| Q3 Can you reach room B from A without entering room Z? | reasoning |
| Q4 What is the fewest doorways to get from room X to the outside? | reasoning |

Q2 and Q4 are sampled evenly across distinct answer values, and Q3 targets a 50/50 yes/no balance (46 yes, 50 no). Each task record has `task_id, image, qtype, question, answer, answer_type, hops, size, style, loops, clutter`.

## Evaluating models

```bash
export GEMINI_API_KEY=...        # PowerShell: $env:GEMINI_API_KEY="..."   (never commit keys)
python -m evacbench evaluate --data data/full --model gemini:<model-id> --limit 3      # smoke test first
python -m evacbench evaluate --data data/full --model gemini:<model-id> --conditions image,blank,shuffled
python -m evacbench analyze  --data data/full      # writes data/full/report.md and figures
python -m evacbench dashboard --data data/full     # rebuild the dashboard
```

- Supported prefixes: `gemini:` and `groq:` (both run in this project), and `openai:` and `anthropic:` (adapters included, not run). Keys are read from `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`.
- Results are cached per model and condition in `data/full/results/`, so a rerun only retries failed calls. The retry logic waits as long as a rate-limit message asks and stops at once on daily limits.
- Controls: `blank` (a white image) and `shuffled` (a different plan of the same size). `--sample N` runs a random subset, which suits controls.
- `mock:oracle`, `mock:random` and `mock:degrading` run offline to test the harness. Their numbers are not findings, and the shipped results contain no mock runs.
- Declare every model you evaluate, with its exact model ID, in your write-up.

## Results dashboard

An offline viewer for the saved results (no API calls, no keys). Build it with `python -m evacbench dashboard --data data/full`, then open `data/full/dashboard.html` in a browser. Pick a model to see its accuracy, the guessing tick on each bar, breakdowns, typical mistakes, and a task browser that shows each plan next to the model's reply. It must stay inside `data/full` so the plan images load.

## Repository layout

```
src/evacbench/   layout render perturb solve questions validate mutation pipeline
                 adapters evaluate score analyze dashboard cli   (+ assets/logo.png)
tests/           11 unit tests (determinism, solver, validators, parsing, harness)
data/full/       images/  tasks.jsonl  ground_truth/  manifest.json  rejects.jsonl
                 results/  report.md  dashboard.html  mutation_report.json
reports/         human_audit.csv
docs/            results_summary.png  architecture.png
TECHNICAL_DOCUMENTATION.md   Dockerfile   Makefile   pyproject.toml
```

## Limitations

Two of the three models are Gemini Flash-Lite variants, and the third was run on a small sample, so this is not a full cross-vendor comparison. Some control runs are small or incomplete because of free-tier limits. Room labels come from layout metadata and not from reading the image text. The pixel check shares grid geometry with the renderer, and the noisy style does not rotate the plan. The human audit has one annotator and covers two question types. Synthetic grid plans are simpler than real drawings. The full list is in the [technical documentation](TECHNICAL_DOCUMENTATION.md).

## Tools and credits

Built with Python, Pillow, numpy and matplotlib. Models evaluated through the Gemini and Groq APIs. An AI assistant (Claude, by Anthropic) helped write the code and documentation.
