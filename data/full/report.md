# EvacBench evaluation report

384 tasks over 96 images. Intervals are 95% Wilson. Majority-class baseline (always guess the most common answer per question type): 38%.

> **Failed API calls (excluded from accuracy, NOT counted as wrong):** gemini-gemini-3.1-flash-lite [image]: 9; gemini-gemini-3.5-flash-lite [blank]: 196; gemini-gemini-3.5-flash-lite [image]: 67; groq-qwen_qwen3.8-27b [image]: 40. Re-run `evaluate` to fill them in.

## 1. Overall accuracy and controls

| model | real image | blank image (control) | shuffled image (control) |
|---|---|---|---|
| gemini-gemini-3.1-flash-lite | 54% [49–59] (n=375) | not run | not run |
| gemini-gemini-3.5-flash-lite | 54% [48–59] (n=317) | 27% [21–33] (n=188) | not run |
| groq-qwen_qwen3.8-27b | 53% [41–65] (n=60) | not run | not run |

Controls near chance show the questions cannot be answered without the *matching* image.

## 2. By question type

| question | skill | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|---|
| Q1_count_exits | perception | 100% [96–100] (n=94) | 100% [95–100] (n=78) | 94% [74–99] (n=18) |
| Q2_count_doorways | perception | 30% [22–40] (n=93) | 32% [23–43] (n=81) | 27% [10–57] (n=11) |
| Q3_avoid_room | reasoning | 48% [39–58] (n=95) | 49% [38–60] (n=80) | 55% [28–79] (n=11) |
| Q4_exit_distance | reasoning | 35% [27–46] (n=93) | 36% [26–47] (n=78) | 30% [15–52] (n=20) |

## 3. Perception (Q1-Q2) vs reasoning (Q3-Q4)

| skill | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|
| perception | 65% [58–72] (n=187) | 65% [58–72] (n=159) | 69% [51–83] (n=29) |
| reasoning | 42% [35–49] (n=188) | 42% [35–50] (n=158) | 39% [24–56] (n=31) |

## 4. Effect of each variation factor

### Accuracy by plan size

| plan size | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|
| 3x3 | 58% [48–68] (n=96) | 60% [49–70] (n=82) | 52% [33–70] (n=25) |
| 4x4 | 52% [42–62] (n=96) | 55% [44–66] (n=78) | 43% [21–67] (n=14) |
| 5x5 | 55% [45–65] (n=94) | 55% [44–65] (n=80) | 73% [43–90] (n=11) |
| 6x6 | 48% [38–59] (n=89) | 45% [35–57] (n=77) | 50% [24–76] (n=10) |

### Accuracy by image style

| image style | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|
| clean | 51% [44–58] (n=191) | 50% [42–58] (n=160) | 40% [25–58] (n=30) |
| noisy | 56% [49–63] (n=184) | 58% [50–65] (n=157) | 67% [49–81] (n=30) |

### Accuracy by topology

| topology | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|
| looped | 55% [48–62] (n=189) | 57% [49–64] (n=157) | 40% [23–59] (n=25) |
| tree | 52% [45–59] (n=186) | 51% [44–59] (n=160) | 63% [46–77] (n=35) |

### Accuracy by clutter

| clutter | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|
| high | 49% [42–56] (n=188) | 52% [44–59] (n=155) | 45% [29–62] (n=31) |
| none | 58% [51–65] (n=187) | 56% [48–64] (n=162) | 62% [44–77] (n=29) |

## 5. Reasoning depth (Q4: doorways to the outside)

| true answer | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|
| 1 | 88% [64–97] (n=16) | 83% [55–95] (n=12) | 100% [57–100] (n=5) |
| 2 | 87% [62–96] (n=15) | 67% [42–85] (n=15) | 0% [0–66] (n=2) |
| 3 | 25% [10–49] (n=16) | 46% [23–71] (n=13) | 20% [4–62] (n=5) |
| 4-5 | 8% [2–26] (n=24) | 11% [3–31] (n=19) | 0% [0–56] (n=3) |
| 6+ | 0% [0–15] (n=22) | 0% [0–17] (n=19) | 0% [-0–43] (n=5) |

Q3 split by the true answer (every Q3 prefers an avoided room that lies on a shortest route, so 'yes' always requires a detour):

| subset | gemini-gemini-3.1-flash-lite | gemini-gemini-3.5-flash-lite | groq-qwen_qwen3.8-27b |
|---|---|---|---|
| truth = yes (needs a detour) | 100% [92–100] (n=45) | 100% [91–100] (n=39) | 100% [61–100] (n=6) |
| truth = no (room blocks the route) | 2% [0–10] (n=50) | 0% [0–9] (n=41) | 0% [-0–43] (n=5) |

## 6. Error taxonomy (real-image condition)

**gemini-gemini-3.1-flash-lite**

- Q3 said 'yes' but truth 'no' (missed a blocking room): 49
- doorway count: over-count by 1: 39
- path length: under-count by 2+: 31
- path length: under-count by 1: 25
- doorway count: over-count by 2+: 17
- doorway count: under-count by 1: 9
- path length: over-count by 1: 4

**gemini-gemini-3.5-flash-lite**

- Q3 said 'yes' but truth 'no' (missed a blocking room): 41
- doorway count: over-count by 1: 31
- path length: under-count by 2+: 21
- path length: under-count by 1: 20
- doorway count: under-count by 1: 16
- path length: over-count by 2+: 6
- doorway count: under-count by 2+: 5
- path length: over-count by 1: 3
- doorway count: over-count by 2+: 3

**groq-qwen_qwen3.8-27b**

- path length: under-count by 2+: 8
- path length: under-count by 1: 6
- doorway count: under-count by 1: 5
- Q3 said 'yes' but truth 'no' (missed a blocking room): 5
- doorway count: over-count by 1: 3
- exit count: under-count by 1: 1

## 7. Figures

![heatmap_size_style](results/figures/heatmap_size_style.png)
![q4_accuracy_vs_hops](results/figures/q4_accuracy_vs_hops.png)
![accuracy_by_qtype](results/figures/accuracy_by_qtype.png)
