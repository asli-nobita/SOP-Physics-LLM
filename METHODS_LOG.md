# Methods Log

A running record of each step taken on the dataset, prompts, evaluation pipeline and grading
materials: what was done, why, and what it is for. Newest entries at the bottom.

---

## 1. Expanded the problem pool beyond the 63 image problems

**What.** Considered the 312 text-only SciBench problems in `data/text_problems/` as well as
the 63 image problems.

**Why.** Many text problems also require building a mental picture of the physical setup (a
trajectory, a charge arrangement, a path on a cone). With no image, there is no perception
step, so any state the model writes down has to come from its own construction from the text.
That makes them a clean test of the research question.

**Aim.** A larger, more varied evaluation set for the simulation conditions, reported
separately from the image set: a wrong scene from an image is a perception error, while a
wrong scene from text is a construal error.

## 2. Tagged every text problem dynamic / spatial / plug-in

**What.** Read all 312 text problems and tagged each in `data/text_problems/tags.json`:
- `dynamic`: the system evolves in time or through stages.
- `spatial`: a fixed configuration has to be constructed.
- `plug-in`: a single formula or lookup, with nothing to picture.

Each tag has a one-line reason and a confidence level.

**Why.** A state representation can only help or hurt when there is a state to represent.
Plug-in problems would dilute any simulation effect.

**Aim.**
- Run the simulation study on `dynamic` and `spatial` items only.
- Keep `plug-in` items as a comparison group where S − A should be about 0.
- Report dynamic and spatial separately, since they test different claims: temporal simulation
  vs compositional state-building.

## 3. Removed non-physics and incomplete problems

**What.**
- Deleted `stat.json` / `stat_sol.json`: it is a probability-and-statistics textbook, not
  statistical mechanics.
- Removed 6 problems that depend on information the file doesn't contain: `class` 2.18,
  2.18 B., 2.20; `thermo` 4.33; `matter` 56.1, 66.1.

**Why.**
- `stat` cannot test physical simulation.
- Missing-context problems can't be answered from what the model is given, so failures there
  would say nothing about reasoning.

**Aim.** A clean pool: 234 text problems, of which 68 are in the study (38 dynamic, 30 spatial).

## 4. Wrote gold facts for the 68 text problems

**What.** `data/text_problems/gold_facts.json`. For each problem:
- `scene`: what the setup contains.
- `evolution`: intermediate states or construction steps.
- `target`, `answer` and `notes`.

Facts don't depend on which coordinate frame the model chooses. Values were checked against
the answer key, using numerical integration where needed.

**Why.** Grading state quality response by response (about 1,600+ responses) is too much work
by hand. Writing the reference once per problem makes the cost grow with the number of
problems, not responses.

**Aim.**
- An LLM judge compares each model's `### SCENE` and state blocks against these facts and
  labels construal (scene) vs evolution errors.
- Validate the judge against about 150 hand labels (report Cohen's kappa) before trusting it
  on the rest.

**Dataset issues found:** `fund` 3.01 unit is km, not m; `matter` 2.1(a) states g = 8.91 (the
answer key uses 9.81); `class` 9.22 B. `answer_latex` doesn't match the question.

## 5. Tagged and wrote gold facts for the 62 image problems

**What.**
- `data/image_problems/tags.json` and `data/image_problems/gold_facts.json`, using the same
  format as the text set, plus `image_needed` (does the figure hold information the text lacks?).
- Folder 106 excluded: an ELISA probability table, not physics.
- Split: 17 dynamic, 37 spatial, 8 plug-in; 26 of 62 have `image_needed: true`.

**Why.**
- Same reason as step 4: scene facts here grade perception.
- `image_needed` matters for the sufficiency test: where the text already contains everything,
  S2 ≈ S is guaranteed and says nothing about the state.

**Aim.**
- Perception-error labels for the image set.
- Report sufficiency results split by `image_needed`.
- Several items have a specific perception trap noted (93 cube position, 135 opposite
  angular momenta, 110 bead position).

**Dataset issue found:** folder 96 answer stored as 1.02 without its 10^5.

## 6. Setup/question split for the stage-2 (answer-from-state) message

**What.** For each of the 130 study problems, wrote a `question` stem in
`data/question_split.json`. It states only what is asked and in what form (component or
magnitude, unit-vector notation, sign convention). All givens are removed: numbers, positions,
and relational facts such as "between the rings" or "same radius". Stage 2 receives this stem
plus the state, instead of the full problem text.

**Why.**
- In the two-stage pipeline the state is meant to be the only channel from the problem to the
  answer.
- When stage 2 also sees the full problem text, every given that appears there is a second
  channel:
  - **Sufficiency:** S2 can succeed with an incomplete state by re-reading the text.
  - **Lesioning:** a corrupted state value can be silently repaired from the text, so
    "answer unchanged" would wrongly look like a decorative state.
- This was always true for text problems. It is also true for image problems: their text
  carries the numbers even when the figure carries the layout.

**Aim.**
- Make the state the only route to the givens, so a correct S2 answer means the state was
  sufficient.
- A corruption that doesn't propagate then means the state was not used, rather than repaired.

**Rules used for the stems.**
- Keep what defines the target and the answer's form: quantity, component vs magnitude,
  sign convention, "in units of L".
- Keep entity names exactly as in the problem, so stage 2 can match them to state keys.
- Replace target locations and target conditions with "the specified point / value / time"
  (e.g. "at r = 12.0 cm", "a pressure of 1.8 atm", "at the poles"). Otherwise a corrupted
  location in the state could be repaired from the question.
- The unit line ("The unit of the answer is ...") is still appended by the runner: it fixes
  the answer format and is not a given.

**Check.** A script confirmed the 130 stems match the 130 gold-fact problems exactly, and that
no number survives in any stem apart from entity labels ("particles 1 and 2").

**Open decisions.** Resolved in step 7, except whether to re-run the pilot.


## 7. Put the question-only stage 2 into effect; fixed problem 96's answer

**What.**
- `data/image_problems/problem/96/data.json`: the unit is now `$10^5 \mathrm{~N} / \mathrm{C}
  \hat{\mathrm{j}}$`, so the runner scales `answer_number` 1.02 to 1.02e5 N/C. The upstream
  copy in `scibench/` is left untouched.
- `prompts/system_answer_from_state.txt`, TASK block only:
  - stage 2 sees only a question; every given is in the state;
  - "the specified point / value / time" means read it from the state;
  - removed "contradicts the problem text", since there is no problem text any more.
  - Protocol rule `state_conflict` now refers to the question instead of the problem text.
  - The 17-line invariant core is unchanged.
- `eval/run_pilot.py`:
  - stage 2 sends the question stem plus the unit line, then the state;
  - it raises an error rather than falling back to the full text when a stem is missing;
  - before any call, the runner checks that every selected problem has a stem;
  - records are tagged `stage2_input: question_stem`.
  - The self-test checks all of this, plus the 96 ground truth.
- `prompts/README.md`: the two-call pipeline description now matches.

**Why.**
- Step 6 wrote the stems; without these changes the runner would still send the full problem.
- Problem 96 would have marked every correct answer wrong: the key is 1.02e5 N/C, but the file
  stored 1.02 with no power of ten.

**Aim.** Sufficiency and lesioning results from the two-stage pipeline can now be read as
designed: the state is the only route from the problem to the answer.

**Consequence.** Two-stage results collected before this change are not comparable with later
ones, because stage 2 then also saw the problem text. Earlier pilot results in `eval/results/`
should be treated as superseded for S2 and lesioning.

**Found, not fixed.** `strip_power` leaves a trailing `$` on units written as `$10^n ...$`
(e.g. the 96 unit shows as `\mathrm{~N} / \mathrm{C} \hat{\mathrm{j}}$`). This was already the
case before this step and affects the unit line in every condition.

## 8. Fixed the stray `$` in units shown to the model

**What.**
- `strip_power` in `eval/run_pilot.py` now drops the unpaired `$` left after removing a
  `$10^n` prefix. The exponent extraction (mirroring SciBench's `remove_not()`) is unchanged.
- Self-test cases added.

**Why.**
- 10 of the 63 image units (e.g. folders 91, 92, 94, 96, 108, 116) were shown to the model as
  `\mathrm{~N} / \mathrm{C}$`.
- A malformed unit line is noise in every condition and could nudge the model toward an
  unexpected answer format.
- Step 7 said this affected most units; it affects these 10.

**Aim.** A clean unit line, identical in form across problems and conditions. Grading is
unaffected because it depends only on the exponent.

## 9. New pilot: 3 text + 3 image problems with structural counterfactuals

**What.**
- `eval/pilot_problems.json` now holds six problems, all already in the study set with gold
  facts, on six different topics:

  | id | problem | topic | intervention |
  |---|---|---|---|
  | T1 | `class` 2.24 | friction, two-stage energy | run-out becomes a 5.0 deg uphill slope |
  | T2 | `fund` 21.65 | charge sharing | sphere C touches B before A (order reversed) |
  | T3 | `class` 2.26 | spring + momentum | spring's far end on a free 2 kg block, not a wall |
  | 150 | `fund` 5.03 | Newton's laws, constraints | movable pulley added under the hanging block |
  | 128 | `fund` 11.06 | angular momentum | second cockroach crawls rim to 0.8R (invariance test) |
  | 139 | `fund` 12.02 | torque, static equilibrium | cable anchored 1.0 m higher, no longer horizontal |

- `data/cf_gold_facts.json`: for each intervention, the CF answer, `changed` and `unchanged`
  lists, and scene/evolution facts for the changed situation. All six answers were recomputed
  by script (originals reproduced as a check).
- `eval/run_pilot.py`:
  - loads text problems (no image) as well as image problems;
  - grades CF responses against the CF answer;
  - records `set` and `matches_original`;
  - refuses to run CF on a problem with an intervention but no CF answer.
  - Self-test extended.
- `eval/review.py` no longer shows a broken image for text problems.

**Why.**
- **Structural, not numerical, interventions.** The previous interventions (except 150's) only
  changed a number ("160 kg instead of 80 kg"). That tests whether a model can rescale an
  answer, which needs no physical picture.
- **What the new ones require.** A structural change (extra pulley, different contact order,
  re-anchored cable) forces the model to rebuild the physical situation. For image problems it
  must edit the drawn scene mentally, since no new figure is given.
- **128 is an invariance test with a physical change.** The setup changes but the moment of
  inertia does not, so a model that pattern-matches "mass moves outward, disk slows" fails.
- **Every new quantity is specified** (pulley masses, anchor height, slope angle), so each
  changed problem has exactly one answer.
- **CF answers are needed.** The README's label-free CF metrics (direction, scaling rules) do
  not cover structural changes. With computed answers, CF can be graded for correctness, and
  the `changed`/`unchanged` lists let the judge check the model's DELTAS section.

**Bug fixed: CF was graded against the original answer.** `run_one` compared every
non-state-only response with `problem.answer`, including CF. A correct CF answer could only be
marked correct if it equalled the original answer: never for "mass doubled", always for an
invariance item. Any CF accuracy in earlier `eval/results/` files is therefore meaningless.
`matches_original` now separately flags responses that just repeat the original answer (the
"ignored the intervention" signature).

**Aim.**
- Check, on six problems, that:
  - the formats are followed;
  - the interventions read unambiguously;
  - text problems run end to end;
  - CF is graded correctly.
- This tests the pipeline, not model ability: six problems say nothing about accuracy.
- Before running all 130 problems, the runner still needs a problem list beyond the pilot
  file.

## 10. Error codebook v0.1 drafted (`eval/codebook.md`), under review

**What.** A three-axis labelling scheme for the LLM judge:
- **A. Location of the first error**, the primary axis: SCENE (split into `.figure` =
  perception and `.text` = construal), REGIME, EVOLUTION, DERIVATION, ANSWER.
- **B. Skill**: SciBench's skill categories minus code conversion, plus visual perception.
- **C. Protocol flags** for failures specific to our conditions: state-answer dissociation,
  state overridden or insufficient, intervention ignored or misapplied, target misread,
  gold dispute.

Each label requires a quoted evidence line and the gold fact it violates.

**Why.**
- **Location first.** The research question is where errors originate (in the picture of the
  problem, or in its evolution). The state protocol makes that location close to mechanical
  to read off.
- **SciBench's skills second.** Reusing them keeps the error profile comparable with published
  work and avoids an ad-hoc taxonomy. Making them secondary keeps the paper's framing its own
  (see the discussion of similarity to SciBench).
- **First error only**, because errors cascade.
- **Quoted evidence**, so labels can be checked.
- **`GOLD_DISPUTE`**, because the gold facts and the judge may be the same model.

**Aim.**
- Open-code the pilot responses with v0.1, revise, then freeze v1.0 before the full run.
- Validate against about 150 human double-labels: report kappa per axis and per flag.

**Open.**
- Keep REGIME separate from EVOLUTION?
- Split SP into geometry vs direction/sign?
- How to count a correct answer that does not follow from the model's own state?
- The SciBench category descriptions are paraphrased and must be checked against the paper
  before citing.

## 11. Codebook review: REGIME and EVOLUTION stay separate

**What.** Kept `REGIME` (choosing which laws and idealizations apply) and `EVOLUTION`
(applying them through the states) as separate location codes in `eval/codebook.md`.

**Why.** They are different failures: picking the wrong physics vs mis-simulating with the
right physics. Merging them early would lose that distinction before there is data showing
whether it is worth keeping.

**Aim.** Revisit after the pilot. If REGIME collects too few labels to analyse, merge it then
and record the merge here.

## 12. Codebook review: spatial perception split into geometry and direction

**What.** In `eval/codebook.md`, the skill code `SP` became two codes:
- `SP.geom`: the spatial layout is wrong (a distance, angle, lever arm or position);
  magnitudes are off but directions are right.
- `SP.dir`: magnitudes are right but a vector points the wrong way or a component has the
  wrong sign.

Also added:
- a decision rule: compare a contribution's magnitude and direction with the gold facts; if
  both are wrong in the same line, label `geom`;
- a contrast example on image 92;
- relabelled worked examples 135 and `fund` 21.19 as `SP.dir`.

**Why.**
- The two point at different weaknesses. `SP.geom` is a failure to build the spatial picture,
  the closest proxy in the data for the imagery the research question is about. `SP.dir` is
  mostly sign conventions, which can fail with a correct picture.
- A single code would hide which of the two a model struggles with.
- Direction/sign errors are expected to be common in the electrostatics-heavy image set, so
  they need their own count.

**Aim.** Report `SP.geom` and `SP.dir` separately. Sum them only when comparing with SciBench's
single spatial-perception category.

## 13. Two experiments; counterfactual condition retired; lesions implemented

**What.**
- **Study reorganised into two experiments** (`EXPERIMENTS.md`):
  - **Experiment 1**, original problems: is the state accurate, and is the answer derived from
    it?
  - **Experiment 2**, physics-modified variants: can the model build a scenario it cannot have
    memorized?
- **Counterfactual (CF) condition retired.** Its prompt moved to `prompts/retired/`; runner
  support removed.
- **CF items became Experiment 2 variants.**
  - `data/variants/variants.json`: 6 standalone variants, id `<original>~v1`.
  - `data/variants/gold_facts.json`: the former `data/cf_gold_facts.json`, re-keyed.
  - Image variants reuse the original figure, and their text states what differs.
- **Lesions implemented for Experiment 1.**
  - `data/lesions.json`: one given changed per pilot original, with the implied answer
    precomputed by script.
  - `eval/run_pilot.py --lesion-from <results>`: truncates each S1 state after REGIME and runs
    stage 2 twice (control: unchanged; lesioned: one given changed). Records
    tracked / unchanged / other.
- **Problem ids.** Text `source:problemid`, image folder number, variant `<id>~v1`.
- **Pilot file.** Now 6 originals + 6 variants; `--experiment 1|2` selects.
- **Runner records** `set`, `experiment`, `variant_of`, and `matches_original` for variants.
- **Codebook updated:** CF flags replaced by `ORIGINAL_RECALLED` and `CHANGE_MISSED`; lesion
  outcomes are graded automatically.
- **Docs updated:** `prompts/README.md`, `state_schema.md`, `README.md`, `eval/README.md`.

**Why.**
- **CF overlapped with the main question.** The original problem already tests
  scenario-building. CF added information only as a memorization control, and a standalone
  modified problem does that more cleanly: there is no original in view to anchor on, and every
  condition runs on it.
- **The lesion and the variant measure different things, by design.**
  - A lesion is a *numeric* change whose effect follows from physics the model has already done
    correctly. Failing to track it can therefore only mean the state was not used.
  - A variant is a *structural* change that needs new physics. Failing it means the model could
    not build the new scenario.
  - Merging the two would make a failure uninterpretable.
- **Truncation after REGIME, plus a control arm.** Values computed from the givens would
  contradict a changed given. The control shows stage 2 can solve from the truncated scene, so
  a lesion failure is not just a truncation failure.
- **No figure redrawing.** It doesn't scale. Keeping the original figure also keeps the input
  modality identical between an original and its variant, so the paired accuracy drop isolates
  the physics change.
- **T2 lesion changed.** The first choice, C's charge Q/2 → Q, gave an implied answer of exactly
  twice the original, guessable by naive rescaling. Q/2 → Q/4 gives ratio 0.625, which needs
  the contact sequence redone.

**Aim.**
- **Experiment 1** reports state accuracy (perception / construal / regime / evolution),
  S − A, sufficiency, and lesion outcomes.
- **Experiment 2** reports the paired original→variant accuracy drop (the contamination
  estimate) and the recall rate.

**Checks.**
- Self-test passes: variants load and are graded against their own answers; every variant's
  answer differs from the original's beyond tolerance; lesions change exactly one unambiguous
  given and refuse ambiguous ones; every lesion changes the answer beyond tolerance.
- Dry runs build 36 pilot requests and the lesion requests. On fake states, the lesion mode
  changed the right value in two and skipped an ambiguous third.

**Consequence.** CF results in earlier `eval/results/` files are superseded. They were also
graded against the wrong answer before step 9.

## 14. Fixed truncated and empty responses from Ollama models

**What was wrong.** In the first full pilot run (`pilot_ollama_gemma4_20261002_150759.json`):
- simulation and state-only responses stopped mid-line;
- many responses were empty, with no error recorded.

Diagnosis (one problem, `139~v1` simulation):

| Setting | Visible output | Hidden reasoning | Prompt + output tokens | End |
|---|---|---|---|---|
| default | 0 chars | 5,535 chars | 2,198 + 1,898 = 4,096 | length |
| thinking off | 4,910 chars, cut mid-equation | 0 | 2,196 + 1,900 = 4,096 | length |
| thinking off + `options.num_ctx` via the OpenAI-compatible endpoint | 4,539 chars, no ANSWER | 0 | 4,096 | length |

Two causes, stacked:
1. **Thinking on by default.** gemma4 ships with it on, and its hidden reasoning used up the
   output budget. That produced the empty responses.
2. **A 4,096-token context window** (prompt + output), the Ollama server default. The prompts
   alone are about 2,200 tokens. Ollama's OpenAI-compatible endpoint silently ignores a
   per-request context size, so the runner's 4,000-token output cap was never reachable.

The default results file kept no `finish_reason`, so neither cause was visible on disk.

**What changed (`eval/run_pilot.py`).**
- The Ollama backend now uses the native `/api/chat` endpoint, with `think: false` and
  `options.num_ctx` (default 16,384; flags `--num-ctx` and `--think`).
- Every saved record now keeps `finish_reason`, the token counts, and any hidden-reasoning
  size.
- A response with hidden reasoning gets a compliance NOTE, per the parity rule in
  `prompts/README.md` that native reasoning must be off or recorded as a covariate.
- The self-test checks the native payload and response parsing.

**Verified.** The same request now completes:
- `finish_reason: stop`, 1,331 output tokens, no hidden reasoning;
- all sections present, including ANSWER.

**Consequences.**
- The 2026-10-02 gemma4 pilot file is invalid and must be re-run. Earlier Ollama results from
  thinking models are suspect for the same reason.
- OpenRouter is unchanged: hidden reasoning there is now recorded and flagged, but not switched
  off; that is model-specific.

**Remaining compliance issues seen in the verified response** (format, not truncation):
- LaTeX used despite the writing rules;
- the trailing "The answer is <x>" line missing.

Both are recorded as violations by the runner. Watch them in the re-run.

## 15. Verified SciBench's power-of-ten convention; answer parser now reads "× 10^n"

**What was checked.** Whether our problems expect the mantissa as the answer, with the
exponent in the unit.
- **Storage:** yes. `answer_number` is the mantissa and the unit carries the exponent (e.g.
  `4.68`, unit `10^{-19} N`).
- **Evaluation:** no. SciBench's evaluation (`scibench/eval/eval_zero.py:88-99`, same in
  `eval_few.py`) does three things:
  - `remove_not()` strips the power from the unit, so the model is told only the base unit
    ("The unit of the answer is N");
  - `cal_not()` scales the stored answer to the full value;
  - the model's output is converted by `parse_not` → `cal_not`.
- So the model is expected to give the **full value**, e.g. `4.68 \times 10^{-19}`.
- Our runner already matches this: `strip_power` = `remove_not`, and the ground-truth
  scaling = `cal_not`.

**What changed.**
- **Gap found:** `extract_answer` kept only the mantissa of answers written as
  `1.75 \times 10^{-19}`, `1.75 x 10^-19`, `1.75 × 10^-19` or `1.75*10^-19`. SciBench's
  grader reads these correctly.
- **Fix:** new `parse_number` / `SCI_RE` in `eval/run_pilot.py` read the power of ten, in both
  `ANSWER.value` and the trailing "The answer is" line. Self-test cases added.

**Why.** Grading must match SciBench's, or our accuracies are not comparable with theirs. A
model writing a correct full value in "× 10^n" form would have been marked wrong.

**Effect on the 2026-10-02 gemma4 run: none.** Re-grading changed no prediction. gemma4
wrote bare mantissas (`value: 1.75`, unit N, after computing 1.754 × 10⁻¹⁹ N in its working).
That is a genuine reporting error under SciBench's own protocol, labelled `ANSWER` in the
codebook.

**Open.** Whether to make the ANSWER template say "the full value, including any power of
ten". This is consistent with SciBench, which shows only the base unit and expects the full
value, and is not a change of protocol.

## 16. ANSWER template now asks for the full value, including any power of ten

**What.** Changed two lines in the ANSWER section of `system_algebraic.txt`,
`system_simulation.txt` and `system_answer_from_state.txt`:
- `value: <number only, no unit>` →
  `value: <the full number, including any power of ten, e.g. 1.75e-19 and never 1.75 alone; no unit>`
- `The answer is <number only>` → `The answer is <the same full number>`

The 17-line invariant core is unchanged (all four md5 hashes still match). The retired CF
prompt was not edited. Self-test passes.

**Why.**
- In the 2026-10-02 gemma4 pilot, the model computed full values (e.g. 1.754 × 10⁻¹⁹ N) but
  wrote only the mantissa in ANSWER, reading "number only" as permission to drop the power of
  ten.
- SciBench's own protocol shows the model the base unit only and expects the full value
  (step 15), so this clarifies the existing protocol rather than changing it.

**Aim.** Stop correct answers being lost at the reporting step, a failure that would
otherwise concentrate in electrostatics, where answers span many orders of magnitude.

**Consequence.** Responses collected before this change used the old template. Re-run the
pilot before comparing ANSWER-location error rates.

## 17. Paper draft started: abstract and introduction (`paper/`)

**What.**
- `paper/main.tex`: abstract and introduction for a NAACL submission, in the official ACL/ARR
  template (`acl.sty`, `acl_natbib.bst` from github.com/acl-org/acl-style-files; two columns,
  Times, `review` mode = anonymized and line-numbered).
- `paper/references.bib`: 44 entries. The 39 arXiv entries were generated by script from arXiv
  metadata (full author lists), with venues checked by hand; the 5 cognitive-science entries
  were checked against Crossref. DeepSeek-R1 cites the Nature version (different title from
  the arXiv one).
- Results, model counts, the number of variants and the release URL are red `\tbd{}`
  placeholders. The protocol's working name is the `\ours` macro (`PhysState`).

**Why.**
- The framing (four falsifiable criteria, lesions, variants, verbosity-matched control) is
  settled even though the full run is not, so the introduction can be written now.
- Every claim about prior work cites a source, and every number quoted from a paper was
  checked against that paper's abstract or text (e.g. SciBench 43.22% overall and 13.8%
  multimodal; UGPhysics 49.8%; PHYBench 36.9% vs 61.9% human).

**Aim.** A citable, compilable starting point; remaining sections are stubbed as comments in
`main.tex`.

**Open.** Final title and protocol name; the overview figure (Figure 1 is a placeholder box);
whether to cite newer model results than those reported in the benchmark papers.

## 17. OpenRouter rate limits (HTTP 429): clearer errors, real back-off

**What happened.** Runs with `google/gemma-4-31b-it:free` on OpenRouter failed with
`HTTP 429 ... "Provider returned error"`. Both 2026-10-06 results files hold no records. The
key reports `is_free_tier: True` (no credits purchased). Two limits apply:
- OpenRouter's caps for free-tier accounts on `:free` models: per minute and per day. A full
  pilot is 48 requests, plus 12 for lesions.
- The upstream provider throttling shared free capacity ("Provider returned error").

**What changed (`eval/run_pilot.py`).**
- `describe_http_error`: error records and retry messages now include the upstream
  `provider_name` and its raw message. Before, they were cut off before the part that says who
  refused and why.
- On a 429 the runner honors `Retry-After`, otherwise waits at least 20 s. Before, it retried
  after 3 s and 6 s. Attempts raised from 4 to 6.
- Tested with simulated 429 responses; self-test passes.

**Why.** Retrying a rate limit after a few seconds just burns more of the quota, and a cut-off
message made the cause undiagnosable.

**Guidance.**
- Free models are fine for format checks, but unreliable for full runs.
- For real runs use a paid model id (same name without `:free`), or buy credits to lift the
  free-tier caps.
- Use `--sleep` to space out calls, and `--problems` / `--experiment` to split a run.

## 18. Lesions now run by default after the pilot

**What.**
- `eval/run_pilot.py` now runs the Experiment 1 lesions automatically once a pilot run
  finishes, on that run's own stage-1 states. New flag `--no-lesions` skips them.
- `--lesion-from <file>` remains, for lesioning an older results file.
- Lesions are skipped with a note when there is nothing to lesion: a dry run, `two_stage` not
  among the conditions, or no problem with a lesion spec.
- The model is verified once per run, not again before the lesions.
- Tested end to end with mocked model calls: the default run lesioned problem 150 (2.1 → 4.2
  kg); `--no-lesions` stopped after the pilot.

**Why.** Lesions are part of Experiment 1, not an optional extra. As a separate step they
were easy to forget, and they could be run against the wrong results file. Run together, the
lesions always use the states from the same run, model and prompt version.

**Aim.** Every pilot run yields lesion results without extra steps.

## 19. SCENE must hold every given (fixes the lesion inputs)

**What was wrong.** In the first lesion run (`lesion_ollama_gemma4_20261007_092743.json`, on
`pilot_ollama_gemma4_20261006_220638.json`), every **control** arm failed: the truncated state
was unsolvable before any lesion. Rebuilding the stage-2 inputs showed two causes.

1. **Design flaw (4 of 6 problems).** The lesion keeps FRAME + SCENE + REGIME, assuming SCENE
   holds all givens. But the schema placed stated initial conditions in STATE_INITIAL (its own
   worked example put "released from rest" there) and the order of events in EVENTS, so the
   truncation dropped real givens:
   - `class` 2.24: started from rest, stops at the end;
   - `class` 2.26: the initial speed of 4.0 m/s (stage 2 then invented a 1 m drop);
   - `fund` 21.65: B = −Q/4 and the order of contacts;
   - 128: 0.800R and 1.50 rad/s (lesion skipped).
2. **The model's stage 1 (2 of 6).** gemma4 never wrote down the figure's setup:
   - 150: how the bodies connect; the scene was filled with placeholder zeros, including
     acceleration 0, so stage 2 concluded T = 0;
   - 139: the cable's height and the attachment points.

   These are genuine sufficiency failures, which the control arm correctly excludes.

**What changed.**
- `system_simulation.txt` and `system_state_only.txt`, below the invariant core:
  - the SCENE template gains `given.<object>.<property>` (stated initial and final conditions)
    and `sequence:` (the order of events);
  - new rules: SCENE must contain every given, enough to solve from FRAME + SCENE + REGIME
    alone, including the geometric relations and connections between bodies; numbers with
    units (symbols only where the problem gives none); each given number once; no
    placeholders.
- `system_state_only.txt`: its TASK said stage 2 receives "the problem text and your output".
  That has been wrong since step 7; it now says stage 2 gets only the question and the output.
- `prompts/state_schema.md`: new section "SCENE holds every given"; worked examples updated
  (`given.block.initial_velocity`, `sequence: none`).
- `prompts/README.md`: the lesion protocol states this dependency.
- Self-test: both state prompts must carry the rule, and the state-only prompt must say stage
  2 sees only the question.
- Invariant core unchanged in all four prompts.
  - A Python rewrite briefly gave two files `\r\n` line endings, which changed their core
    hashes; restored to `\n`, and all four hashes match again.

**Why option B (givens in SCENE) and not A (truncate later, keeping STATE_INITIAL and
EVENTS).** Starting states often contain values computed from the givens, e.g. 128's
`cockroach.angular_momentum: m (0.800 R)^2 (1.50)`. A lesion would then either contradict them
or find its number twice and be skipped. Option B also gives SCENE a clean meaning (the
problem's givens, while the states are the model's evolution), which makes scene grading
against the gold facts a fair check of whether the model captured the whole problem.

**Checked.** On a SCENE written to the new rule, the 128 lesion (skipped in the failed run)
applies: `given.cockroach.initial_radius: 0.800 R → 0.5 R`.

**Consequence.** Stage-1 outputs from before this change follow the old SCENE rule. The
2026-10-06 pilot and 2026-10-07 lesion results are superseded; re-run the pilot (lesions run
automatically after it).

## 20. Runner extended to the full 130-problem study set; cluster runs (2026-10-08)

**What.**
- `eval/run_pilot.py --set study` runs Experiment 1 on all 130 study problems (68 text, 62
  image): the problems in `data/question_split.json`, with `regime` and `image_needed` joined
  from the two `tags.json` files. `--set pilot` (the default) is unchanged.
- Every record now carries `regime` and `image_needed`, also in the default minimal log, since
  EXPERIMENTS.md reports every result split by both.
- `--resume <results file>` appends to an existing file and skips each (condition, problem)
  already done without an error. A stage-1 state already on disk is reused for its stage 2.
- Output files are named `study_<backend>_<model>_<stamp>.json` (pilot files keep `pilot_`).
- `eval/cluster/run_study.sh`: a SLURM batch script for the CSIS cluster. It starts a private
  Ollama server on the job's GPU (per-job port) and runs the study set on each model given,
  with `--full-log`.
- Cluster setup, as found on 2026-10-08:
  - GPUs (A100 80 GB) are reachable only through SLURM. The shared `faculty` account caps GPUs
    and allows 5 jobs per user, so all models run one after another in one job.
  - Ollama 0.40.0 and the model weights are in `/scratch/users/yashsinha/F20230673/`. That
    folder is NFS-shared with every compute node and has its own 100 GB quota. The home quota
    of the shared account is nearly full (945 of 999 GB).
  - Models are pulled on the login node: most compute nodes have no internet access.
  - First run: `gemma4:latest` (6.6 GB), SLURM job 12981.
- Self-test: all 130 study problems must load with a question stem and a regime.

**Why.**
- The pilot runner only read `eval/pilot_problems.json` (12 problems). The study set was
  already fully specified (question stems, tags, gold facts), so only loading was missing.
- A full run is 390 model calls per model (130 × algebraic, simulation, state_only →
  answer_from_state), hours on a local model. A killed job must not mean starting over.
- `--full-log` on the cluster: the console report of a detached job is easily lost, and
  compliance is re-checked from the file afterwards.

**Scope.** Experiment 1 only: variants exist for the 6 pilot problems, and lesions run
automatically only for those 6 (`data/lesions.json`).

## 21. Lesions and variants for all 122 static and dynamic problems, derived by script (in progress)

**What.**
- Every study problem tagged `dynamic` or `spatial` (122: 68 text, 54 image) gets one lesion
  (Experiment 1) and one physics-modified variant (Experiment 2). The 8 `plug-in` image problems
  are left out, as the design intends.
- New `data/derive/`: one module per topic with a solver per problem, plus `build.py`.
  `build.py` writes `data/lesions.json`, `data/variants/variants.json` and
  `data/variants/gold_facts.json`, merging by id; the 6 hand-written pilot entries are kept.
- Written in topic batches, each reviewed before the next. Batch 1 (Coulomb's law, 13
  problems): 10 lesions, 3 documented non-lesions, 13 variants.
- `data/lesions.json` gains `not_lesioned`: problems with no usable lesion, and why.

**Checks, run by `build.py` before anything is written.**
- Each solver must reproduce the SciBench answer key within 5%, through the runner's own loader
  and unit handling. A solver that cannot is not used for that problem's lesion or variant.
- Every lesioned and variant answer must differ from the original beyond 5%, so `unchanged`
  and `ORIGINAL_RECALLED` stay detectable.
- A variant's unit must carry the power of ten its `answer_number` assumes; every written
  variant is loaded back through the runner and must give the intended answer.

**Why.**
- Answers derived by hand for 232 items would be unauditable. A solver that reproduces the
  original is evidence that the setup was read correctly; the lesion and variant answers then
  come from the same code with one input changed. (The pilot's derivation scripts were not
  kept; these are.)
- Lesions are chosen so the new answer needs the physics redone, not just rescaled (the rule
  from step 13).
- **No lesion is better than a meaningless one.** Three batch-1 problems get none:
  104 and 121 have answers fixed by symmetry (0), which no single numeric change moves; 86's
  only given is a relation (L23 = L12) with no number for the runner to change.
- Lesion values that the model would write with a sign (e.g. -200 nC) are matched with the
  sign. If a model writes them differently, the runner skips the lesion as ambiguous rather
  than guessing.
- Variants avoid the textbook's own follow-up parts (e.g. 104's "one ion missing"), which a
  model may have memorized.
- A variant with more than one valid answer is restricted in its text until the answer is
  unique (82~v1: two zero-force points; the text names the interval).
