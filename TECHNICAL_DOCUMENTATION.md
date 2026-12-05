# EvacBench: Technical Documentation

Innodata AI Hackathon, Challenge 02 (Visual Task Factory). Team SpideyCat.

EvacBench is an automated pipeline that generates floor-plan images, questions about them, and reference answers computed from each plan's room graph. Every task is re-checked from its own pixels, then used to test where multimodal AI models succeed and fail.

![Results summary](docs/results_summary.png)

*Real-image condition. Error bars are 95% Wilson intervals. The black lines in panel A mark the score from always guessing the most common answer. Failed API calls are excluded (gemini-3.5-flash-lite: 67 of 384; gemini-3.1-flash-lite: none).*

## Contents

1. [Summary](#1-summary)
2. [Problem and application](#2-problem-and-application)
3. [How to run it](#3-how-to-run-it)
4. [Pipeline](#4-pipeline)
5. [Variation strategy](#5-variation-strategy)
6. [How reference answers are established and validated](#6-how-reference-answers-are-established-and-validated)
7. [Models and evaluation setup](#7-models-and-evaluation-setup)
8. [Results](#8-results)
9. [Findings and what we can claim](#9-findings-and-what-we-can-claim)
10. [Limitations](#10-limitations)
11. [Design decisions, assumptions and reused components](#11-design-decisions-assumptions-and-reused-components)
12. [Repository layout](#12-repository-layout)
13. [Future work](#13-future-work)

## 1. Summary

- **Dataset:** 96 floor-plan images and 384 tasks (four questions per image), generated from a seed and reproducible.
- **Answers:** computed from the generator's room graph by solver code that never reads pixels or model output.
- **Validation:** each plan is rebuilt from its rendered pixels and compared with the truth. Mutation tests caught 240 of 240 injected faults. A human audit matched the key on 15 of 16 tasks as entered (16 of 16 after one self-reported typing correction).
- **Models tested:** two Gemini Flash-Lite models on all 384 tasks (one answered 317 of them), and a third model, Qwen via Groq, on a 60-answer sample.
- **Main finding:** the models read marked exits perfectly (100%, against 47% for guessing) but do no better than guessing on doorway counting (29% against 33%) and on avoid-a-room questions (49% against 52%). Distance to the exit is above guessing but low (36% against 20%), and accuracy on it collapses beyond two doorways.

## 2. Problem and application

Floor plans and evacuation maps are read by building inspectors, fire-safety reviewers, insurers, accessibility tools and emergency-response assistants. An AI system that miscounts exits, misses a doorway, or underestimates the route to the outside can give an unsafe answer. The error direction matters: a model that under-counts the distance to an exit makes a building look safer than it is.

Each task gives a plan image and one question:

| ID | Question | Skill |
|---|---|---|
| Q1 | How many exits to the outside does the building have? | perception |
| Q2 | How many doorways does room X have (neighbours plus exits)? | perception |
| Q3 | Can you reach room B from room A without entering room Z? | reasoning |
| Q4 | What is the fewest doorways to pass from room X to the outside? | reasoning |

Plans are synthetic so that the correct answer is known exactly. A task is kept only if the image contains enough evidence to answer it (checked automatically, see section 6).

## 3. How to run it

Requirements: Python 3.10 or newer. Packages: Pillow and numpy (matplotlib is optional, for figures).

```bash
pip install -e ".[plots]"
python -m unittest discover -s tests             # 11 tests
python -m evacbench demo --out data/demo         # about 10-20 s: generate, validate, mutate, stats
python -m evacbench generate --out data/full --per-cell 3 --seed 0
python -m evacbench validate --data data/full    # re-validates the saved PNGs
python -m evacbench mutate --data data/full --n 60
python -m evacbench dashboard --data data/full   # offline results page
```

To evaluate a model (keys are read from environment variables and are never stored):

```bash
export GEMINI_API_KEY=...        # PowerShell: $env:GEMINI_API_KEY="..."
python -m evacbench evaluate --data data/full --model gemini:<model-id> --conditions image,blank,shuffled
python -m evacbench analyze  --data data/full    # writes data/full/report.md and figures
```

Supported model prefixes are `gemini:`, `groq:`, `openai:` and `anthropic:`. The `openai:` and `anthropic:` adapters are included but were not run in this project. A Dockerfile and Makefile are provided (`make demo`, `make docker`). With the same seed and code, generation is deterministic (a unit test checks that two runs give identical file hashes).

The evaluation report is `data/full/report.md`. The results dashboard is `data/full/dashboard.html` (open it in a browser; it must stay inside `data/full` so the images load).

## 4. Pipeline

```
seed -> layout generator -> renderer (+ optional scan noise) -> question generator
     -> validators (reject and regenerate on failure) -> dataset on disk
     -> model evaluation -> analysis -> report and dashboard
```

| Stage | Module | What it does |
|---|---|---|
| Layout | `layout.py` | Seeded random spanning tree over an n x n grid of rooms, optional extra doors (loops), 1 to 3 exits in the outer wall, shuffled room labels so numbering never reveals adjacency, optional furniture decoys |
| Render | `render.py`, `perturb.py` | Walls as thick lines, doorways as gaps, exits as gaps with a green EXIT label and arrow. The noisy style adds paper tint, uneven lighting, blur, sensor noise and JPEG artefacts, without moving the geometry |
| Questions | `questions.py`, `solve.py` | Four templates. Answers come from the room graph only |
| Validation | `validate.py`, `mutation.py` | Pixel reconstruction, answer recomputation, ambiguity filters, mutation tests |
| Dataset | `pipeline.py` | Writes images, `tasks.jsonl`, per-image ground truth, a SHA-256 manifest and a log of rejected candidates |
| Evaluation | `adapters.py`, `evaluate.py`, `score.py` | Model adapters, resumable runs with control conditions, JSON reply parsing |
| Reporting | `analyze.py`, `dashboard.py` | Tables, confidence intervals, error types, figures, and the offline dashboard |

A task record in `tasks.jsonl` (abbreviated):

```json
{"task_id": "img_0002_q3", "image": "images/img_0002.png", "qtype": "Q3_avoid_room",
 "size": 3, "style": "clean", "loops": "tree", "clutter": "none",
 "question": "Starting in room R8, can you reach room R7 without ever entering room R4? Leaving the building is not allowed.",
 "answer": "no", "answer_type": "yesno", "hops": 4}
```

## 5. Variation strategy

Images follow a full factorial design of 32 cells with 3 images per cell:

| Factor | Levels |
|---|---|
| Plan size | 3x3, 4x4, 5x5, 6x6 rooms |
| Image style | clean, noisy scan |
| Topology | tree (one route between rooms) or looped (alternative routes) |
| Clutter | none, or furniture shapes inside rooms |

Question sampling is designed to spread difficulty out:

- Q2 and Q4 rooms are sampled evenly across distinct answer values, so easy cases do not dominate. Q4 answers range from 1 to 11 doorways.
- Q3 targets a 50/50 yes/no balance (the dataset has 46 yes and 50 no) and prefers cases where the avoided room lies on a shortest route, otherwise the question would be trivial.
- Room labels are unique within a plan, so every question has one unambiguous referent.

## 6. How reference answers are established and validated

The answer key never depends on any model.

1. **Source of truth.** The generator's room graph. `solve.py` computes every answer from this graph and never reads pixels or model output.
2. **Pixel reconstruction.** For every wall segment, the validator samples the rendered pixels and decides wall or gap. It rebuilds the plan from the image alone and compares it with the ground truth. Across the dataset, wall segments measured at least 78% dark and gaps measured 0% (clean and noisy), so the two classes are well separated. Thresholds are 0.55 (wall) and 0.25 (gap).
3. **Answer recomputation.** Every question is re-answered on the pixel-derived plan and must equal the stored key. This is the check that the image contains enough evidence to answer the question.
4. **Ambiguity filters.** Unique room labels, a fully connected plan, at least one exit, legible labels, and no ambiguous wall or gap strips. Failing candidates are rejected and regenerated.
5. **Mutation tests.** We deliberately break the pipeline: drop a door from the image, add a phantom door, remove an exit, or corrupt an answer key. The validators must catch each one. On `data/full`, they caught 240 of 240 (60 of each type). The `demo` command runs a smaller check (80 of 80).
6. **Human audit.** One person answered 16 sampled tasks from the images alone (9 exit counts and 7 doorway counts), answering from the images alone. As originally entered, 15 of 16 matched. The one mismatch was a typing error (9 typed instead of 1), which the annotator reported after being shown the key, so with that correction all 16 match. We report both numbers. The full record is in `reports/human_audit.csv`.

No generated candidate was rejected during dataset generation, so the rejection path is exercised by the mutation tests and not by organic failures. The audit covers Q1 and Q2 only. A few Q3 and Q4 keys were also checked by eye against the images.

## 7. Models and evaluation setup

| Model | Access | Tasks run | Answered |
|---|---|---|---|
| `gemini-3.1-flash-lite` | Gemini API, free tier | all 384 | 384 |
| `gemini-3.5-flash-lite` | Gemini API, free tier | all 384 | 317 (67 failed on quota) |
| `qwen/qwen3.8-27b` | Groq API, free tier | random sample of 100 | 60 (40 failed on rate limits) |

Each model received the plan image, a fixed description of the drawing conventions, the question, and an instruction to reply with JSON only (`{"answer": 3}`, or `"yes"`/`"no"`). Replies are parsed and scored automatically. For the Gemini models, temperature was 0 and the output limit was 1024 tokens. The Groq model used the API's default temperature and the same token limit. The same prompt and images were used for every model.

- **Failed API calls** (quota or server errors) are excluded from accuracy and reported separately. They are never counted as wrong.
- **Controls.** A blank image and a shuffled image (a different plan of the same size) test whether the questions need the matching image. For `gemini-3.1-flash-lite`, each control used a random sample of 50 tasks. For `gemini-3.5-flash-lite`, the blank control covers the first 188 tasks, which lean toward smaller plans, and its shuffled control was not run.
- **Baselines.** Always giving the most common answer scores 47% on Q1, 33% on Q2, 52% on Q3 and 20% on Q4, and 38% overall.

### Tools declared

- **Models evaluated:** `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite` (Gemini API), `qwen/qwen3.8-27b` (Groq).
- **AI assistant:** Claude (Anthropic) was used as a coding and writing assistant for the pipeline, the evaluation harness, the dashboard and this documentation.
- **Libraries:** Pillow, numpy, matplotlib (optional). The model adapters use plain HTTPS requests. No external image datasets were used.

## 8. Results

All figures are for the real-image condition. Intervals are 95% Wilson intervals in square brackets, and n is the number of tasks answered.

### Overall accuracy and controls

| Model | Real image | Blank image (control) | Wrong plan (control) |
|---|---|---|---|
| gemini-3.1-flash-lite | 54% [49-59] (n=384) | 38% [26-52] (n=50) | 38% [26-52] (n=50) |
| gemini-3.5-flash-lite | 54% [48-59] (n=317) | 27% [21-33] (n=188) | not run |
| qwen3.8-27b (Groq) | 53% [41-65] (n=60) | not run | not run |

For `gemini-3.1-flash-lite`, a blank image and a wrong plan both scored 38%, the same as always guessing the most common answer, against 54% with the real image. With 50 tasks per control, the ranges still overlap slightly, so this is evidence that the questions need the image, not proof.

### By question type

| Question | Guessing baseline | gemini-3.1 | gemini-3.5 | Qwen (small sample) |
|---|---|---|---|---|
| Q1 count exits | 47% | 100% [96-100] (n=96) | 100% [95-100] (n=78) | 94% [74-99] (n=18) |
| Q2 count doorways | 33% | 29% [21-39] (n=96) | 32% [23-43] (n=81) | 27% [10-57] (n=11) |
| Q3 avoid a room | 52% | 49% [39-59] (n=96) | 49% [38-60] (n=80) | 55% [28-79] (n=11) |
| Q4 distance to the exit | 20% | 36% [28-46] (n=96) | 36% [26-47] (n=78) | 30% [15-52] (n=20) |

Perception (Q1 and Q2 together) versus reasoning (Q3 and Q4 together): gemini-3.1 scored 65% [58-71] and 43% [36-50]; gemini-3.5 scored 65% [58-72] and 42% [35-50]; Qwen scored 69% [51-83] and 39% [24-56].

### Reasoning depth (Q4, doorways to the outside)

| True answer | gemini-3.1 | gemini-3.5 |
|---|---|---|
| 1 doorway | 88% [64-97] (n=16) | 83% [55-95] (n=12) |
| 2 doorways | 88% [66-97] (n=17) | 67% [42-85] (n=15) |
| 3 doorways | 24% [10-47] (n=17) | 46% [23-71] (n=13) |
| 4 to 5 doorways | 8% [2-26] (n=24) | 11% [3-31] (n=19) |
| 6 or more | 0% [0-15] (n=22) | 0% [0-17] (n=19) |

### Avoid-a-room (Q3), split by the true answer

| True answer | gemini-3.1 | gemini-3.5 |
|---|---|---|
| yes (a detour exists) | 100% [92-100] (n=46) | 100% [91-100] (n=39) |
| no (the room blocks the route) | 2% [0-10] (n=50) | 0% [0-9] (n=41) |

### Variation factors (gemini-3.1, n per row between 96 and 192)

| Factor | Levels |
|---|---|
| Plan size | 3x3: 58% [48-68], 4x4: 52% [42-62], 5x5: 55% [45-65], 6x6: 49% [39-59] |
| Image style | clean: 51% [44-58], noisy: 56% [49-63] |
| Topology | looped: 55% [48-62], tree: 52% [45-59] |
| Clutter | none: 58% [51-65], high: 49% [42-56] |

The intervals overlap throughout, and noisy images scored slightly higher than clean ones. We do not claim that noise, clutter or topology hurts these models. Accuracy by plan size trends down but is within noise.

### Error types

gemini-3.1 (all 384 tasks):

- Said "yes" when a room blocked the route (Q3): 49
- Doorway counts too high: 58 (39 by one, 19 by two or more). Too low: 10
- Distance to the exit too low (exit judged closer than it is): 57 (31 by two or more, 26 by one). Too high: 4

gemini-3.5 shows the same pattern: 41 Q3 "yes when no", 34 doorway over-counts against 21 under-counts, and 41 distance under-counts against 9 over-counts.

## 9. Findings and what we can claim

1. **Marked exits are easy.** Both Gemini models count the green EXIT labels perfectly (100%, against 47% for guessing). This is the only perception task with an explicit text cue.
2. **Doorway counting is no better than guessing.** 29% for gemini-3.1 against 33% for guessing, with the guess score inside the likely range. A person got 7 of 7 on doorway counts in our audit, so the weakness is in the models. The errors are mostly over-counts.
3. **Avoid-a-room behaves as "always yes".** Both models score about 100% when the correct answer is yes and about 0 to 2% when it is no, so the overall 49% matches guessing (52%). We have not tested whether rewording the question changes this, so we treat it as a pattern, not a confirmed reasoning failure.
4. **Route distance degrades quickly.** Accuracy is about 88% at one or two doorways and falls to about 10% at four or five. Errors are mostly under-counts, so the models place the exit closer than it is, which is the unsafe direction.
5. **A third model shows the same pattern**, on a small sample, which suggests these weaknesses are not specific to the Gemini models. The sample is small (60 answers) and leans toward smaller plans, so it supports the pattern and is not a ranking.
6. **The overall 54% is lifted by exit counting.** Outside Q1, two of the three remaining question types are at or near guessing, and the third (distance to the exit) is low.

## 10. Limitations

- Two of the three models are Gemini Flash-Lite variants and score almost identically, and the third answered only 60 tasks, so this is not a full cross-vendor comparison. Free-tier quotas limited the number of runs.
- 67 real-image calls for gemini-3.5 failed and are excluded, and its shuffled control was not run. The controls for gemini-3.1 used random samples of 50 tasks, so they are small.
- Room labels come from layout metadata, not from reading the text in the image. Label legibility is checked by font size and ink presence only.
- The pixel validator shares its grid geometry with the renderer. The noisy style does not rotate or shift the plan.
- The human audit has one annotator, 16 tasks, and covers Q1 and Q2 only. It was not fully blind: the keys for the first five tasks were shown before the remaining eleven were answered, and the one correction was made after the key was shown.
- Synthetic grid plans are cleaner and simpler than real drawings, so these scores may not transfer to real floor plans.
- No candidate was rejected during generation, so the rejection path is tested by the mutation tests and not by organic failures.

## 11. Design decisions, assumptions and reused components

- **Grid-based layouts** keep the generator simple and make answers exact. The cost is realism (see limitations).
- **Answers come from the graph, not from a model,** so a model that disagrees with the key is the one that is wrong.
- **Pixel reconstruction is the sufficiency check.** If a plan cannot be rebuilt from its own pixels, the task is not kept.
- **Strict JSON replies** make scoring objective. Replies that cannot be parsed count as unparseable answers.
- **Excluding failed API calls** keeps rate limits from lowering a model's score. Every table shows how many tasks each model answered.
- **Assumptions:** doorways are gaps in walls, exits are gaps in the outer wall marked EXIT, moves are orthogonal, and leaving the building is not allowed in avoid-a-room questions.
- **Reused components:** Pillow, numpy and matplotlib only. No external datasets or pretrained models are used in the pipeline itself.

## 12. Repository layout

```
src/evacbench/    layout, render, perturb, solve, questions, validate, mutation,
                  pipeline, adapters, evaluate, score, analyze, dashboard, cli
tests/            11 unit tests (determinism, solver, validators, parsing, harness)
data/full/        images/  tasks.jsonl  ground_truth/  manifest.json  rejects.jsonl
                  results/  report.md  dashboard.html  mutation_report.json
reports/          human_audit.csv
docs/             results_summary.png
Dockerfile  Makefile  pyproject.toml  README.md
```

## 13. Future work

- Test whether rewording the avoid-a-room question removes the "always yes" pattern, to separate a wording effect from a reasoning failure.
- Run models from more vendors on the full dataset and complete the controls for every model.
- Read room labels from the image text (OCR) so labels are checked from pixels too.
- Add rotation and perspective to the noisy style, and test on real floor plans with hand-annotated graphs.
- Add door-swing arcs, windows as decoys, and real room names to the renderer.
