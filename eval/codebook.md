# Error Codebook — v1.0 (FROZEN 2026-10-12)

How a judge labels a model response. Status: **frozen**. v0.2 updated v0.1 to the final prompts
(METHODS_LOG.md steps 31-33: S = states + algebra, S2 solves in A's format); v0.2 was then
open-coded on a stratified sample of 48 responses from the gemma4 and qwen3.8 full runs, and the
misfits it turned up were resolved into v1.0 (METHODS_LOG.md steps 39-40; the changes are listed
at the end of this file). Do not edit the definitions below during the full labelling; a change
means a new version, and labels from different codebook versions are not pooled.

Each labelled response gets three things:

| Axis | Question it answers | Values |
|---|---|---|
| **A. Location** (primary) | Where in the solution did the *first* error the answer depends on appear? | 7 locations, §1 |
| **B. Skill** (secondary) | What capability does that error show is missing? | 11 skill codes, §2 |
| **C. Protocol flags** | Did a condition-specific failure occur? | 12 flags, §3 |

Axis A is the study's own scheme and follows from the state protocol. Axis B adapts the skill
taxonomy of SciBench (Wang et al., ICML 2024) so error profiles can be compared with theirs.
Axis C covers failures that only exist because of our design (stage 2, lesioning, and the
physics-modified variants of Experiment 2; see EXPERIMENTS.md).

---

## 0. General rules

1. **Label the first error the answer depends on.** Errors cascade; a wrong scene produces a
   wrong state and a wrong answer. Count the earliest one. Later errors that follow from it are
   not labelled. An *independent* second error may be noted in `notes`, not counted. An earlier
   error that cannot change the answer (e.g. a misread scale when the target is a ratio) goes in
   `notes`, and the label goes to the first error that does change it. For S1, which gives no
   answer, the first error in the state is labelled (rule 7).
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
6. **Correct responses are labelled too**, normally with location `NONE`, so flags such as
   `STATE_ANSWER_DISSOCIATION` can still be recorded (a correct answer that does not follow
   from the model's own state is a finding, not a success). If a correct response contains an
   error the answer depends on (graded correct only through the 5% tolerance, or by accident),
   label that error's location and skill and add `CORRECT_DESPITE_ERROR`.
7. **S1 (state only) is judged on its state, not on an answer.** S1 gives no answer, so
   `correct` is null. Location `NONE` means the state agrees with the gold `scene` and
   `evolution` facts; otherwise label the first fact it gets wrong or leaves out. A given the
   state omits is an error at `SCENE` (the state is meant to be complete for stage 2).
   **Read states literally** (S1 and S): a placeholder value (`0`, `(0, 0, 0)`, `none`) asserts
   that value. It is an error when it contradicts a gold fact (no force on a sliding block, zero
   acceleration while the speed changes), whether or not anything uses it: stage 2 reads
   placeholders as facts (open coding, problem 129~v1). `UNKNOWN`, `TARGET` and symbols assert
   nothing and are not errors. States that carry no derived quantity at all also get
   `STATE_VACUOUS` (§3).
8. **No usable answer.** If a response was aborted (a repetition loop), truncated, or has no
   ANSWER, label the first error visible before the point where it stops. If none is visible,
   use location `INCOMPLETE`, with no skill.
9. **Location follows content, not section.** A given read wrongly from the text or the figure
   is a `SCENE` error wherever it first appears (SYMBOLS, a state, or a line of SOLVE). A given
   that S's STATE_INITIAL leaves out but SYMBOLS takes correctly from the problem is not an
   error (note it).
10. **A constant the problem does not give.** When a problem needs a standard constant it does
    not state (air density, g), assuming a standard value is correct. Dropping the effect the
    constant enters (e.g. ignoring drag because the density is missing) is `REGIME` · `AI`.
11. **The reported value must come from the working.** If ANSWER's value is not what the
    response's own last expression evaluates to, add `ANSWER_UNSUPPORTED`. If SOLVE stops at a
    substitution and the reported number is not its value, the evaluation is the missing
    calculation: `DERIVATION` · `CA`. If SOLVE writes out a result and ANSWER reports a
    different one, `ANSWER` · `LR`. `ANSWER` otherwise covers only reporting a correct SOLVE
    result wrongly (unit, sign, component vs magnitude, power of ten).
12. **Stage 2 is judged against its state.** S2 is told to answer from S1's state, so deferring
    to the state is not an S2 error, even when S2 notes a conflict. If S2 uses a wrong S1 value
    faithfully, add `STATE_ERROR_INHERITED` (the error is labelled on S1); with no error of its
    own, S2's location is `NONE`. If S2 declines because the state lacks something, location
    `NONE` with `STATE_INSUFFICIENT` (not `INCOMPLETE`). S2's own errors are labelled as usual,
    together with `STATE_ERROR_INHERITED` when it also inherited one.

---

## 1. Axis A — Location of the first error

Read the response top to bottom against the gold facts and stop at the first disagreement.

| Code | Location | The first error is in... | Compared against |
|---|---|---|---|
| `NONE` | none | no error | — |
| `SCENE` | problem representation | the objects, quantities, positions, or directions taken from the problem, wherever they first appear (rule 9): usually `### SCENE` (S1), the given lines of `### STATE_INITIAL` (S), or `### SYMBOLS` (A; and S when SYMBOLS takes a given from the problem instead of the states); a graph or figure reading made inside SOLVE also counts | gold `scene` |
| `REGIME` | model choice | which laws, conservation principles, or idealizations apply: `### REGIME` (S, S1), `### EQUATIONS` (A, S, S2) | gold `evolution` (principle used), physics |
| `EVOLUTION` | state evolution / construction | a later state or construction step, with scene and regime correct (`### STATE_*`, `### EVENTS`) | gold `evolution` |
| `DERIVATION` | calculation | algebra or arithmetic from correct symbols to the target (`### SOLVE`, in A, S and S2), including the evaluation of a final substitution (rule 11); in S2 also a state value copied wrongly into SYMBOLS | the model's own symbols and states |
| `ANSWER` | reporting | the `### ANSWER` block, with the working correct: wrong unit, sign, component vs magnitude, power of ten, or a value that differs from a result SOLVE wrote out (rule 11) | answer key, target |
| `INCOMPLETE` | no usable answer | the response stops (repetition abort, truncation, missing ANSWER) with no earlier error visible (rule 8) | — |

**SCENE splits by source of the fact**, which gives the study's central distinction:

| Sub-code | When | Name in the paper |
|---|---|---|
| `SCENE.figure` | the violated gold fact comes from the figure (image problems with a fact marked "(figure)") | **perception error** |
| `SCENE.text` | the violated fact is stated in the text (all text problems; text-given facts in image problems) | **construal error** |

**How locations map to conditions:**

| Condition | Locations that apply |
|---|---|
| A (algebraic) | `SCENE` (via SYMBOLS, or wherever a given first appears), `REGIME` (via EQUATIONS), `DERIVATION`, `ANSWER`, `INCOMPLETE`. No `EVOLUTION`: A writes no states. |
| S (simulation) | all |
| S1 (state only) | `SCENE`, `REGIME`, `EVOLUTION`, `INCOMPLETE` (no answer is given; rule 7) |
| S2 (answer from state) | `REGIME` (via EQUATIONS), `DERIVATION`, `ANSWER`, `INCOMPLETE`, plus flags in §3. S2's givens *are* S1's state, so S2 cannot make a SCENE error; if S1's state was wrong, label it on S1 and add `STATE_ERROR_INHERITED` on S2 (rule 12). A state value S2 copies wrongly is `DERIVATION` with flag `STATE_OVERRIDDEN`. |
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
| `VP` | Visual perception **(new)** | Misreading the figure, or not reading a figure fact the problem needs: a value, label, position, direction, or graph reading. | SCENE.figure |
| `SP.geom` | Spatial perception: geometry | The spatial layout is built wrong, with the given facts read correctly: a distance, angle, lever arm, height, or relative position. Vectors still point the right way; magnitudes are off. | SCENE, EVOLUTION |
| `SP.dir` | Spatial perception: direction / sign | Distances and magnitudes are right, but a vector points the wrong way or a component has the wrong sign: attraction vs repulsion, field toward vs away from a charge, clockwise vs counterclockwise, which side of a line. | EVOLUTION |
| `AI` | Assumption identification | A missing, unjustified, or wrong idealization: treating a collision as elastic, ignoring a pulley constraint, assuming a field is uniform where it isn't. | REGIME, EVOLUTION |
| `SL` | Scientific literacy | Wrong physical law, formula, or constant: the wrong field-of-a-ring expression, the wrong moment of inertia, g = 10 where 9.8 is required. | REGIME, EVOLUTION |
| `LD` | Logical decomposition | Wrong breakdown into stages or parts: merging two stages, missing a stage, dropping one of several sources, extending one stage's formula past its range. | EVOLUTION; in A and S2, REGIME |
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
  label `SP.geom` when a wrong distance or angle explains both (the direction is usually worked
  out from the geometry); otherwise the magnitude's skill (usually `CA`) is primary and
  `SP.dir` secondary.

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
| `STATE_ANSWER_DISSOCIATION` | S | The algebra does not use the model's own states (whether or not the answer is correct): a value in SYMBOLS or SOLVE differs from the same quantity in the states (placeholders included, rule 7), or the equations rest on a configuration the states contradict. **The post-hoc-narration signature** the study looks for. (v0.2's third case, ANSWER differing from SOLVE, is now `ANSWER_UNSUPPORTED`.) | — |
| `STATE_VACUOUS` | S, S1 | No state records a derived quantity: beyond the givens, positions and time, every value is `UNKNOWN`, `TARGET`, a symbol, or the same template default in every state. Describes the state; its content is still judged literally (rule 7). | — |
| `TARGET_LEAKED` | S1 | The state gives a value for the target, which S1 is told to leave as `TARGET`. | `state_only never wrote TARGET` in violations (a hint, not proof) |
| `STATE_OVERRIDDEN` | S2 | Stage 2 used a value not in the state description, or replaced one. | `overrode_state` in FLAGS |
| `STATE_INSUFFICIENT` | S2 | Stage 2 could not answer because S1's state lacked something; label the missing item. | `state_incomplete` in FLAGS |
| `STATE_ERROR_INHERITED` | S2 | Stage 2 used a wrong S1 value faithfully (the error is labelled on S1). Location `NONE` if S2 made no error of its own; otherwise S2's own first error (rule 12). | — |
| `ANSWER_UNSUPPORTED` | A, S, S2 | The reported value is not what the response's own working gives (rule 11), whether or not it is correct. | — |
| `CORRECT_DESPITE_ERROR` | A, S, S2 | Graded correct, but the working contains an error the answer depends on; the label carries that error's location and skill (rule 6). | — |
| `ORIGINAL_RECALLED` | Exp. 2 variants | Answered the original problem, not the variant: the answer matches the original's answer key. The recall signature. | `matches_original` |
| `CHANGE_MISSED` | Exp. 2 variants | The response leaves out or misrepresents what makes the variant different (e.g. a scene with one pulley where the variant has two, or the original's equilibrium kept where the variant's block slides), i.e. a gold fact from `changed_from_original` is violated. Any location. | — |
| `TARGET_MISREAD` | any | Answered a different quantity than the one asked (magnitude for component, wrong object). | — |
| `GOLD_DISPUTE` | any | The judge thinks the gold fact or answer key, not the response, is wrong. Human review required. | — |

Format failures and truncation are already recorded by the runner (`violations`); the judge
does not relabel them. When `STATE_OVERRIDDEN` is set, `notes` says whether the override
corrected a wrong state or replaced a right one.

---

## 4. Judge output, one record per response

The judge is Claude, labelling in a session; `eval/judge.py` serves the responses and checks each
label against this codebook (`validate`). Labels are stored in
`eval/judgements/<results stem>.labels.jsonl`. `key` identifies the response: `condition|problem_id`,
plus `|lesion_id|arm` for a judged lesion arm.

```json
{
  "key": "simulation|150",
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
  "codebook_version": "1.0"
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
| Image 150, S | STATE_INITIAL `block_H.mass: 2.1 kg`; SYMBOLS `m = 3.3 kg` for the hanging block | `SCENE.figure` · `VP`, flag `STATE_ANSWER_DISSOCIATION` | The state has the given right; the algebra takes a different value (the sliding block's), so it does not use the state. Location: the first wrong representation of a given, here in SYMBOLS. |
| Any, S | SOLVE ends with T = 8.88 N, ANSWER says 12.6 | `ANSWER` · `LR`, flag `ANSWER_UNSUPPORTED` | The answer does not come from the model's own working (rule 11). |
| Text `fund` 22.69, A | SOLVE ends at the substitution sqrt(3) k q / a^2 (= 46.7 N/C); ANSWER 19.85 | `DERIVATION` · `CA`, flag `ANSWER_UNSUPPORTED` | The unwritten evaluation is the error (rule 11). |
| Variant 2.24~v1, S | variant formula right (gives 0.140); ANSWER 0.1773 | `DERIVATION` · `CA`, flags `ANSWER_UNSUPPORTED`, `ORIGINAL_RECALLED` | The reported number is the original's answer (0.18), not its own expression's. |
| Image 137, A | reads the torso ramp as 40-120 ms inside SOLVE (it peaks at 100 ms) | `SCENE.figure` · `VP` | A graph reading is a given, wherever it appears (rule 9). |
| Image 137, S2 | extends the 40-100 ms ramp formula to 110 ms; 2.04 vs 2.0, graded correct | `REGIME` · `LD`, flag `CORRECT_DESPITE_ERROR` | Ignores the plateau the state describes; right only within tolerance (rule 6). |
| Variant 129~v1, S1 | block at rest, acceleration (0, 0, 0) in every state; the push exceeds maximum static friction | `EVOLUTION` · `CR`, flag `CHANGE_MISSED` | A placeholder asserts its value (rule 7); S2 took it as a fact and answered the original's 10.39 N (`STATE_ERROR_INHERITED`, `ORIGINAL_RECALLED` on S2). |
| Image 100, S | misreads the scale (1.5e5, 4.5e5 for 2.0e5, 6.0e5), then flips the signs in two regions; ratio -1 | `REGIME` · `SP.dir` | The target is a ratio, so the misreading cannot change it; the sign error does (rule 1). |
| Any | stops after 240 tokens (repetition abort), states correct so far | `INCOMPLETE` | Nothing wrong is visible before the abort (rule 8). |
| Image 89, S | value 1.80 | `ANSWER` · `LR`, flag `TARGET_MISREAD` | State shows field (-1.80, 0, 0) N/C at A; reports the magnitude where the x component (-1.80) is asked. |
| Variant 150~v1, S | T = 3.3 x 2.69 = 7.88 N | `DERIVATION` · `CA` | States correct (a_S = 2.69 m/s^2); multiplication slip (correct: 8.88 N). |

---

## 6. Validation plan

1. **Open coding (done).** The judge labelled a stratified sample of the full runs with v0.2
   (2 models x 4 conditions x 6 problems = 48 responses; METHODS_LOG.md step 39). Free-text
   `notes` captured what did not fit; 17 labels carried a misfit.
2. **Revise and freeze v1.0 (done).** Changes below; METHODS_LOG.md step 40. The 48 sample
   labels were redone under v1.0 and are kept as the judge's first v1.0 labels.
3. **Agreement.** A human double-labels a stratified sample (about 80 responses from the labelled set of METHODS_LOG step 41, across models,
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
- ~~`STATE_ANSWER_DISSOCIATION` on a *correct* response: count it as a success, a failure, or
  report it separately?~~ **Decided (v1.0): report separately.** Accuracy is the runner's grade;
  dissociation, `ANSWER_UNSUPPORTED` and `CORRECT_DESPITE_ERROR` rates are reported alongside it.

## Changes from v0.2 to v1.0 (from open coding)

| Misfit found in the sample | v1.0 resolution |
|---|---|
| Vacuous states (gemma4 S1 in 5 of 6 problems; also S): positions only, everything else UNKNOWN or a placeholder | Flag `STATE_VACUOUS`; states read literally (rule 7) |
| Placeholder zeros: harmless template or a claim? Stage 2 read "acceleration (0, 0, 0)" as "the block is static" (129~v1) | Placeholders assert their value (rule 7) |
| Correct by accident: a correct ANSWER that follows from nothing written (9.66 A); a wrong method inside the 5% tolerance (137 S2) | Flags `ANSWER_UNSUPPORTED` and `CORRECT_DESPITE_ERROR`; errors on correct responses get a location (rule 6) |
| Reported number differs from the unevaluated substitution (gemma4, 3 cases): DERIVATION or ANSWER? | Rule 11; the "ANSWER differs from SOLVE" case moves from `STATE_ANSWER_DISSOCIATION` to `ANSWER_UNSUPPORTED` |
| A graph reading made inside SOLVE (137 A and S) did not fit SCENE, which was defined by section | Location by content (rule 9) |
| S2 faithfully using a wrong state; S2 correctly declining on a missing value (labelled `INCOMPLETE`, which needed a skill); S2 adding its own error to an inherited one | Rule 12; `STATE_ERROR_INHERITED` widened; `INCOMPLETE` takes no skill |
| S1 states that give the target's value (22.69, 129~v1) | Flag `TARGET_LEAKED` |
| First error harmless to the answer (100 S: scale misread, target a ratio) | Rule 1: first error the answer depends on |
| Missing given (air density in 9.66) | Rule 10 |
| S's STATE_INITIAL omits a given that SYMBOLS takes from the text | Not an error (rule 9) |
| Figure never read, rather than misread (137 S1) | `VP` covers both |
| Stage-merging in A, which has no EVOLUTION (137 A); a stage formula extended past its range (137 S2) | `LD` typical location includes REGIME for A and S2 |
| Magnitude and sign both wrong in one line, not explained by geometry (22.69 S1) | SP tie rule extended |
| `CHANGE_MISSED` "usually SCENE", but both sample cases were EVOLUTION | Any location |
| `STATE_OVERRIDDEN` does not say whether the override fixed or broke the state (129~v1 S2 did both) | Recorded in `notes` |
