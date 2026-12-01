# EvacBench — floor-plan visual reasoning benchmark (Innodata AI Hackathon, Track 2)

**Application.** Building inspection, fire-safety review, accessibility navigation and emergency-response
assistants all depend on reading floor plans correctly. A wrong answer to "how many doors to the nearest exit?"
is a safety error, so we test whether frontier multimodal models can read and reason over plans.

## Quick start
```bash
pip install -e .            # needs only pillow + numpy
make test                   # 7 unit tests
make demo                   # ~10 s end-to-end: generate -> validate -> mutation test -> stats
make full                   # 96 images / 384 tasks (the dataset in data/full)
# or: docker build -t evacbench . && docker run --rm evacbench
```

## Pipeline
`generate_layout` (seeded random spanning tree + optional loops + 1-3 exits + shuffled labels)
-> `render` (PIL) -> optional `perturb` (scan noise) -> `make_tasks` -> validators -> dataset on disk.

## Variation (full factorial, 32 cells x N images)
| Factor | Levels |
|---|---|
| Size | 3x3, 4x4, 5x5, 6x6 rooms |
| Style | clean, noisy (tint, uneven light, blur, sensor noise, JPEG) |
| Topology | tree (one route) vs looped (alternative routes) |
| Clutter | none vs furniture decoys |

Questions: **Q1** count exits, **Q2** count doorways of a room (perception);
**Q3** reach room B from A without entering room Z, **Q4** minimum doorways to the outside (reasoning).
Q2/Q4 are sampled uniformly over *distinct answer values* so difficulty is spread, Q3 targets a 50/50 yes/no balance
and prefers cases where Z lies on a shortest route (otherwise the question is trivial).

## How answers are established and validated (independent of any model)
1. **Source of truth** is the generator's `Layout` graph. `solve.py` computes answers on the graph only.
2. **Pixel check** (`validate.pixel_plan`): rebuild the plan from the rendered PNG alone by sampling every wall
   segment (wall vs doorway gap) -- it never reads the truth doors/exits. It must equal the truth plan, which proves
   the image contains sufficient evidence. Observed separation: walls >= 0.78 dark, gaps = 0.00 (thresholds 0.55/0.25).
3. **Answer recomputation**: every question is re-answered on the pixel-derived plan and must equal the stored key.
4. **Ambiguity filters**: unique labels, connected plan, >= 1 exit, legible labels, no ambiguous wall/gap strips.
5. **Mutation tests** (`make full` / `evacbench mutate`): drop a door, add a phantom door, drop an exit,
   corrupt an answer key -> validators must catch it (240/240 caught on data/full).
6. `evacbench validate` re-checks the saved PNGs on disk. Rejected candidates are logged in `rejects.jsonl`.

**Known limitations (state these in the write-up).** Room labels come from layout metadata, not OCR -- label
legibility is covered by a font-size check and an ink-presence check, not a full text read-back. The geometry
(grid size/cell size) used by the pixel check is shared with the renderer. Noise does not move geometry
(no rotation yet). 0 candidates were rejected on the shipped dataset, so the rejection path is exercised by the
mutation tests rather than by organic failures.

## Layout
```
src/evacbench/  config layout render perturb solve questions validate mutation pipeline score cli
tests/          unit tests (determinism, solver, validators, parsing)
data/full/      images/  tasks.jsonl  ground_truth/  manifest.json (sha256)  rejects.jsonl  mutation_report.json
```
Task record: `task_id, image, qtype, question, answer, answer_type, hops, size, style, loops, clutter, ...`.
Prompt = `questions.build_prompt(task)`; replies are scored with `score.parse_answer` / `score.is_correct`.
