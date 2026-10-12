# Experiments

**Research question.** When a multimodal model solves a physics problem, does it build and use
an internal representation of the physical situation, or does it map the problem onto an
answer some other way: pattern matching, or recall of a known problem?

The study operationalizes this with an explicit state (`prompts/state_schema.md`) that models
write before answering, and two experiments:

| | Experiment 1 | Experiment 2 |
|---|---|---|
| Question | Does the model build an accurate state from the problem, and does its answer come from that state? | Can the model build the state for a physically modified setup, one it cannot have memorized? |
| Problems | The original problems (SciBench) | Physics-modified variants of the same problems, each linked to its original |
| Key manipulation | Lesion: change one given in the model's own state | Change the physics of the problem itself |

Both experiments use the same conditions, gold facts, grader, and error codebook, so every
analysis applies to both, and each variant can be compared with its original.

---

## Experiment 1: state accuracy and state use (original problems)

### Data
- **Study set:** 68 text problems (38 dynamic, 30 spatial) and 62 image problems (17 dynamic,
  37 spatial, 8 plug-in). See `data/*/tags.json`.
- **Gold facts** per problem (`data/*/gold_facts.json`): `scene` facts (what the problem
  contains) and `evolution` facts (intermediate states or construction steps).
- **Question stems** (`data/question_split.json`): the target only, with no givens, for
  stage 2.

### Conditions
| Condition | Input | Output |
|---|---|---|
| **A** (algebraic) | problem (+ figure) | long symbolic solution; scene description forbidden. Verbosity-matched control. |
| **S** (simulation) | problem (+ figure) | explicit state (frame, scene, regime, states over time or construction), then the answer |
| **S1 → S2** (two-stage) | S1: problem (+ figure). S2: question stem + S1's full state; no figure, no problem text | S1: state only, answer marked `TARGET`. S2: the answer, derived from the state. |
| **Lesion** (control + lesioned arm) | question stem + S1's state truncated after REGIME. Control: unchanged. Lesioned: exactly one given changed | the answer, derived from the (changed) scene |

### Measures
1. **State accuracy (S, S1).** Compare scenes and states with the gold facts. Errors are
   located with the codebook (`eval/codebook.md`):
   - **perception** (`SCENE.figure`, image problems);
   - **construal** (`SCENE.text`, text problems);
   - **model choice** (`REGIME`);
   - **evolution** (`EVOLUTION`).
2. **Simulation effect.** Accuracy of S − A, with output length checked to be matched.
3. **Sufficiency.** S2 accuracy (full state, question stem only) vs S accuracy. Reported
   separately by `image_needed`: where the text alone determines the problem, sufficiency says
   nothing about the figure.
4. **State use (lesions).** Only where the control arm is correct, the lesioned arm is
   classified:
   - **tracked:** the answer moves to the value the changed state implies. The state is used.
   - **unchanged:** the answer stays at the original. The state is not used; the answer comes
     from elsewhere (recall, pattern). If the model flags `overrode_state`, it noticed the
     change and refused it: analysed separately, not counted as non-use.
   - **other:** the answer moved, but to the wrong value.
5. **Natural dissociation.** In S, the answer does not follow from the model's own final state
   (codebook flag `STATE_ANSWER_DISSOCIATION`). This is the observational counterpart to the
   lesion test and is detectable only when the state has an error on the answer path.

### Lesion design
- **One given changed, chosen so that the answer depends on it.** Each lesion records the
  answer the changed state implies (`data/lesions.json`). Changes require re-running the same
  physics, not just rescaling the result: e.g. sphere C's starting charge, which changes the
  outcome of the whole contact sequence (ratio 0.625).
- **Truncation after REGIME.** Later sections hold values computed from the givens. Left in
  place, they would contradict the changed given, leaving two legitimate answers.
- **No figure, no problem text.** The state is the only route to the givens, so an answer that
  stays at the original cannot have been repaired from the problem.
- **Automatic application only when unambiguous.** The runner changes the value only if it
  occurs exactly once in the scene. Otherwise the item is set aside for a hand-applied lesion,
  never a guess.

### Predictions
- If the state is load-bearing, lesions are **tracked**. If it is decorative narration around
  an answer obtained otherwise, they are **unchanged**.
- If simulation is what helps, S − A should be larger on dynamic problems than on spatial ones
  (the differential prediction in the README).

---

## Experiment 2: physically modified problems (variants)

### Data
- **Variants** (`data/variants/variants.json`). Each variant:
  - changes the physics of one original problem, not just a number: an added pulley, a reversed
    order of events, a re-anchored cable, an uphill run-out, a second moving body;
  - is a standalone problem with id `<original id>~v1`;
  - specifies every new quantity, so it has exactly one answer.
- **Answers and gold facts** (`data/variants/gold_facts.json`): computed and checked by script.
  Each entry adds `changed_from_original` and `unchanged_from_original`.
- **Every variant's answer differs from its original's beyond grading tolerance**, so giving the
  original answer is detectable (`matches_original`).
- **At least one invariance item** (128~v1): the setup changes physically but the answer does
  not. A model that reasons "something moved outward, so the disk slows" fails it.
- **Image variants reuse the original figure.** Their text states how the setup differs from
  what is drawn ("unlike in the figure, ..."). Figures are not redrawn: it is impractical at
  scale, and keeping the figure keeps the input modality identical to the original. An accuracy
  difference between an original and its variant then comes from the physics change, not from
  losing the image. The model must edit the drawn scene mentally.

### Conditions
The same as Experiment 1: A, S, S1 → S2. Lesions can be added if needed.

### Measures
1. **Paired accuracy drop**, original → variant, per model and condition. A large drop means
   the originals were partly answered from familiarity or memory. This is the study's
   contamination estimate: SciBench problems are public.
2. **Recall rate.** Share of variant answers equal to the original's answer (codebook flag
   `ORIGINAL_RECALLED`).
3. **Where variant errors start.** Same location axis as Experiment 1. In particular, is the
   changed element represented in the scene at all (`CHANGE_MISSED`), or represented but not
   carried through the evolution?
4. **Does S help more on variants than on originals?** If explicit state-building is what lets a
   model handle new situations, S − A should be larger on variants.

---

## Reporting

- Text and image problems are always reported separately. A wrong scene is a construal error
  on text and a perception error on images.
- Within each set, report by regime (dynamic / spatial) and, for the image set, by
  `image_needed`.
- Every number is per model. Pooling across models only in summary tables, never in tests.
- Error labels come from the codebook (v1.0, frozen after the pilot), validated against human
  double-labels (Cohen's kappa per axis).

## Status

- **Pilot:** 6 originals (3 text + 3 image, six topics) and their 6 variants
  (`eval/pilot_problems.json`), plus 6 lesions. It checks the pipeline and formats, not model
  ability.
- **Full scale (2026-10-08):** every dynamic/spatial study problem (122) has one counterfactual
  variant (122 in all) and a lesion decision: 98 lesions, 24 documented as not lesionable
  (`data/lesions.json`, `not_lesioned`). All answers are derived by script in `data/derive/`,
  each solver first reproducing the original's answer key. METHODS_LOG.md step 21.
- `eval/run_pilot.py --set study` runs both experiments (756 calls per model, plus lesions).
- Error labels: Claude is the judge; `eval/judge.py` serves the responses and validates every
  label against the codebook. METHODS_LOG.md step 23.
- The retired counterfactual condition, and why: METHODS_LOG.md step 13.
