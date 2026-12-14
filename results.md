# Results: accuracy of gemma4 and qwen3.8 (runs of record)

Status: 2026-10-12. Sections 1-6 are accuracy numbers from automatic grading
(`python eval/analyze_run.py <study file>`). Section 7 gives error types from the judge's labels;
these are not yet checked against a human labeller.

**Runs:** `eval/results/study_ollama_gemma4_20261011_154821.json` and
`eval/results/study_ollama_qwen3.8_27b_20261011_154821.json`.

**Settings:**
- final prompts (METHODS_LOG step 33)
- Ollama, temperature 0, `think: false`
- output limit 8,000 tokens, context 16,384 tokens
- one run per model; runs are deterministic under fixed settings (step 35)

**Conditions:**
- **A** (algebraic): the model writes symbols, equations and the solution.
- **S** (simulation): the model writes the intermediate physical states of the problem, then
  does A's algebra.
- **S2** (answer from state): stage 2 of a two-stage pipeline. In stage 1 (S1) the model writes
  only the states. In stage 2 it answers from those states and the question stem alone, without
  the figure or the rest of the problem text.

**Grading:** an answer is correct when it is within 5% of the key (SciBench rule). Cells show
correct / total (%).

## 1. Overall accuracy

| Model | Experiment | A | S | S2 |
|---|---|---|---|---|
| gemma4 | Exp 1 originals | 27/130 (21%) | 36/130 (28%) | 37/130 (28%) |
| gemma4 | Exp 2 variants | 18/122 (15%) | 27/122 (22%) | 21/122 (17%) |
| qwen3.8 | Exp 1 originals | 65/130 (50%) | 74/130 (57%) | 71/130 (55%) |
| qwen3.8 | Exp 2 variants | 49/122 (40%) | 61/122 (50%) | 57/121 (47%) |

The two experiments:
- **Exp 1** uses the 130 original problems.
- **Exp 2** uses 122 counterfactual variants: the same problems with one physical change, which
  changes the answer. Variants test whether a model reasons or recalls the original's answer.

One qwen3.8 S2 variant call ended in a server error, so that cell has 121.

## 2. Accuracy by problem type

The three groups:
- **Text / image:** whether the problem comes with a figure.
- **Dynamic:** something moves or changes over time.
- **Spatial:** a static arrangement (fields, forces, geometry).
- **Plug-in:** one-formula problems, Exp 1 only.

### Exp 1 originals

| Subset | n | gemma4 A | gemma4 S | gemma4 S2 | qwen3.8 A | qwen3.8 S | qwen3.8 S2 |
|---|---|---|---|---|---|---|---|
| Text | 68 | 18 (26%) | 16 (24%) | 15 (22%) | 36 (53%) | 38 (56%) | 39 (57%) |
| Image | 62 | 9 (15%) | 20 (32%) | 22 (35%) | 29 (47%) | 36 (58%) | 32 (52%) |
| Dynamic | 55 | 14 (25%) | 14 (25%) | 13 (24%) | 30 (55%) | 36 (65%) | 28 (51%) |
| Spatial | 67 | 12 (18%) | 18 (27%) | 20 (30%) | 30 (45%) | 33 (49%) | 39 (58%) |
| Plug-in | 8 | 1 (12%) | 4 (50%) | 4 (50%) | 5 (62%) | 5 (62%) | 4 (50%) |

### Exp 2 variants

| Subset | n | gemma4 A | gemma4 S | gemma4 S2 | qwen3.8 A | qwen3.8 S | qwen3.8 S2 |
|---|---|---|---|---|---|---|---|
| Text | 68 | 10 (15%) | 14 (21%) | 9 (13%) | 30 (44%) | 37 (54%) | 30/67 (45%) |
| Image | 54 | 8 (15%) | 13 (24%) | 12 (22%) | 19 (35%) | 24 (44%) | 27 (50%) |
| Dynamic | 55 | 8 (15%) | 14 (25%) | 8 (15%) | 24 (44%) | 31 (56%) | 27 (49%) |
| Spatial | 67 | 10 (15%) | 13 (19%) | 13 (19%) | 25 (37%) | 30 (45%) | 30/66 (45%) |

## 3. Does simulating help? S vs A, paired by problem

"Only S" counts problems that S got right and A got wrong; "only A" is the reverse. The p-value
comes from an exact two-sided sign test on those two counts (McNemar).

| Model | Subset | S | A | Only S | Only A | p |
|---|---|---|---|---|---|---|
| gemma4 | Exp 1 all | 36 | 27 | 21 | 12 | 0.163 |
| gemma4 | Exp 1 image | 20 | 9 | 13 | 2 | **0.007** |
| gemma4 | Exp 2 all | 27 | 18 | 19 | 10 | 0.136 |
| qwen3.8 | Exp 1 all | 74 | 65 | 23 | 14 | 0.188 |
| qwen3.8 | Exp 1 image | 36 | 29 | 13 | 6 | 0.17 |
| qwen3.8 | Exp 2 all | 61 | 49 | 25 | 13 | 0.073 |

**S vs A by modality** (only S / only A, with p):

| Model, experiment | Text | Image |
|---|---|---|
| gemma4, Exp 1 | 8 / 10 (p = 0.82) | 13 / 2 (p = 0.007) |
| gemma4, Exp 2 | 10 / 6 (p = 0.45) | 9 / 4 (p = 0.27) |
| qwen3.8, Exp 1 | 10 / 8 (p = 0.82) | 13 / 6 (p = 0.17) |
| qwen3.8, Exp 2 | 15 / 8 (p = 0.21) | 10 / 5 (p = 0.30) |

S is ahead of A in all four model × experiment overall comparisons, and on image problems in all
four cells. Only gemma4 Exp 1 image reaches p < 0.01. With 8 modality tests, a Bonferroni
threshold is 0.05/8 = 0.006, so that result is borderline after correction.

## 4. Are the states sufficient? S2 vs S, paired by problem

"Figure needed" marks image problems that cannot be solved from the text alone.

| Model | Subset | n | S2 | S | Only S2 | Only S | p |
|---|---|---|---|---|---|---|---|
| gemma4 | Exp 1 all | 130 | 37 | 36 | 20 | 19 | 1.000 |
| gemma4 | Exp 1 image, figure needed | 26 | 8 | 4 | 6 | 2 | 0.289 |
| gemma4 | Exp 2 all | 122 | 21 | 27 | 11 | 17 | 0.345 |
| qwen3.8 | Exp 1 all | 130 | 71 | 74 | 19 | 22 | 0.755 |
| qwen3.8 | Exp 1 image, figure needed | 26 | 12 | 9 | 7 | 4 | 0.549 |
| qwen3.8 | Exp 2 all | 121 | 57 | 61 | 18 | 22 | 0.636 |

S2 roughly matches S. When the figure is needed, S2 is at least as accurate as S, even though
S2 never sees the figure: the S1 states carry what the figure showed.

## 5. Originals vs variants, paired by problem

"Recalled" counts variant answers equal to the original problem's answer.

| Model | Condition | Original | Variant | p | Recalled |
|---|---|---|---|---|---|
| gemma4 | A | 26/122 | 18/122 | 0.200 | 8 |
| gemma4 | S | 32/122 | 27/122 | 0.522 | 10 |
| gemma4 | S2 | 33/122 | 21/122 | 0.058 | 10 |
| qwen3.8 | A | 60/122 | 49/122 | 0.161 | 4 |
| qwen3.8 | S | 69/122 | 61/122 | 0.243 | 9 |
| qwen3.8 | S2 | 66/121 | 57/121 | 0.233 | 7 |

Accuracy drops on variants in every condition, but no drop is significant.

## 6. Run health

| | gemma4 | qwen3.8 |
|---|---|---|
| Records | 1008 | 1007 |
| Server errors | 0 | 1 |
| Truncated at 8,000 tokens | 1 | 5 |
| No parseable answer | 11 | 7 |
| Mean output tokens A / S / S2 / S1 | 1141 / 1952 / 1329 / 905 | 673 / 1159 / 872 / 799 |
| S length relative to A | 1.71× | 1.72× |

Lesion results and format compliance are in METHODS_LOG step 38; the error labels are in section 7.

## 7. Error types (judge's labels, codebook v1.0)

From `python eval/error_profile.py <gemma4 results> <qwen3.8 results>`; METHODS_LOG steps 41-43.

**Terms.**
- **First error:** the earliest error the final answer depends on (codebook rule 1). Each
  response is counted once.
- **Type** is the skill that failed, e.g. `CA` calculation, `SP.dir` a vector pointing the wrong
  way, `VP` misreading the figure.
- **Location** is where in the solution the error happens:
  - `SCENE`: the givens;
  - `REGIME`: the laws chosen;
  - `EVOLUTION`: S's states;
  - `DERIVATION`: the algebra and arithmetic;
  - `ANSWER`: the reported value.

**Set:**
- every incorrect S response;
- the A response on every problem where A is wrong and S is right ("errors S fixed").

Six labels where the answer key itself looks wrong (`GOLD_DISPUTE`) are left out until a human
reviews them.

Figures: `eval/figures/fig_errors_S.png`, `eval/figures/fig_errors_A_fixed.png`.

### 7.1 Incorrect S responses: type of first error

| Type | gemma4 | qwen3.8 | Total |
|---|---|---|---|
| `CA` calculation | 64 | 26 | 90 |
| `SP.dir` spatial: direction/sign | 21 | 24 | 45 |
| `SL` wrong law/formula | 25 | 15 | 40 |
| `VP` visual perception | 22 | 12 | 34 |
| `SP.geom` spatial: geometry | 11 | 18 | 29 |
| `LR` logical/reading | 18 | 5 | 23 |
| `AI` assumption | 14 | 6 | 20 |
| `LD` decomposition | 5 | 3 | 8 |
| `PD` route to target | 4 | 1 | 5 |
| `AR` abstract reasoning | 2 | 2 | 4 |
| `CR` causal reasoning | 1 | 1 | 2 |
| **All** | **187** | **113** | **300** |

| Location | gemma4 | qwen3.8 |
|---|---|---|
| `SCENE.figure` | 25 | 14 |
| `SCENE.text` | 23 | 8 |
| `REGIME` | 32 | 18 |
| `EVOLUTION` | 43 | 43 |
| `DERIVATION` | 56 | 27 |
| `ANSWER` | 8 | 3 |

| Flag (incorrect S) | gemma4 | qwen3.8 |
|---|---|---|
| States add nothing beyond the givens (`STATE_VACUOUS`) | 89 | 46 |
| States contradict the answer's working (`STATE_ANSWER_DISSOCIATION`) | 17 | 7 |
| Reported value not from the working (`ANSWER_UNSUPPORTED`) | 20 | 0 |
| Variant's change ignored (`CHANGE_MISSED`, Exp 2) | 16 | 9 |
| Original problem's answer returned (`ORIGINAL_RECALLED`, Exp 2) | 9 | 6 |

All 34 visual-perception errors are on image problems (34 of 138 image-problem errors).

### 7.2 A errors that S fixed: type of error
    
| Type | gemma4 | qwen3.8 | Total |
|---|---|---|---|
| `CA` calculation | 16 | 24 | 40 |
| `SL` wrong law/formula | 7 | 5 | 12 |
| `SP.dir` spatial: direction/sign | 3 | 4 | 7 |
| `SP.geom` spatial: geometry | 4 | 2 | 6 |
| `AI` assumption | 4 | 1 | 5 |
| `LD` decomposition | 2 | 3 | 5 |
| `LR` logical/reading | 0 | 5 | 5 |
| `VP` visual perception | 2 | 2 | 4 |
| `PD` route to target | 2 | 1 | 3 |
| `AR` abstract reasoning | 0 | 1 | 1 |
| **All** | **40** | **48** | **88** |

19 of the 40 calculation errors are A stopping at a substitution and reporting a number that does
not follow from it. That is a property of A's output format, not of reasoning. The other 48 errors
(law, spatial, assumption, decomposition, perception) are the reasoning errors that S avoided on
the same problems.

## 8. Muse Glimmer: main run (added 2026-11-28)

**Run:** `eval/results/study_ollama_muse-glimmer_30b-q4_K_M_20261121_110950_j19653.json`.
It used the same prompts and settings as the runs above. METHODS_LOG step 50.

This model is not directly comparable with gemma4 and qwen3.8. It reasons hidden even with
`think: false`: visible characters per output token are 0.44 in A and 0.94 in S, against about
2 to 3 for normal text (METHODS_LOG steps 47, 50).

| Experiment | A | S | S2 | S vs A: only S / only A, p |
|---|---|---|---|---|
| Exp 1 originals | 107/130 (82%) | 97/130 (75%) | 103/130 (79%) | 4 / 14, p = 0.031 |
| Exp 2 variants | 104/122 (85%) | 105/122 (86%) | 101/122 (83%) | 6 / 5, p = 1.000 |
