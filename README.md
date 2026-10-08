# Visual Reasoning in LLMs on Undergraduate Physics Problems

## Overview

This project investigates how large language models (LLMs) perform on **visual reasoning**
in undergraduate-level physics problems — i.e., problems that require interpreting a diagram,
graph, free-body sketch, or figure (not just parsing text and equations) to arrive at the
correct answer.

**The research question.** Not "can LLMs solve physics problems" — there is already substantial
work on that. Instead: *do multimodal models reason about physics by constructing and
manipulating an internal representation of physical states, or do they map image and text
directly onto a linguistic answer?* A human mentally evolves the system (initial state →
imagined intermediate state → imagined final state → consistency check → answer). We test
whether models do anything analogous, and — crucially — whether the intermediate states they
produce are **causally load-bearing** rather than post-hoc narration around an answer they had
already pattern-matched.

The experimental instrument is the prompt suite in [`prompts/`](prompts), which operationalizes
that question as four falsifiable criteria (accurate / sufficient / load-bearing /
generalizes). These are tested in two experiments, described in [EXPERIMENTS.md](EXPERIMENTS.md):
Experiment 1 on the original problems (state accuracy, sufficiency, lesioning) and Experiment 2
on physics-modified variants of them. See [prompts/README.md](prompts/README.md) for the
prompt design.

As a starting point and evaluation backbone, we use **SciBench**, an existing benchmark of
college-level science problems sourced from real instructional textbooks, introduced in:

> Wang et al., *"SciBench: Evaluating College-Level Scientific Problem-Solving Abilities of
> Large Language Models"*, ICML 2024.
> Paper/code: https://github.com/mandyyyyii/scibench

## Why SciBench

SciBench is a good foundation for this project because:

- It sources problems directly from real textbooks (not synthetic/generated), so difficulty
  and phrasing reflect genuine coursework.
- It includes a **multimodal subset** (`scibench/dataset/img/`) where each problem folder
  bundles the question text (`data.json`) with an accompanying image (`img_question.png`) —
  this is the slice directly relevant to visual reasoning.
- It already defines an evaluation protocol (zero-shot, few-shot, CoT, tool-augmented) and an
  error-categorization scheme we can extend or compare against, rather than designing one from
  scratch.

## Repository Layout

```
SOP/
├── README.md              <- this file
├── TODO.md                <- next steps / open questions
├── METHODS_LOG.md         <- every step taken: what, why, and what it is for
├── scibench/               <- upstream repo, cloned as-is (do not hand-edit; re-clone/pull to update)
│   └── dataset/
│       ├── original/       <- text-only problem sets, one JSON file per textbook (10 subjects, incl. math/chem)
│       └── img/
│           ├── problem/            <- 151 problems that require a figure to solve
│           └── problem_solution/   <- 26 problems whose *solution* also includes a figure
├── data/                   <- OUR filtered, physics-only working dataset (derived from scibench/, see below)
│   ├── image_problems/
│   │   ├── problem/            <- 63 physics problems that need a figure to answer
│   │   └── problem_solution/   <- 4 physics problems whose reference solution has a figure
│   └── text_problems/          <- 4 physics-relevant subjects, text-only (+ tags.json, gold_facts/)
│       ├── fund.json / fund_sol.json
│       ├── class.json / class_sol.json
│       ├── thermo.json / thermo_sol.json
│       └── matter.json / matter_sol.json
├── eval/                   <- our runner (scibench/eval/ is reference only, not a base)
│   ├── run_pilot.py            <- pilot runner (both experiments + lesion mode), OpenRouter or Ollama
│   ├── pilot_problems.json     <- pilot: 6 originals (Exp. 1) + their 6 variants (Exp. 2)
│   ├── codebook.md             <- error-labelling scheme for the LLM judge
│   ├── results/                <- one JSONL record per API call
│   └── README.md               <- usage, SciBench conventions replicated, what it checks
└── prompts/                <- the experimental instrument: 4 provider-neutral system prompts
    ├── system_algebraic.txt        <- condition A: verbose symbolic solving (verbosity control)
    ├── system_simulation.txt       <- condition S: build and evolve an explicit state
    ├── system_state_only.txt       <- condition S1: emit state, never the answer
    ├── system_answer_from_state.txt<- condition S2: answer from state, no image (lesion probe)
    ├── retired/                    <- system_counterfactual.txt (retired condition CF)
    ├── state_schema.md             <- the state representation + worked examples
    └── README.md                   <- experimental design, metrics, confounds
```

### `data/` — our filtered physics dataset

Filtered from `scibench/dataset/` down to physics-relevant content only (dropped: `atkins`
[physical chem], `chemmc`/`quan` [quantum chem], `calculus`, `diff` [math]):

- **`data/image_problems/problem/`** — 63 problems copied folder-for-folder from
  `scibench/dataset/img/problem/` (each keeps its original numeric ID, `data.json`, and
  `img_question.png`). Source breakdown: 58 `fund`, 2 `class`, 2 `matter`, 1 `stat`. These are
  the primary visual-reasoning evaluation set — the figure is required to answer the question.
- **`data/image_problems/problem_solution/`** — 4 problems copied from
  `scibench/dataset/img/problem_solution/` (3 `fund`, 1 `class`). The *question* here is
  text-only; only the reference solution includes a figure — useful for grading, not for
  multimodal prompting.
- **`data/text_problems/`** — 4 physics-relevant subject files (each problem set plus its
  `_sol` counterpart) from `scibench/dataset/original/`: `fund` (71), `class` (53), `thermo`
  (65), `matter` (45) — 234 text-only problems total. These do **not** overlap with the image
  problems above; they're a separate, larger text-only pool from the same textbooks.
  - `stat` was dropped: it is a probability-and-statistics textbook (dice, urns, confidence
    intervals), not statistical mechanics.
  - 6 problems were removed because they depend on information the file does not contain (a
    "previous problem", a textbook figure, or a data table): `class` 2.18, 2.18 B., 2.20;
    `thermo` 4.33; `matter` 56.1, 66.1.
  - `_sol` files hold separate worked-example problems, not solutions to the problem files.
  - [`tags.json`](data/text_problems/tags.json) tags every problem `dynamic` (evolves in time or
    through stages), `spatial` (a fixed configuration must be constructed) or `plug-in` (single
    formula, nothing to picture): 38 / 30 / 166. Only `dynamic` and `spatial` items enter the
    simulation study; `plug-in` items are a comparison group where S − A should be ≈ 0.

### Regime split of the 63 visual problems

This matters for the research question, because temporal mental simulation is only directly
testable on problems that actually evolve in time:

| Regime | n | Content |
|--------|--:|---------|
| **Dynamic** (time evolution) | **27** | projectiles (4), friction/circular motion (5), rolling & angular momentum (3), gravitation (3), collisions (2), energy conservation (2), rotation, 1-D motion, Newton's laws, work-energy, + 2 Morin & 2 M&I |
| **Static** (fixed configuration) | 36 | electrostatics — E-fields (16), Gauss's law (11), Coulomb's law (7) — plus static equilibrium (1) and stat-mech (1) |

The prompt suite generalizes "evolution" to cover static problems as *compositional state
building*, so all 63 are usable — but the two subsets test different claims and should be
reported separately, never pooled. The split also enables a **differential prediction**: if the
simulation account is right, the benefit of the simulation condition should be larger on the 27
dynamic items than on the 36 static ones.

**Per-problem tags** ([`data/image_problems/tags.json`](data/image_problems/tags.json)), using the
same rules as the text pool, give a different split from the topic-level counts above: **17
dynamic, 37 spatial, 8 plug-in**, with folder 106 (`stat`, an ELISA probability table) excluded as
non-physics. The topic table counts the two Morin centre-of-mass problems and the two M&I
physical-chemistry problems as dynamic; per problem they are spatial and plug-in. Each tag also
records `image_needed`: whether the figure carries information the text lacks (26 of 62 do).
Gold facts for all 62 are in [`data/image_problems/gold_facts.json`](data/image_problems/gold_facts.json).

### Known data-quality issues

- **3 images are JPEGs with a `.png` extension** (`image_problems/problem/123`, `.../138`,
  `image_problems/problem_solution/20`). Some provider APIs reject a declared MIME type that
  doesn't match the bytes — sniff the real type at load time rather than trusting the extension.
- **33 of 61 figures are small** (min 143×106 px, median 476×322). Since providers resize and
  tile images differently, this is a live confound for a *visual* study — standardize
  preprocessing and send identical bytes to every provider.

## Upstream Dataset at a Glance (full SciBench, for reference)

`scibench/dataset/original/` contains 10 textbook-derived problem sets (text form) — this is
the full upstream set before our physics filtering above:

| File          | Source textbook (subject)                          | # problems | Physics-relevant? |
|---------------|------------------------------------------------------|-----------:|:---:|
| `fund.json`   | Fundamentals of Physics (Halliday/Resnick/Walker)     | 71 | ✅ |
| `class.json`  | Classical Mechanics (Morin)                           | 56 | ✅ |
| `thermo.json` | Thermodynamics, Statistical Thermodynamics (Engel)    | 66 | ✅ (overlaps physical chem) |
| `stat.json`   | Probability and Statistical Inference (Hogg & Tanis)  | 72 | ❌ statistics, not physics |
| `matter.json` | Matter and Interactions (Chabay/Sherwood)             | 47 | ✅ |
| `quan.json`   | Quantum Chemistry (McQuarrie)                         | 33 | ⚠️ overlaps chem |
| `chemmc.json` | Quantum Chemistry (McQuarrie)                         | 38 | ⚠️ overlaps chem |
| `atkins.json` | Physical Chemistry (Atkins)                           | 105 | ❌ chemistry |
| `calculus.json` | Calculus (Stewart)                                  | 42 | ❌ math |
| `diff.json`   | Differential Equations                                | 50 | ❌ math |

Each entry has the shape:
```json
{
  "problem_text": "...",
  "answer_latex": "...",
  "answer_number": "...",
  "unit": "...",
  "source": "fund",
  "problemid": "3.01",
  "comment": ""
}
```

### The multimodal (visual) subset

`scibench/dataset/img/problem/<id>/` holds 151 problems that need a figure, each with:
- `data.json` — same schema as above
- `img_question.png` — the diagram/graph referenced by the problem

Breakdown by source among these 151:

| Source | # image problems |
|--------|------:|
| calculus | 88 |
| **fund (physics)** | **58** |
| matter (physics) | 2 |
| class (physics) | 2 |
| stat (physics) | 1 |

→ 63 of the 151 image-bearing problems are physics problems — these are copied into
[`data/image_problems/problem/`](data/image_problems/problem) (see above).

`scibench/dataset/img/problem_solution/` holds 26 additional problems where the *reference
solution* (not just the question) includes a figure; 4 of these are physics (`fund`/`class`)
and are copied into [`data/image_problems/problem_solution/`](data/image_problems/problem_solution).

## Status

- [x] Cloned SciBench and confirmed dataset structure locally
- [x] Filtered to physics-only data in [`data/`](data): 63 image problems, 4 image-solution
      problems, and 5 text-only subjects (312 problems) copied out of the full upstream set
- [x] Characterized the visual subset: 27 dynamic vs. 36 static, image sizes, format issues
- [x] Designed the prompt suite in [`prompts/`](prompts) — 5 provider-neutral conditions
- [x] Built the pilot runner in [`eval/`](eval) — OpenRouter or local Ollama; self-test and
      dry-run both pass on either backend
- [ ] Run the pilot with a real API key, then scale up — see [TODO.md](TODO.md)

## Citation

If this work builds on SciBench, cite the original paper:

```bibtex
@inproceedings{wang2024scibench,
  author    = {Wang, Xiaoxuan and Hu, Ziniu and Lu, Pan and Zhu, Yanqiao and Zhang, Jieyu and
               Subramaniam, Satyen and Loomba, Arjun R. and Zhang, Shichang and Sun, Yizhou and Wang, Wei},
  title     = {{SciBench: Evaluating College-Level Scientific Problem-Solving Abilities of
               Large Language Models}},
  booktitle = {Proceedings of the Forty-First International Conference on Machine Learning},
  year      = {2024}
}
```
