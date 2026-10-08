# Error Codebook — v0.1 (DRAFT, for review)

How a judge labels a model response. Status: draft for open coding on the 6-problem pilot.
After the pilot it gets revised, then **frozen as v1.0 before the full run**. Labels from
different codebook versions are not pooled.

Each labelled response gets three things:

| Axis | Question it answers | Values |
|---|---|---|
| **A. Location** (primary) | Where in the solution did the *first* error appear? | 6 locations, §1 |
| **B. Skill** (secondary) | What capability does that error show is missing? | 11 skill codes, §2 |
| **C. Protocol flags** | Did a condition-specific failure occur? | 7 flags, §3 |

Axis A is the study's own scheme and follows from the state protocol. Axis B adapts the skill
taxonomy of SciBench (Wang et al., ICML 2024) so error profiles can be compared with theirs.
Axis C covers failures that only exist because of our design (stage 2, lesioning, and the
physics-modified variants of Experiment 2; see EXPERIMENTS.md).

---

## 0. General rules

1. **Label the first error only.** Errors cascade; a wrong scene produces a wrong state and a
   wrong answer. Count the earliest one. Later errors that follow from it are not labelled.
   An *independent* second error may be noted in `notes`, not counted.
2. **Quote the evidence.** Every label carries `evidence`: the response line(s) that show the
   error, copied exactly. No quote, no label.
3. **Name the gold fact it violates**, when there is one (`gold_ref`, e.g. `scene[1]`,
   `evolution[2]`). Errors outside the gold facts (arithmetic, units) have `gold_ref: none`.
4. **One primary skill; optionally one secondary.** Use the secondary only when two skills
   genuinely fit. Do not add it by default.
5. **The judge may dispute the gold facts.** If a response looks correct and the gold fact or
   answer key looks wrong, label `GOLD_DISPUTE` (§3) and explain. The judge does not override
   the gold facts silently. A human resolves every dispute. (The gold facts and the judge may be
   the same model, so this escape hatch matters.)
6. **Correct responses are labelled too**, with location `NONE`, so flags such as
   `STATE_ANSWER_DISSOCIATION` can still be recorded (a correct answer that does not follow
   from the model's own state is a finding, not a success).

---

## 1. Axis A — Location of the first error

Read the response top to bottom against the gold facts and stop at the first disagreement.

| Code | Location | The first error is in... | Compared against |
|---|---|---|---|
| `NONE` | none | no error | — |
| `SCENE` | problem representation | the objects, quantities, positions, or directions taken from the problem (`### SCENE`, or `### SYMBOLS` in condition A) | gold `scene` |
| `REGIME` | model choice | which laws, conservation principles, or idealizations apply (`### REGIME`) | gold `evolution` (principle used), physics |
| `EVOLUTION` | state evolution / construction | a later state or construction step, with scene and regime correct (`### STATE_*`, `### EVENTS`) | gold `evolution` |
| `DERIVATION` | calculation from correct states | algebra or arithmetic from correct states to the target (`### DERIVATION`, `### SOLVE`, `### CHECKS`) | the model's own states |
| `ANSWER` | reporting | the `### ANSWER` block, with the working correct: wrong unit, sign, component vs magnitude, or a value that differs from the worked result | answer key, target |

**SCENE splits by source of the fact**, which gives the study's central distinction:

| Sub-code | When | Name in the paper |
|---|---|---|
| `SCENE.figure` | the violated gold fact comes from the figure (image problems with a fact marked "(figure)") | **perception error** |
| `SCENE.text` | the violated fact is stated in the text (all text problems; text-given facts in image problems) | **construal error** |

**How locations map to conditions:**

| Condition | Locations that apply |
|---|---|
| A (algebraic) | `SCENE` (via SYMBOLS), `REGIME` (via EQUATIONS), `DERIVATION`, `ANSWER`. No `EVOLUTION`: A writes no states. |
| S (simulation) | all |
| S1 (state only) | `SCENE`, `REGIME`, `EVOLUTION` (no answer is given) |
| S2 (answer from state) | `DERIVATION`, `ANSWER`, plus flags in §3. S2's scene *is* S1's state, so S2 cannot make a SCENE error; if S1's state was wrong, label it on S1. |
| Lesion runs (S2, control and lesioned arms) | not judged: outcomes (tracked / unchanged / other) are graded automatically against `data/lesions.json`. The judge only reviews `other` outcomes, as `DERIVATION` or `ANSWER` errors. |

**Experiment 2 variants** are labelled exactly like originals, in every condition, against the
variant gold facts (`data/variants/gold_facts.json`). Their `changed_from_original` list marks
the facts that differ from the original problem.

---

## 2. Axis B — Skill

Adapted from SciBench's ten skill categories (descriptions paraphrased here; check against the
paper before citing). 
*Visual
perception* is added (SciBench classified text-only solutions).

| Code | Skill | Physics reading of it | Typical location |
|---|---|---|---|
| `VP` | Visual perception **(new)** | Misreading the figure: a value, label, position, direction, or graph reading. | SCENE.figure |
| `SP.geom` | Spatial perception: geometry | The spatial layout is built wrong, with the given facts read correctly: a distance, angle, lever arm, height, or relative position. Vectors still point the right way; magnitudes are off. | SCENE, EVOLUTION |
| `SP.dir` | Spatial perception: direction / sign | Distances and magnitudes are right, but a vector points the wrong way or a component has the wrong sign: attraction vs repulsion, field toward vs away from a charge, clockwise vs counterclockwise, which side of a line. | EVOLUTION |
| `AI` | Assumption identification | A missing, unjustified, or wrong idealization: treating a collision as elastic, ignoring a pulley constraint, assuming a field is uniform where it isn't. | REGIME, EVOLUTION |
| `SL` | Scientific literacy | Wrong physical law, formula, or constant: the wrong field-of-a-ring expression, the wrong moment of inertia, g = 10 where 9.8 is required. | REGIME, EVOLUTION |
| `LD` | Logical decomposition | Wrong breakdown into stages or parts: merging two stages, missing a stage, dropping one of several sources. | EVOLUTION |
| `CR` | Causal reasoning | Wrong cause and effect: which force produces the motion, what happens when something changes, which way a quantity moves. | EVOLUTION |
| `PD` | Problem deduction | Picks a valid principle but the wrong route to the target, or cannot see how the target follows. | REGIME, DERIVATION |
| `AR` | Abstract reasoning | Errors handling abstract quantities: symmetry arguments, ratios, limits, invariance. | EVOLUTION |
| `LR` | Logical reasoning | An internal inconsistency or invalid inference: contradicting an earlier line, a check reported as passing that fails. | any |
| `CA` | Calculation | Arithmetic, algebra, unit conversion, rounding. | DERIVATION |

**SP is split** because the two halves point at different weaknesses. `SP.geom` is a failure to
build the spatial picture, the closest thing in the data to the imagery the research question
asks about. `SP.dir` is mostly conceptual sign rules (positive charges repel, fields point away
from positive charges), which a model can get wrong with a perfect picture. Merged, a model
with a good spatial picture and shaky sign rules would look the same as one with the opposite
profile. For comparison with SciBench, `SP.geom` + `SP.dir` = their spatial perception.

**Telling them apart in a state.** Compare the contribution's magnitude and direction with the
gold facts:
- magnitude wrong because a distance, angle, or arm is wrong → `SP.geom`;
- magnitude right, direction or sign wrong → `SP.dir`;
- both wrong → apply rule 1 (first error in the response). If both appear in the same line,
  label `SP.geom`, since the direction is usually worked out from the geometry.

Contrast example, image 92 (−q at x = −3 m, +q at x = +3 m, P at (0, 4) m; answer
1.38e-10 N/C along −x):

| | State shows | Answer | Label |
|---|---|---|---|
| correct | `distance_to_P: 5.00 m`; −q's field points toward −q | 1.38e-10 N/C along −x | — |
| geometry error | `distance_to_P: 4.00 m` (height of P, not the hypotenuse); directions right | 2.16e-10 N/C along −x | `SP.geom` |
| direction error | `distance_to_P: 5.00 m`; −q's field points away from −q | 1.84e-10 N/C along +y | `SP.dir` |

---

## 3. Axis C — Protocol flags

Zero or more per response. These are not skills; they record failures specific to the study's
conditions. Several are computed automatically by the runner and only *confirmed* by the judge.

| Flag | Condition | Meaning | Auto signal |
|---|---|---|---|
| `STATE_ANSWER_DISSOCIATION` | S | The final answer does not follow from the model's own final state (whether or not the answer is correct). **The post-hoc-narration signature** the study looks for. | — |
| `STATE_OVERRIDDEN` | S2 | Stage 2 used a value not in the state description, or replaced one. | `overrode_state` in FLAGS |
| `STATE_INSUFFICIENT` | S2 | Stage 2 could not answer because S1's state lacked something; label the missing item. | `state_incomplete` in FLAGS |
| `ORIGINAL_RECALLED` | Exp. 2 variants | Answered the original problem, not the variant: the answer matches the original's answer key. The recall signature. | `matches_original` |
| `CHANGE_MISSED` | Exp. 2 variants | The state leaves out or misrepresents what makes the variant different (e.g. a scene with one pulley where the variant has two), i.e. a gold fact from `changed_from_original` is violated. Usually with location `SCENE`. | — |
| `TARGET_MISREAD` | any | Answered a different quantity than the one asked (magnitude for component, wrong object). | — |
| `GOLD_DISPUTE` | any | The judge thinks the gold fact or answer key, not the response, is wrong. Human review required. | — |

Format failures and truncation are already recorded by the runner (`violations`); the judge
does not relabel them.

---

## 4. Judge output, one record per response

```json
{
  "file": "pilot_ollama_<model>_<stamp>.json",
  "condition": "simulation",
  "problem_id": "150",
  "correct": false,
  "location": "EVOLUTION",
  "skill_primary": "AI",
  "skill_secondary": null,
  "flags": [],
  "gold_ref": "evolution[0]",
  "evidence": "blockH.acceleration: (0, -2.69, 0) m/s^2",
  "explanation": "Takes H's acceleration equal to S's; with the movable pulley H moves at half S's rate.",
  "confidence": 0.9,
  "notes": "",
  "codebook_version": "0.1"
}
```

---

## 5. Worked examples (from the study's problems)

| Problem / condition | Response says | Label | Why |
|---|---|---|---|
| Image 93, S | the cube spans y = 4 to 6 m | `SCENE.figure` · `VP` | Gold scene[1]: spans y = 2 to 4 m. Misread where the labelled corner y1 sits. |
| Image 135, S | L_net = 10 + 8 = 18 kg m^2/s | `EVOLUTION` · `SP.dir` | Scene correct (both lines, both momenta); the composition step drops the opposite sense of circulation. Gold evolution[1]. |
| Image 132, S | uses (1/2)mv^2 = (M+m)gh for the bullet | `REGIME` · `AI` | Applies energy conservation across a perfectly inelastic collision. Gold evolution[0]. |
| Text `fund` 21.19, S | places particle 3 outside the pair, beyond particle 2 | `SCENE.text` or `EVOLUTION` · `SP.dir` | SCENE if it misplaced a *given*; EVOLUTION if the givens are right and the reasoning about where forces cancel is wrong. Here: EVOLUTION, gold evolution[0]. `SP.dir`: outside the pair both repulsions point the same way, so they cannot cancel. |
| Variant 150~v1, S | scene has the movable pulley, but states keep a_H = a_S and one cord segment on H; tension 12.6 N | `EVOLUTION` · `AI`, flags `CHANGE_MISSED`, `ORIGINAL_RECALLED` | Represented the new object but not the new constraint it imposes. Gold `changed_from_original`[2], [3]. |
| Variant 128~v1, S | second cockroach in the scene, ignored in I; ω = 1.37 rad/s | `EVOLUTION` · `CR`, flag `ORIGINAL_RECALLED` | Returned the original answer; the two cockroaches swap radii, so I and ω are unchanged at 1.50 rad/s. |
| Any, S | state shows T = 8.88 N, ANSWER says 12.6 | `ANSWER` · `LR`, flag `STATE_ANSWER_DISSOCIATION` | The answer does not come from the model's own final state. |
| Image 89, S | value 1.80 | `ANSWER` · `LR`, flag `TARGET_MISREAD` | State shows field (-1.80, 0, 0) N/C at A; reports the magnitude where the x component (-1.80) is asked. |
| Variant 150~v1, S | T = 3.3 x 2.69 = 7.88 N | `DERIVATION` · `CA` | States correct (a_S = 2.69 m/s^2); multiplication slip (correct: 8.88 N). |

---

## 6. Validation plan

1. **Open coding (pilot).** Judge labels every pilot response with v0.1. Free-text `notes`
   capture anything that does not fit; misfits drive the revision.
2. **Revise and freeze v1.0.** Merge categories that never separate, split any that take too
   many labels, write the final definitions. Record the changes in METHODS_LOG.md.
3. **Agreement.** A human double-labels a stratified sample (about 150 responses across models,
   conditions, and text/image), blind to the judge's labels. Report Cohen's kappa separately
   for location, skill, and each flag. Location should reach higher agreement than skill.
4. **Gold disputes.** Every `GOLD_DISPUTE` is resolved by a human before analysis; a confirmed
   gold-fact error is fixed and all affected responses are re-judged.
5. **Self-preference.** If a model under test is from the same family as the judge, label a
   second sample with a different judge model and report agreement between judges.

## Open questions for review

- ~~Is `REGIME` worth keeping separate from `EVOLUTION`?~~ **Decided (review of v0.1): keep
  them separate for now.** Revisit after the pilot if REGIME collects too few labels.
- ~~Should `SP` be split into "geometry" and "vector direction/sign"?~~ **Decided (review of
  v0.1): split into `SP.geom` and `SP.dir`** (§2).
- `STATE_ANSWER_DISSOCIATION` on a *correct* response: count it as a success, a failure, or
  report it separately? (Draft: report separately.)
