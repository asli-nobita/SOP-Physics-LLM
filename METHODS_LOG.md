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

## 21. Lesions and variants for all 122 static and dynamic problems, derived by script (2026-10-08)

**What.**
- Every study problem tagged `dynamic` or `spatial` (122: 68 text, 54 image) has a lesion
  decision (Experiment 1) and one counterfactual variant (Experiment 2). The 8 `plug-in` image
  problems are left out, as the design intends.
- **Totals:** 98 lesions (92 new + the 6 pilot ones), 24 problems documented as not lesionable,
  122 variants (68 text, 54 image; 116 new + 6 pilot).
- New `data/derive/`: one module per topic, each with a solver per problem and an `ITEMS` list,
  plus `build.py`, which checks everything and writes `data/lesions.json`,
  `data/variants/variants.json` and `data/variants/gold_facts.json` (merging by id; the 6
  hand-written pilot entries are kept). `show.py` prints a problem with its key and gold facts.
- Eight topic batches: `coulomb` (13), `fields` (21), `gauss` (17), `kinematics` (15),
  `energy` (11), `momentum` (19), `orbits` (7), `misc` (13).
- `data/lesions.json` gains `not_lesioned`: problems with no usable lesion, and why.
- `eval/run_pilot.py --set study` now runs both experiments: the 130 originals and the 122
  variants, 756 model calls per model (lesions follow automatically). The self-test checks that
  every dynamic/spatial original has exactly one variant and that each variant's answer differs
  from its original's beyond tolerance.

**Checks, run by `build.py` before anything is written.**
- Each solver must reproduce the SciBench answer key within 5%, through the runner's own loader
  and unit handling. A solver that cannot is not used for that problem's lesion or variant.
- Every lesioned and variant answer must differ from the original beyond 5%, so `unchanged`
  and `ORIGINAL_RECALLED` stay detectable.
- A variant's unit must carry the power of ten its `answer_number` assumes; every written
  variant is loaded back through the runner and must give the intended answer.
- **Gold text against the solver:** some number in each variant's evolution facts must equal the
  solver's answer within 1% (allowing SI prefixes). Added after it caught hand-written gold text
  that disagreed with the computed answer (2.30~v1 said 86.9 m, the solver 87.9 m; 21.71~v1 was
  off by 10^3). Coverage is reported at the end: 122/122.

**Why the 24 non-lesions.** No lesion is better than a meaningless one:
- answer fixed by symmetry, unmoved by any single number (104, 121, 21.71, 88, 105, 111, 112);
- no numeric given at all (86, 110, 114, 122, 9.36, 113);
- over-determined, so a single change makes the state contradict itself (22.73, 2.24 B, 9.34 B,
  9.66 B);
- every number shared by two givens, so the change cannot be applied unambiguously (102, 107,
  13.6, 6.14);
- answer insensitive at 5% (3.44: a ratio near 1; 69.3: the column moves the freezing point by
  0.07 K).

**Model fits recorded in the gold notes.**
- 9.64 B/C (rocket with constant-density drag): the keys (890, 950 km) are reproduced with an
  effective density of 1.5 kg/m^3 (884, 937 km); sea-level 1.29 kg/m^3 gives 955 and 1022 km.
  Lesion and variant answers use the same fit, so they are graded under the key's own model.
- 9.66 A/B use 1.2 kg/m^3 (134 m/s and 113 m vs keys 131 and 108); 10.18 uses first-order
  Coriolis (272 m vs key 260); 2.24 B uses the slope route (15.35 vs 15.6). All within 5%.

**Weaker lesions, kept and marked in their `why`.** A few lesions change the answer in
proportion to the changed given (4.06 turn time, 115 plate gap, 23.41 kinetic energy, 22.55
transit time, 2.6 B speed): they still test whether stage 2 reads its state, but the new answer
can be had by rescaling. Where a nonlinear lesion existed, it was preferred.

**Variant choices.**
- Each variant changes the physics, not just a number: a sign or position that moves the
  solution to another region, an added body or sheet, a different contact or sharing sequence,
  inelastic instead of elastic, a moving plate, a payload, a different lattice, a regime change
  (ice left unmelted, a car whose wheels move in antiphase, static friction overcome).
- Where a first choice failed a check, it was replaced, not loosened: 99~v1 (5.7% from the
  original), 9.66~v1 (gravity changed the answer by 4%), 145~v1 (the 10 deg bank needed negative
  lift at 28.6 m/s, so the limiting speed was raised to 35.0 m/s), the 9.64 payload (5000 kg moved
  part B by only 5.3%; 30000 kg used).
- Variants avoid the textbook's own follow-up parts (104 "one ion missing", 21.71 at 2.00R,
  88 at 2.00 mm, 97 at 5.00 R1), which a model may have memorized.

**Why.**
- Answers derived by hand for 232 items would be unauditable. A solver that reproduces the
  original is evidence that the setup was read correctly; the lesion and variant answers then
  come from the same code with one input changed. (The pilot's derivation scripts were not
  kept; these are.)
- Lesions are chosen so the new answer needs the physics redone, not just rescaled (the rule
  from step 13).
- Lesion values that the model would write with a sign (e.g. -200 nC) are matched with the
  sign. If a model writes them differently, the runner skips the lesion as ambiguous rather
  than guessing.
- Variants avoid the textbook's own follow-up parts (e.g. 104's "one ion missing"), which a
  model may have memorized.
- A variant with more than one valid answer is restricted in its text until the answer is
  unique (82~v1: two zero-force points; the text names the interval).

## 22. Paper: dataset section written (`paper/main.tex`, Section 2)

**What.**
- New Section 2, "The PhysState Dataset": source (SciBench), problem selection (textbooks,
  figure problems, text problems, regime tags, study set, `image_needed`), preprocessing
  (answers and units, answer-key errors, figures), then one subsection each for gold facts,
  question stems, lesions and counterfactual variants, with the selection criteria and the
  reason for each.
- Table 1: study-set composition (text/image × dynamic/spatial/plug-in). Lesion and variant
  counts are `\tbd{}` until step 21 is finished (16 lesions and 19 variants exist so far).
- Table 2: one problem (`class` 2.24, the skier) through every annotation: original, regime,
  gold facts, stem, lesion (run-out 70 → 140 m, mu 0.124), variant (5.0 deg uphill, mu 0.140).
- Introduction edited so that *given*, *gold facts*, *lesion* and *counterfactual variant* are
  each defined in one line at first use; "physics-modified variants" is now "counterfactual
  variants" throughout, matching Section 2.
- Abstract and introduction no longer say "four undergraduate physics textbooks" (see below).

**Why.**
- The user asked that every term be defined before it is used.
- "Counterfactual variant" ties Experiment 2 to Wu et al. (NAACL 2024), whose counterfactual
  task variants are the closest prior design.

**Facts checked while writing.**
- Against SciBench's paper (arXiv 2307.10635v3): 869 problems, 177 with figures, answers stored
  as value + LaTeX with a separate unit, 5% relative tolerance, all free-response.
- **Correction to README.md:** SciBench's `class` is Thornton & Marion, *Classical Dynamics of
  Particles and Systems* (not Morin), and `matter` is Atkins et al., *Physical Chemistry:
  Quanta, Matter, and Change* (not Chabay & Sherwood, *Matter and Interactions*). `thermo` is
  Engel & Reid. Two of the four retained books are therefore physical chemistry texts; the paper
  says so and gives the reason they are kept. README.md itself is not yet corrected.
- Recomputed from the data: study set by source fund 83, class 37, matter 8, thermo 2; figure
  size over the 62 study images median 486 x 327 px, smallest 143 x 106; 2 of them are JPEGs
  named `.png` (the third is in `problem_solution/`, which is not used).
- Image tags carry no justification or confidence (only the text tags do), so the paper does not
  claim one for every tag.

**Open.**
- Who wrote the tags and gold facts (and whether they were human-checked) must be stated in the
  paper, and in ARR's AI-use disclosure if an LLM was involved. The section currently says "we".
- Section 2 is about 2.7 pages; with an 8-page limit, preprocessing details, stem rules and the
  criteria lists are candidates for an appendix.

## 23. Judge script: Claude as the error judge (`eval/judge.py`)

**What.**
- The judge is Claude, working in a session, not a model called through an API. `eval/judge.py`
  handles everything around the labelling:
  - `next <results>`: shows the next unlabelled responses with what the judge needs: problem text
    (or the variant's), figure path, ground truth and prediction, gold facts (and, for a variant,
    what changed), the full response, and for stage 2 the stage-1 state it was given;
  - `validate <results>`: checks every label against the codebook (below);
  - `summarize <results>`: location x condition tables per set and experiment, skills, flags,
    regimes, and the list of `GOLD_DISPUTE`s for human review;
  - `packets <results>`: dumps all judge inputs as JSONL.
- Labels: `eval/judgements/<results stem>.labels.jsonl`, one record per response in the codebook's
  section 4 format, plus a `key` (condition | problem, and lesion id | arm for lesions).
- What is judged: every response with a raw answer, except lesion arms, which are graded
  automatically; only lesioned arms with outcome `other` are judged (codebook section 1).

**What `validate` enforces.**
- Exactly one label per judgeable response, and none for responses that do not exist.
- Codes from the codebook only; location allowed for the condition (no EVOLUTION in A; S1 has
  no DERIVATION or ANSWER; S2 has no SCENE, REGIME or EVOLUTION); SCENE.figure only on image
  problems; ORIGINAL_RECALLED and CHANGE_MISSED only on Experiment 2, and ORIGINAL_RECALLED only
  where the runner found the original's answer.
- Evidence quoted verbatim from the response (rule 0.2); gold_ref pointing at a gold fact that
  exists (rule 0.3); `correct` agreeing with the runner; location NONE on a wrong answer only with
  a flag; confidence in [0, 1]; the codebook version matching the codebook file.
- Tested on the 2026-10-07 gemma4 pilot file: a well-formed label passed, and a deliberately
  broken one was rejected on all seven faults.

**Why.**
- The user chose Claude as the judge. Without an API call there is no transcript of the
  judging itself, so the checkable parts of each label (codes, quotes, gold references) are
  enforced by script, and the labels are kept as data next to the results they describe.
- Self-preference: none of the models under test is a Claude model, so the codebook's
  section 6.5 check (a second judge for same-family models) does not apply.

**Open.** The codebook is still v0.1. Its own plan is to open-code the pilot responses, revise,
and freeze v1.0 before judging the full run; labels record the version, so v0.1 and v1.0 labels
are never pooled.

## 23. Paper: shorter abstract and introduction; new Related Work section

**What (`paper/main.tex`).**
- Abstract cut from about 270 to about 170 words (placeholders included): motivation, the
  question, the dataset, the four tests in plain words, then the findings placeholder.
- Introduction cut from about 1,450 to about 700 words: math progress vs the physics gap, the
  mental-simulation motivation, why final-answer accuracy cannot settle the question, the
  research question with one-line definitions (gold facts, given, lesion, counterfactual
  variant), findings placeholder, four contributions.
- New Section 2, Related Work, five short paragraphs: physics and science benchmarks; physical
  understanding in VLMs; reasoning through intermediate states; mental simulation in humans;
  faithfulness and contamination. All prior-work detail moved here from the introduction. Now
  also cites CLEVRER, Physion and PhysBench (already in the .bib, previously uncited).
- Removed from the introduction, to be described in the Experiments section: the
  verbosity-matched algebraic control, the two-stage pipeline, and the comparison of our lesions
  with Lanham et al. (that comparison is also kept briefly in Related Work).
- The Dataset section is now Section 3; its forward references to the protocol now point to
  Section 4 (Experiments). The end-of-file stub lists what Section 4 must cover.

**Why.** The user asked for a shorter abstract and introduction, with related work in its own
section and protocol details in the Experiments section.

**Checked.** Compiles with no undefined references or citations; all 41 cited keys are in
`references.bib`.

## 24. Paper: removed the "mental simulation in human problem solving" paragraph from Related Work

**What.** Deleted that paragraph from Section 2 at the user's request. Its citations of Chi et
al. (1981), Larkin & Simon (1987) and Johnson-Laird (1983) are now uncited (the entries stay in
`references.bib` and are simply not printed). Hegarty (2004) and Battaglia et al. (2013) are
still cited in the introduction, which carries the mental-simulation motivation.

**Why.** User's decision: Related Work stays focused on LLM and VLM literature.

## 25. Paper: question stems shortened; lesion and variant criteria as run-in paragraphs

**What (`paper/main.tex`, Section 3).**
- The user removed some paragraphs themselves (among them "Answer-key errors" in
  Preprocessing); those edits are kept as they are.
- Question Stems (3.5): three paragraphs (definition, rationale, three writing rules) condensed
  into one. Kept: what a stem keeps and replaces, its use in the two-stage call, why it makes
  the state the only route to the answer, and the script check that no number survives.
- Lesions (3.6) and Counterfactual Variants (3.7): the numbered lists became running
  paragraphs, with each criterion's bold lead and inline numbering (1)-(4) and (1)-(5). Content
  unchanged.

**Why.** User request: a shorter stems section and less space spent on lists.

**Checked.** Compiles with no undefined references; the paper is now 8 pages including
references.

## 26. Paper: Experiments section (methodology, setup, results skeleton)

**What (`paper/main.tex`, Section 4).**
- 4.1 The structured state: the sections (FRAME, SCENE, REGIME, initial / intermediate / final
  states, checks, answer), times vs construction steps, and the two rules that make the state an
  experimental object (SCENE holds every given; the target is written as TARGET). Why
  `key: value` text rather than JSON.
- 4.2 Conditions (Table 3): S, A as the verbosity-matched control (S - A defined as the
  simulation effect), S1 -> S2; the shared invariant prompt core.
- 4.3 Experiment 1 measures: accuracy and the simulation effect (differential prediction:
  dynamic > spatial, about 0 on plug-in); state accuracy (first-error location, perception vs
  construal); sufficiency (S2 vs S, split by figure-needed); the lesion procedure (cut after
  REGIME, control and lesioned arms, applied only when the value occurs once, counted only when
  the control is correct; tracked / unchanged / other; overrides reported separately); natural
  dissociation.
- 4.4 Experiment 2 measures: paired accuracy drop, recall rate, where variant errors begin,
  simulation effect on variants vs originals. Lesions on originals only.
- 4.5 Error labels: LLM judge (Claude; model and version left as `\tbd{}`), the three codebook
  axes, verbatim quotes and gold references checked by script, gold disputes resolved by a
  human, codebook frozen before the full run, about 150 human labels with Cohen's kappa,
  self-preference caveat.
- 4.6 Setup: models `\tbd{}`; temperature 0, one output limit (4,000, the runner default, left
  as `\tbd{}` to confirm), 16,384-token context for local models, native reasoning off or
  recorded as a covariate, finish reason and token counts stored, truncation graded wrong.
- 4.7 Results: skeleton Tables 4 (accuracy by condition, text / image) and 5 (lesion outcomes)
  and one placeholder paragraph per measure.
- New citations, each checked: Zheng et al. 2023 (LLM-as-a-judge, NeurIPS D&B), Panickssery et
  al. 2024 (self-preference, NeurIPS 2024, pp. 68772-68802), Cohen 1960 (kappa; Crossref).
- The forward references in Sections 1 and 3 that were `\tbd{4}` / `\tbd{X}` now point to the
  new subsections.

**Dataset section brought up to date with step 21.**
- Table 1: lesions 58 text / 40 image (98); variants 68 / 54 (122). Contributions list: 98
  lesions, 122 variants.
- Lesion criterion (2) ("redo the physics, not rescale") now says nonlinear lesions are
  preferred and that 5 of the 98 are proportional and marked (4.06, 23.41, 22.55, 115, 2.6 B).
- The no-lesion paragraph now gives all five reasons for the 24 non-lesions, not just two.

**Why.** User request: methodology, setup and results all go in one Experiments section.

**Open.**
- The body runs onto page 9 before the references: over the 8-page limit before any results
  are written. Candidates for the appendix: Preprocessing (3.3), the worked example (Table 2),
  the state description (4.1), Natural dissociation.
- The step-20 log counts "390 calls per model" for 130 problems x 3 conditions, which counts
  S1 -> S2 as one call; the paper describes scale without a total so as not to repeat this.

## 27. Paper: authors added; de-anonymized

**What (`paper/main.tex`).**
- `\usepackage[review]{acl}` → `[preprint]`. Review mode always prints "Anonymous ACL
  submission" in place of the authors (and adds line numbers); preprint mode shows the authors
  and keeps page numbers. The header comment says to switch back to `review` for an anonymized
  ARR submission.
- Authors: Yash Sinha (Dept. of CSIS, BITS Pilani) and Hamza Najfi (2023A7P0673P, BITS Pilani),
  side by side, with a centred italic line below: "Submission in partial fulfilment of CS F376
  Design Project".

**Why.** User request: the paper is being submitted for the CS F376 Design Project.

**Note.** A NAACL/ARR submission must be anonymous: revert to `review` mode and remove the
course line before submitting there.

## 24. Output limit raised to 8,000 tokens; first full gemma4 run resumed (2026-10-09)

**What happened.** SLURM job 12981 (submitted 2026-10-08 with the step-20 code, Experiment 1
only) was meant to be cancelled when the lesions and variants were started, but the cancel never
reached the cluster. It got a GPU at 01:54 on 2026-10-08 and ran for its full 10-hour limit
(TIMEOUT). Output: `study_ollama_gemma4_20261008_015438.json`, 506 responses, 127 of the 130
originals, no failed calls, 81 of 380 graded answers correct; the lesions never ran. The prompts
and data it used are unchanged, so the file is kept and the run is resumed rather than repeated.

**Truncation: diagnosis.** 12 of the 506 responses (2.4%) stopped at exactly 4,000 output tokens,
the runner's `--max-tokens`: 7 simulation, 3 stage 2, 2 algebraic, no state_only.
- Not thinking: no record has hidden reasoning (thinking is off, step 14). With thinking off,
  gemma4 reasons in the visible answer.
- Not the context window: the longest prompt was 2,442 tokens, the window 16,384.
- 11 of the 12 were still working: re-deriving, second-guessing ("Wait, the total charge must be
  conserved", "Final attempt based on..."), several on awkward problems (22.73 is
  over-determined; 9.22 B). One (8.42, stage 2) was a repetition loop: one line 96 times.
- The limit was tight even for responses that finished: the longest used 3,916 tokens.

**What changed.**
- `--max-tokens` default 4,000 -> 8,000; `run_study.sh` passes it explicitly. 8,000 + the longest
  prompt fits the 16,384-token context.
- Every record now stores `max_tokens` and `temperature`, so a file that mixes runs shows which
  limit produced each response.
- `--resume` now re-runs truncated calls as well as errored ones. They are removed from the
  results file before the run (the original is kept as `<file>.pre-resume-<stamp>.bak`), so each
  (condition, problem) has exactly one record; a redone stage 1 takes its stage 2 with it.
  Tested on a fake file: exactly the errored/truncated calls and the dependent stage 2 were
  queued again.
- `--num-thread` (Ollama): `run_study.sh` passes the job's `$SLURM_CPUS_PER_TASK`.

**Why.**
- Most of the 12 would probably not finish with more room (the loop certainly not), so the
  direct gain on them is small, perhaps 4 responses. The limit was raised for what has not run
  yet: the 122 variants are unfamiliar setups, likely to need more working, and the
  simulation condition, the one the study is about, writes the longest responses.
- A truncated response is graded wrong, which mixes "could not solve" with "ran out of room".
- The limit must be the same for every model and condition, so it is fixed now, before the full
  run, and the 12 are re-run so all responses share it. At temperature 0 a response that
  finished under 4,000 tokens is unchanged under 8,000.
- No repetition penalty or other sampling change: that would alter generation part-way through
  the study.
- Paper, Setup ("Decoding"): updated to 8,000 tokens, with this reason.

**Speed, and the CPU threads.** Job 12981 ran at about 15 tokens/s (mean 71 s per call), slow
for a 6.6 GB model fully on an A100 (all 42 layers offloaded). Most likely cause: Ollama's runner
started 64 threads (sized to the node's 64 cores) inside a 4-CPU SLURM allocation. The cluster
confines jobs with cgroups (`task/cgroup`), so oversubscription slows only our job and cannot
affect other users. Nodes: 2 x AMD EPYC 7502, 64 cores / 128 threads, 240 GB RAM, 2 A100s.
The resumed job requests 16 CPUs, 24 GB (peak use was 11.4 GB), 16 h on `gpu-1day`, within the
partition's caps (48 CPUs, 96 GB per node) and our login's (64 CPUs, 128 GB, shared with another
student's jobs, which use 20). Whether this fixes the speed is checked on the first calls.

## 25. First full gemma4 run complete; outputs are not reproducible between runs (2026-10-09)

**Run.** SLURM job 13083 resumed `study_ollama_gemma4_20261008_015438.json` and finished in
1 h 18 min (COMPLETED, exit 0). It removed and re-ran the 12 truncated calls (backup:
`...pre-resume-20261009_160147.bak`), finished the originals, ran all 122 variants, then the
lesions (`lesion_ollama_gemma4_20261009_171105.json`).
- Main file: 1,008 records = 252 problems x 4 calls, one per (condition, problem), no errors, no
  hidden reasoning, **none truncated** (all `finish_reason: stop`). 494 records come from job
  12981 (4,000-token limit, 4 CPUs), 514 from job 13083 (8,000, 16 CPUs); `max_tokens` marks which.
- **Speed: 154.7 tokens/s (8.1 s per call) vs 15.1 in job 12981.** Setting `--num-thread` to the
  job's CPUs (step 24) was the fix: a 10x speed-up. A full gemma4 run now takes about 2 hours.

**Correction to step 24.** Step 24 (and, briefly, the paper) said a response that finished under
4,000 tokens would be unchanged under 8,000, because decoding is at temperature 0. That holds
only for an identical run. **8 of the 12 re-runs diverged from the truncated originals within
their first 300 characters**, and all 12 finished well under 4,000 tokens this time (441 to
2,866). So outputs are not reproducible between runs on this stack. Likely causes, not isolated:
the speculative-decoding draft model Ollama loads for gemma4 (`--spec-type draft-mtp`), and the
different thread count and batching. Consequences:
- The 12 re-runs are new samples, not continuations; the paper now says so.
- What is true and stated in the paper: no reported response reached its output limit.
- Run-to-run variability must be measured (re-run a sample of problems and compare), and it
  bounds how small an effect (e.g. S - A) can be called real. TODO "state stability" now applies
  to whole responses, not only states.

**First results, gemma4 (not yet judged, format violations not yet reviewed).**
| | algebraic | simulation | answer_from_state |
|---|---|---|---|
| Exp. 1, originals (130) | 25 (19%) | 23 (18%) | 34 (26%) |
| Exp. 2, variants (122) | 15 (12%) | 15 (12%) | 21 (17%) |
- 41 of 756 graded responses have no parseable answer (32 of them in simulation); 582 give a
  wrong number, of which 26 are off by an exact power of ten and 29 within 10%.
- Variants: 24 of 366 answers equal the original problem's answer (`matches_original`).
- Format compliance is poor: LaTeX in 361 responses, the "The answer is" line missing in 188,
  FLAGS missing in 106, state keys inconsistent across states in about 100.

**Lesions.** 98 specs: 53 skipped (23: the given's value does not occur in the model's SCENE,
e.g. after a unit conversion; 30: it occurs 2 or more times), 45 applied. The control arm was
correct in only 12, so only 12 lesions are interpretable: 7 tracked, 1 unchanged, 4 other; no
overrides. Per the design, skipped lesions need hand-applied versions, and the low control
accuracy limits what the lesions can show for this model.

## 26. Format violations: diagnosis, five fixes, and a 30-problem test (2026-10-10)

**Question.** The first full gemma4 run (step 25) broke the output format often (simulation:
11% of responses clean). Small model, or prompts and parser?

**Diagnosis (on the 1,008 gemma4 responses, no model calls).**
- Compliance falls with response length: LaTeX in 40% of simulation responses under 1,000 tokens,
  88% above 3,000; the missing "The answer is" line 27% -> 53%. That is the small-model signature.
- But the largest single failures had prompt or parser causes:
  - 15 of 32 simulation responses graded "no answer" had one, under a heading written `ANSWER`
    without `###`.
  - 83 of 89 state-only responses "missing FLAGS" had them: the model wrote `### STATE_REVISED`
    (an optional section the template placed before FLAGS), left it empty, then `FLAGS` without
    `###`.
  - LaTeX was almost all in free-text working (DERIVATION, SOLVE, CHECKS, FLAGS), which no code
    reads; only 16 of 252 SCENEs had any. The "no LaTeX" rule was ours, not SciBench's (whose own
    answer format, `\boxed{}`, is LaTeX), and our inputs are SciBench's LaTeX problem text.
  - The lesion skips were not LaTeX. 23 were "not found" because the model converted givens to SI
    (10 cm -> 0.10 m; the prompt's core said "work in SI", its SCENE rule "as the problem gives
    them"); most of the 30 "ambiguous" were one given written twice, as a property and again as
    `given.<property>`.

**Fixes, each tested.** Prompt version: git 3e07c52 (old) -> fingerprints below (new).
1. **LaTeX allowed in working** (core line, identical in all four prompts). The checker flags
   LaTeX only in the `key: value` lines the code reads (SCENE, states, ANSWER). Re-scored on the
   old responses: LaTeX violations 361 -> 43; clean responses e.g. algebraic 151 -> 225.
2. **Unit-aware lesion matcher.** A given matches as written or as its SI value, and is replaced
   in the same form; several hits count as one given when they share a key once `given.` is
   removed (all are changed). Different keys with the same value stay ambiguous and skipped.
   On the old stage-1 states: applicable lesions **45 -> 68 of 98**. The two the old matcher
   applied and the new one skips (136, 38.3) were cases where it changed one copy of a given and
   left another, i.e. a self-contradictory state.
3. **SCENE copies givens in the problem's unit, never repeated under `given.`** (core SI line:
   "except where a rule below asks you to copy a value as the problem states it"; SCENE rules and
   the `given.` template line in simulation and state-only).
4. **Bare section headings parsed.** A known section name alone on a line opens that section
   and is flagged ("section heading without ###"). Re-graded: simulation unparseable answers
   **32 -> 0**, correct **38 -> 48**; no prediction changed in other conditions.
5. **State-only: STATE_REVISED moved after FLAGS** ("ends with FLAGS, or with STATE_REVISED when
   a check failed").
- Every record now stores `prompt_md5`, a fingerprint of its system prompt (old: 43fd41bc68,
  781ac21fed, 514b73aaec, 4345dca31a; new: dd09939932, 1e676b3f7f, e3c47ff7f8, 10cb36e7e6 for
  algebraic, simulation, state_only, answer_from_state).
- `eval/compare_format.py`: two results files on their shared problems, scored with the current
  checker and parser.

**Test (prompt fixes 1, 3, 5).** Job 13100: gemma4, new prompts, 30 originals that carry a
lesion (15 text, 15 image, `random.Random(26)`), 19.5 min. Old vs new, same 30 problems, same
scoring (counts of 30):
| condition | clean | bare heading | missing section | SCENE repeats | correct |
|---|---|---|---|---|---|
| algebraic | 26 -> 27 | 2 -> 1 | 0 -> 0 | - | 6 -> 7 |
| simulation | 10 -> 9 | 3 -> 3 | 8 -> 12 | 12 -> 12 | 5 -> 3 |
| state_only | 9 -> 14 | **12 -> 0** | 5 -> 8 | 11 -> 14 | - |
| answer_from_state | 10 -> 14 | 3 -> 4 | 0 -> 0 | - | 5 -> 7 |
- Fix 5 works: state-only FLAGS always present (3 -> 0 missing), no bare headings.
- **Fix 3 did not work:** `given.` repeats are unchanged (SCENE lines that repeat a property:
  36 -> 44 in state-only) although the rule now names them explicitly; SI conversion was rare in
  this sample either way. The matcher (fix 2) handles both, so lesions do not depend on it:
  applicable 18 -> 20 of 30 lesions.
- Missing sections are now almost all STATE_INTERMEDIATE_1 (simulation 8 -> 11) and STATE_FINAL;
  with n = 30 that change is within noise, and no fix targeted it.
- Accuracy differences at n = 30 are noise (and outputs vary between runs, step 25).

**Reading.** Prompt and parser problems caused the largest failures, and fixes 1, 2, 4 and 5
removed them. What remains, despite explicit rules (repeated givens, a skipped intermediate
state, inconsistent state keys, the missing "The answer is" line), looks like gemma4's limited
instruction following; a larger model under the same prompts would confirm it.

**Consequence.** The prompts changed, so the step-25 gemma4 responses (old prompts) are not
comparable with responses under the new prompts; gemma4 must be re-run in full before
cross-model comparison (about 2.5 h). The old file stays as the record of the old prompts.

## 27. Model or prompt? qwen3.8:27b on the same 30 problems (2026-10-10)

**What.** qwen3.8:27b (27.3B, Q4_K_M, 17.7 GB, vision) pulled to the scratch store with
`/scratch/users/yashsinha/F20230673/pull_model.sh` (scratch use now 25 of 100 GB; gemma4 kept;
llama4:scout, 67.4 GB, would still fit). Run on the step-26 sample (30 originals, new prompts),
job 13101, 34 min: 120 calls, no errors, none truncated, no hidden reasoning, 63 tokens/s, all 66
layers on the GPU, 40 GB RAM requested.

**Result: same prompts, same problems, same scoring (counts of 30).**
| condition | clean (gemma4 / qwen) | missing "The answer is" | missing section | SCENE repeats | inconsistent state keys | correct |
|---|---|---|---|---|---|---|
| algebraic | 27 / **30** | 1 / 0 | 0 / 0 | - | - | 7 / **14** |
| simulation | 9 / **19** | 8 / 0 | 12 / 0 | 12 / 4 | 7 / **11** | 3 / **7** |
| state_only | 14 / **17** | - | 8 / 0 | 14 / 5 | 2 / **7** | - |
| answer_from_state | 14 / **30** | 12 / 0 | 0 / 0 | - | - | 7 / **21** |
Mean output tokens are lower for qwen (565-843 vs 892-1542). Lesions: qwen 21 of 30 applied, control
correct in 16, **15 tracked**, 1 other, none unchanged; gemma4 20 applied, control correct in 6.

**Reading.**
- Under identical prompts qwen3.8 follows almost every rule gemma4 broke (answer line, sections,
  headings, repeated givens). So the violations that survived the step-26 fixes were mainly
  gemma4's instruction following, not the prompts.
- One rule both models break, qwen more often: **identical keys in every state** (simulation 11 of
  30, state-only 7). That is a candidate prompt problem (e.g. static problems, where states are
  construction steps that naturally add new quantities); to be examined before the full runs.
- Stage 2 is the most accurate condition for qwen (21 of 30, vs 7 in simulation). Not a finding
  yet (n = 30, outputs vary between runs), but worth watching: answering from a written state
  beat writing the state and answering in one call.
- With 16 interpretable lesions and 15 tracked, qwen's answers in stage 2 follow its state; the
  lesion test is only informative for a model that solves the control arm.

## 28. Full runs under the step-26 prompts: gemma4 complete, qwen3.8 crashed and resumed (2026-10-10)

**What.** Two SLURM jobs started at 01:59, one GPU each (prompt fingerprints dd09939932,
1e676b3f7f, e3c47ff7f8, 10cb36e7e6; `--max-tokens 8000`; `--num-thread` = job CPUs).
- **gemma4, job 13103: complete** in 2 h 29 min. `study_ollama_gemma4_20261010_015948.json`:
  1,008 records (252 problems x 4 calls), no errors, no duplicates; 2 responses reached the
  8,000-token limit (kept as truncated). Lesions (`lesion_ollama_gemma4_20261010_041415.json`):
  68 of 98 applied, 30 skipped, as predicted from the step-26 matcher.
- **qwen3.8:27b, job 13104: crashed** after 11 min, at problem 16 of 252 (21.63, simulation).
  Ollama answered HTTP 500 after 240 tokens of normal generation; its log shows no error and the
  job peaked at 6.6 GB RAM with all layers on the GPU, so not memory. The runner's error
  formatter expected OpenRouter's `{"error": {...}}` and raised on Ollama's `{"error": "..."}`,
  killing the run and hiding the message. SLURM still reported COMPLETED because the job script
  continues past a failed model.

**Fix (`eval/run_pilot.py`).**
- `describe_http_error` accepts Ollama's string errors and any other body, and never raises.
- `run_one` turns any unexpected exception in a call into that call's error record, so one bad
  call cannot end a run; `--resume` re-runs error records.
- Self-test: an Ollama-style 500 is reported, not raised.

**Resumed** as job 13114 (`RESUME=1`, keeps the 61 records already written). The 500's own
message will now be recorded if it recurs; its cause (likely Ollama's output parser for
qwen3.8, which has tools/thinking modes) is not yet known. Job 13114 is queued behind the shared
login's other GPU jobs (AssocGrpGRES).

## 29. gemma4 full-run analysis (step-26 prompts), before error judging (2026-10-10)

**What.** New `eval/analyze_run.py <study> [<lesions>] [--compare <older study>]`: re-grades every
response with the current parser; accuracy by experiment x condition x set/regime; paired S vs A,
S2 vs S and original vs variant with an exact sign test (McNemar); lesion outcomes; format
compliance. Run on `study_ollama_gemma4_20261010_015948.json` + its lesion file.

**Results (gemma4, one run).**
- Accuracy, originals: A 31/130 (24%), S 26 (20%), S2 34 (26%). Variants: A 17/122 (14%), S 14
  (11%), S2 26 (21%). Mean output tokens A 1207, S 1641 (S/A 1.36, inside the 0.7-1.4 band).
- **S - A: no simulation effect on originals** (S right only 14, A right only 19, p = 0.49).
  Variants by regime: dynamic S 10 vs A 3 (p = 0.065), spatial S 4 vs A 14 (p = 0.021): the
  direction the differential prediction expects, but only on variants, not on originals.
- **Sufficiency: S2 at least as accurate as S everywhere** (originals 34 vs 26, p = 0.20;
  variants 26 vs 14, p = 0.029). Problems whose figure is needed are near floor in both (S2 2/26,
  S 1/26): perception, not the protocol, is the bottleneck there.
- **Variants:** accuracy drops from originals in A (30 -> 17 of 122, p = 0.041) and S (24 -> 14,
  p = 0.087), not in S2 (30 -> 26). Only 7-12 of 122 variant answers equal the original's answer,
  so the drop shows little sign of recall; variants were not difficulty-matched, so a drop alone
  does not separate memorization from harder problems.
- **Lesions:** 68 of 98 applied; the control arm was right in only 14, so 14 are interpretable:
  tracked 6, unchanged 2, other 6 (dynamic 5 of 7 tracked; spatial 1 of 7).
- **Format (S):** 17% clean; the commonest breaks are a missing STATE_INTERMEDIATE_1 (85), the
  missing "The answer is" line (83), inconsistent state keys (80). S1: TARGET never written in 79.

**How much to trust it.**
- About 20 p-values were computed; none survives a Bonferroni correction (0.05/20 = 0.0025).
  Read the p < 0.05 results as leads.
- Run-to-run variation is of the same size as these effects: against the step-25 run (old
  prompts), same problems, originals A 25 -> 31, variants S 21 -> 14 and S2 21 -> 26 (prompt
  change and run-to-run variation together). Repeat runs are needed before any effect is claimed.
- gemma4 is near floor (11-26%), which leaves little room for condition effects and makes the
  lesion test weak (14 interpretable).

## 30. qwen3.8 full run; condition S is crippled by its own TARGET rule (2026-10-10)

**Run.** Job 13114 (resume of 13104), 3 h 31 min: 1,008 records, no duplicates, 1 truncated, no
hidden reasoning. **5 errors, all simulation: "HTTP 500: prediction aborted, token repeat limit
reached"** (21.63, 97, 21.61~v1, 21.63~v1, 119~v1), each failing all 6 retries. That is Ollama's
guard against generation loops, so the step-28 500 was qwen looping, the same failure as
gemma4's 96 repeated lines (step 24). These are model failures, scored as wrong. Lesions: 67 of
98 applied.

**Results (qwen3.8:27b, one run, `eval/analyze_run.py`).**
| | A | S | S2 |
|---|---|---|---|
| originals (130) | 67 (52%) | 41 (32%) | 77 (59%) |
| variants (122) | 54 (44%) | 22 (18%) | 75 (61%) |
- S < A everywhere (originals 11 vs 37 discordant, variants 9 vs 41; p < 0.001), and S2 > S
  everywhere (44 vs 8; 58 vs 5; p < 0.001), including image problems whose figure is needed
  (S2 13/26 vs S 5/26), though S2 never sees the figure.
- Variants: S2 does not drop (72 -> 75 of 122), A drops slightly (63 -> 54, p = 0.25), S drops
  (37 -> 22, p = 0.008). Variant answers equal to the original's answer: A 6, S 15, S2 7 of 122.
- **Lesions: 49 interpretable (control right), 42 tracked, 3 unchanged, 4 other**; no overrides.
  For qwen, stage 2's answer follows its state.
- Format: A 99% and S2 98% clean; S 62%, S1 55% (state-key consistency; S1 TARGET missing 58).

**Why S is low: a design flaw, not a finding.** The S prompt says "Write TARGET for the quantity
the problem asks for wherever it appears in a state, and give its value only in ANSWER", and,
unlike A (SOLVE) and S2 (DERIVATION), S has no section where the final computation is written.
So the final state holds TARGET, and the number is produced only in the ANSWER line:
- qwen: in S the answer value appears nowhere before ANSWER in 170 of 237 responses, and those are
  right 19% of the time, vs 37% when it is written out. In A and S2 it is written out in 212/249
  and 243/244.
- gemma4: S answers that appear only in ANSWER are right 4 of 126 times (3%).
- Example (qwen, 3.01): `STATE_FINAL: position: (TARGET, 0, 0) km`, CHECKS all "pass", then
  `value: 5.732` with no working (truth 4.8).
The TARGET sentinel exists to stop the state-only stage leaking the answer to stage 2 (state
schema, "Why these constraints"). In the single-call S condition there is nothing to leak, and
the rule contradicts S's own task ("read the answer off the evolved representation").
**Consequence: S - A as measured is not a simulation effect;** it is the cost of computing the
answer without writing it down. S results from both models must not be reported in this form.

## 31. Simulation prompt simplified: states + the algebra of condition A (2026-10-11)

**Decision (with the user).** S = an explicit description of the states followed by the same
algebraic solution as A. S - A then measures one thing: whether writing the states out first
changes accuracy. Whether answers come from states is tested by S1 -> S2 sufficiency and the
S1 lesions, which stay unchanged; testing whether S's own algebra uses S's states (a lesion inside
S) was considered and declined as not needed for the research question.

**What changed (`prompts/system_simulation.txt`; core unchanged in all four prompts).**
- Sections: FRAME, REGIME, STATE_INITIAL, EVENTS, STATE_INTERMEDIATE_1 (..._n), STATE_FINAL, then
  A's SYMBOLS, EQUATIONS, SOLVE, then FLAGS and ANSWER.
- Removed: SCENE (its givens now go in STATE_INITIAL, copied in the problem's units), CHECKS,
  STATE_REVISED, DEPENDS_ON. None was read by any code: CHECKS was never analysed (models marked
  checks "pass" on wrong answers), STATE_REVISED caused heading slips (step 26), and DEPENDS_ON could
  not be compared with lesions, which run on S1, not S.
- TARGET stays in the states; the requested quantity is computed only in SOLVE, and ANSWER gives
  SOLVE's result. (Putting the computed value into STATE_FINAL instead, as first proposed, would
  bring back the step-30 flaw: the states come before the algebra, so the number would again be
  produced without being worked out.)
- `eval/run_pilot.py`: `REQUIRED_SECTIONS["simulation"]` follows; the self-test has a fixture
  in the new format and checks that S requires every given in STATE_INITIAL (S1 still in SCENE).
- 810 words, down from 1,064.

**Consequences.**
- S output is now longer than A by the length of the states, so A is no longer length-matched to
  S; output tokens are reported as a covariate and S - A is read as "states added to the same
  algebra".
- For S, the codebook's SCENE location now refers to the givens in STATE_INITIAL (codebook to be
  updated with the frozen prompts).
- S results from runs before this step use the old prompt (fingerprint 1e676b3f7f) and are not
  comparable. A, S1, S2 and the lesions are unaffected.
- Open: whether S2 should solve in A's format (SYMBOLS/EQUATIONS/SOLVE) instead of DERIVATION, so
  that S2 vs S differs only in the information available; not decided.

## 32. Simplified S tested on the 30-problem sample, both models (2026-10-11)

**Run.** Jobs 13262 (gemma4, 7.5 min) and 13263 (qwen3.8:27b, 9.5 min): condition S only, step-31
prompt, the step-26 sample of 30 originals; new `CONDITIONS` setting in `run_study.sh`. No errors.
Compared on the same 30 problems with A and the old S from the step-28/30 full runs.

| | A | S old | S new | answer worked out before ANSWER (A / old / new) | mean tokens (A / old / new) |
|---|---|---|---|---|---|
| gemma4 | 8 | 7 | **12** | 11 / 15 / **23** | 1088 / 1626 / 1741 |
| qwen3.8 | 15 | 9 | **20** | 21 / 11 / **30** | 496 / 758 / 1192 |
(correct, of 30)
- New vs old S: qwen right only under the new prompt 11, only under the old 0; gemma4 7 vs 2.
- New S vs A: qwen 8 vs 3 discordant (p = 0.23), gemma4 6 vs 2 (p = 0.29). The sign has flipped
  from the step-30 full runs (S far below A), but n = 30 cannot establish S > A.
- qwen now works the answer out in writing in all 30 responses; the step-30 flaw is fixed.
- Format: gemma4 omits the `time:` key in all three states in 15 of 30 (it is in the template);
  qwen's main break is state keys that differ between states (8). Clean: gemma4 10/30, qwen 20/30.
- Length: S is now 1.6x (gemma4) and 2.4x (qwen) as long as A; reported as a covariate (step 31).

**Reading.** The simplified S removes the artifact that made S the worst condition. Whether
states help (S - A) has to be read from the full runs, with run-to-run variation measured.

## 33. S2 solves in A's format; final prompts; full runs of both models (2026-10-11)

**What.** `prompts/system_answer_from_state.txt`: DERIVATION replaced by A's SYMBOLS, EQUATIONS and
SOLVE (USED kept in front: it records which state lines stage 2 relied on); new rule "In SYMBOLS
take each value from the lines in USED. ANSWER gives the result of SOLVE." `REQUIRED_SECTIONS`
follows; codebook: the DERIVATION *location* label now points at `### SOLVE` in A, S and S2.
Core unchanged in all four prompts.

**Why.** A, S and S2 now solve in one format, so each contrast differs in one thing:
- S - A: the states written first;
- S2 vs S: the same algebra from the S1 state alone (no problem text, no figure) instead of from
  the full problem.

**Final prompt fingerprints** (stored per record as `prompt_md5`): algebraic dd09939932, simulation
65c63ac3de, state_only e3c47ff7f8, answer_from_state a86d4b4ca7.

**Runs.** Fresh full runs of both models with these prompts, started 15:48: job 13292 (gemma4,
gpu-1day, 8 h limit, 24 GB) and job 13293 (qwen3.8:27b, 10 h, 40 GB); 1,008 calls each, then
lesions. First calls checked: new fingerprints, expected sections, no errors.

## 34. Three runs per model for the results section (2026-10-11)

**What.** Two more full runs per model with the step-33 prompts, queued behind the step-33 runs:
jobs 13318 (run2, gemma4), 13319 (run2, qwen3.8), 13320 (run3, gemma4), 13321 (run3, qwen3.8);
same resources as 13292/13293. With those, each model has three identical runs (1,008 calls
each, plus lesions).

**Why.** Outputs are not reproducible between runs even at temperature 0 (step 25), and the
step-29 effects were of the same size as the run-to-run change. Three runs per model let the
results section report each accuracy and each paired effect with its spread across runs, and
tell an effect from run-to-run noise.

**Runner change.** Results and lesion files now end in `_j<SLURM job id>` inside a SLURM job
(`job_tag()`). File names were stamped to the second, so two runs of one model starting in the
same second would have written the same file, the second overwriting the first. `RESUME=1`
still finds the newest file of a model.

## 35. Final-prompt runs: results, and runs are deterministic under fixed settings (2026-10-11)

**Status (23:25).** gemma4: run 1 (13292) and run 2 (13318) complete, run 3 (13320) running.
qwen3.8: run 1 (13293) complete, run 2 (13319) complete except its lesions, run 3 (13321) queued.
Downloaded with checksums: both completed gemma4 runs with lesions, qwen run 1 with lesions, qwen
run 2. qwen runs have 1,007 records: one repeat-limit abort in a stage-1 call, so no stage 2 for
it (scored as a failure). New `eval/analyze_runs.py`: several runs of one model side by side.

**Runs 1 and 2 are identical.** For both models every response (A, S, S1, S2, all 252 problems)
is byte-identical between the two runs, and so are the lesion results. With the same Ollama
build, model files, thread count (16), GPU type and limits, decoding at temperature 0 is
deterministic here. The variation seen in step 25 came from changed settings (4 vs 16 threads,
4,000 vs 8,000 tokens; perhaps batch layout), not from chance. Consequences:
- repeating a run adds no information; run 3 of each model will duplicate runs 1 and 2;
- the statistical uncertainty of the results is over problems (paired tests across the 130 and
  122 items), not over runs;
- reproducibility depends on the settings, which every record now stores (model, prompt
  fingerprint, max_tokens, temperature); thread count and Ollama version belong in the paper's
  setup.

**Results, final prompts (identical in both runs).**
| | A | S | S2 |
|---|---|---|---|
| gemma4, originals (130) | 27 (21%) | 36 (28%) | 37 (28%) |
| gemma4, variants (122) | 18 (15%) | 27 (22%) | 21 (17%) |
| qwen3.8, originals (130) | 65 (50%) | 74 (57%) | 71 (55%) |
| qwen3.8, variants (122) | 49 (40%) | 61 (50%) | 57 (47%) |
- **S vs A, right only in S / only in A:** gemma4 originals 21/12 (p = 0.16), variants 19/10
  (p = 0.14); qwen originals 23/14 (p = 0.19), variants 25/13 (p = 0.073). S ahead in all four,
  none significant alone. By regime (originals): qwen dynamic 9/3, spatial 13/10; gemma4 dynamic
  8/8, spatial 10/4, so the differential prediction (larger effect on dynamic) is not borne out.
- **S2 vs S (sufficiency):** level (gemma4 originals 20/19, variants 11/17; qwen 19/22, 18/22).
  Answering from the S1 state alone, without problem text or figure, is about as accurate as S.
- **Variants:** accuracy lower than on originals in every condition, no drop significant
  (smallest p 0.058, gemma4 S2); answers equal to the original's: 4-10 of 122.
- **Lesions:** qwen run 1, 41 interpretable: 36 tracked, 0 unchanged, 5 other. gemma4 (both
  runs), 10 interpretable: 5 tracked, 1 unchanged, 4 other.

## 36. One result set per model; llama4:scout installed on the cluster (2026-10-11)

**Decision (user): temperature stays 0** for consistency and reproducibility; no sampling runs.

**Duplicate runs dropped.** Cancelled 13320 (run 3, gemma4, at 1 h 51 min) and 13321 (run 3,
qwen3.8, at 8 s). Run 2 of each (13318, 13319) was verified identical to run 1 response by
response (and gemma4's lesions too), and its local copies were deleted. **The result set of record
is run 1 of each model**, kept locally in `eval/results/`:
- gemma4: `study_ollama_gemma4_20261011_154821.json`, `lesion_ollama_gemma4_20261011_182556.json`
- qwen3.8:27b: `study_ollama_qwen3.8_27b_20261011_154821.json`,
  `lesion_ollama_qwen3.8_27b_20261011_192228.json`
The cluster keeps its copies, including the duplicates.

**llama4:scout.** Scratch quota: 25.8 of 100 GB used; llama4:scout is 67.4 GB, so about 93 GB
after the pull. Pulled on the login node with `pull_model.sh llama4:scout` (about 57 MB/s).
- **Installed:** `llama4:scout` (ID bf31604e25c2), 108.6B parameters (mixture of experts, about 17B
  active per token), Q4_K_M, 67 GB; Ollama reports `completion, vision, tools` (vision, no
  thinking mode). Scratch quota now 90.2 of 100 GB (models 86 GB, Ollama 2.1 GB): no room for
  another large model without removing one.
- Not yet run. 67 GB of weights plus the 16,384-token context is close to one A100's 80 GB, so a
  30-problem test comes first (GPU offload, speed, memory; the job needs more RAM than 40 GB, the
  partition allows up to 96 GB per node).

## 37. llama4:scout 30-problem test; node cn2 drained at the end of our job (2026-10-12)

**Run.** Job 13376 (gpu-short, 90 GB RAM, 3 h), all conditions on the step-26 sample of 30
originals, then lesions, final prompts. All 49 layers on the GPU (62 GB), about 55 tokens/s
once loaded (the first call took 247 s: loading 67 GB over NFS); peak RSS 58 GB, so 40 GB would
not have been enough. Ollama's "compatibility migration" (a second copy of the model file) failed
on the scratch quota and Ollama fell back to the original file; harmless, temp files removed.
Main run and lesions both completed (main file 00:52, lesion file 01:07).

**Node failure.** At 01:08, while the job was ending, node csis.cn2 went to DRAIN with reason
"Kill task failed"; SLURM reported NODE_FAIL and requeued the job, which restarted from scratch
on cn3 (overwriting the first attempt's slurm and Ollama logs). The restart was cancelled at
65 s and its empty results file deleted. Most likely cause: the Ollama server could not be killed
at job end because it was blocked reading the 67 GB model, which it maps from NFS rather than
loading (the job's virtual size reached 165 GB). Not proven: the server log that would show it
was overwritten. cn2 stays out of service until an admin resumes it; gemma4 and qwen3.8 (6.6 and
17 GB files) never caused this. Before any further llama4 job: load the model into RAM instead of
mapping it (Ollama option `use_mmap: false`; 67 GB fits the 90 GB request) and stop the server
cleanly before the job script exits; test on a short job first.

**Results, same 30 problems (correct of 30; clean responses A/S/S1/S2).**
| model | A | S | S2 | clean | lesions: interpretable -> tracked/unchanged/other |
|---|---|---|---|---|---|
| llama4:scout | 11 | 11 | 11 | 14/3/4/17 | 6 -> 3/1/2 |
| qwen3.8:27b | 16 | 21 | 18 | 30/17/16/30 | 13 -> 12/0/1 |
| gemma4 | 7 | 9 | 12 | 25/8/15/21 | 4 -> 2/1/1 |
- llama4 sits between gemma4 and qwen3.8 on accuracy, with no difference between conditions.
- Its format compliance is the poorest of the three: LaTeX in key: value lines (54 responses),
  state keys inconsistent across states (28-40), non-numeric confidence (18).
- Files kept locally: `study_ollama_llama4_scout_20261012_000740_j13376.json`,
  `lesion_ollama_llama4_scout_20261012_005210_j13376.json`.

## 38. llama4 removed; analysis of the gemma4 and qwen3.8 runs of record (2026-10-12)

**llama4 removed** (`ollama rm llama4:scout`) by the user's decision: weaker than qwen3.8 on the
30-problem test and the least format-compliant of the three, and a full run would first need the
mmap fix (step 37). Scratch quota back to 25.8 of 100 GB; the 30-problem llama4 results stay in
`eval/results/` as a record. Analysis continues with gemma4 and qwen3.8 (step-36 files).

**Results (final prompts, `eval/analyze_run.py`).**
| | A | S | S2 |
|---|---|---|---|
| gemma4 originals | 27 (21%) | 36 (28%) | 37 (28%) |
| gemma4 variants | 18 (15%) | 27 (22%) | 21 (17%) |
| qwen3.8 originals | 65 (50%) | 74 (57%) | 71 (55%) |
| qwen3.8 variants | 49 (40%) | 61 (50%) | 57 (47%, of 121) |
Mean output tokens: S/A = 1.71 (gemma4), 1.72 (qwen3.8).

**S vs A by modality (right only in S / only in A).** The S advantage is on image problems:
| | text | image |
|---|---|---|
| gemma4 originals | 8 / 10 (p = 0.82) | **13 / 2 (p = 0.007)** |
| gemma4 variants | 10 / 6 (p = 0.45) | 9 / 4 (p = 0.27) |
| qwen3.8 originals | 10 / 8 (p = 0.82) | 13 / 6 (p = 0.17) |
| qwen3.8 variants | 15 / 8 (p = 0.21) | 10 / 5 (p = 0.30) |
On images S leads in all four model x experiment cells; on text the direction is mixed. Only
gemma4 originals reaches p < 0.01 (borderline after correcting for these 8 tests: 0.05/8 = 0.006).
A lead, consistent with the research question: writing the figure's content into explicit states
before the algebra helps where the figure carries the information. The predicted larger effect on
dynamic than spatial problems is not seen (qwen originals dynamic 9/3, spatial 13/10; gemma4 8/8,
10/4).

**Sufficiency (S2 vs S):** level for both models (gemma4 originals 20/19, variants 11/17; qwen3.8
19/22, 18/22). On image problems whose figure is needed, S2, which never sees the figure, is at
least as accurate as S (gemma4 originals 8 vs 4, qwen3.8 12 vs 9): the S1 states carry what the
figure showed.

**S1 answer leakage checked.** S1 often omits TARGET (gemma4 87, qwen3.8 59 responses), so the S1
states were searched for the true answer's value (within 1%, excluding answers that equal a given):
it appears in 10 of 230 (gemma4) and 13 of 229 (qwen3.8), and S2 is right on only 1 and 7 of those.
Leakage does not drive the sufficiency result; a missing TARGET mostly means the target is left out.

**Lesions.** qwen3.8: 67 applied, 41 interpretable: **36 tracked, 0 unchanged, 5 other**, no
overrides; dynamic 17/17 tracked, spatial 19 of 24. gemma4: 72 applied, 10 interpretable (5, 1, 4),
too few to read.

**Variants:** accuracy drops from original to variant in every condition, none significantly
(smallest p 0.058, gemma4 S2); answers equal to the original's: 4-10 of 122.

**Format:** A and S2 clean 87-99%. S 27% (gemma4: the `time:` key missing in about 110) and 52%
(qwen3.8: state keys differing between states, about 99); S1 42% and 56%.

## 39. Open coding of the codebook on 48 responses (2026-10-12)

**Aim.** Test whether the codebook (v0.1, written before the final prompts) can label real
responses before it is frozen and used on all ~2,000 of them. **Reason.** Categories invented in
advance rarely fit the data; labelling a sample and recording every misfit is the standard way to
revise a coding scheme (open coding) before measuring agreement on it.

**v0.2 first** (`eval/codebook.md`, `eval/judge.py`): brought the codebook to the final prompts
(step 33). S = states + algebra, so SCENE also covers S's STATE_INITIAL and SYMBOLS, REGIME covers
EQUATIONS in A, S and S2, and S2 can now make REGIME errors. Added rule 7 (S1 judged on its state,
`correct` null), rule 8 and location `INCOMPLETE` (no usable answer), and redefined
`STATE_ANSWER_DISSOCIATION` as "the algebra does not use the states".

**Sample.** 6 problems x 4 conditions x 2 models (gemma4, qwen3.8; step-36 runs of record) = 48
responses, stratified so it covers text and image, spatial and dynamic, Experiment 1 and 2:
`class:9.66 A.` (text, dynamic), `fund:Question 22.69` (text, spatial), `137` (image, dynamic, a
graph), `100` (image, spatial, a graph), `class:Problem 2.24~v1` (text variant), `129~v1` (image
variant). Claude labelled each response against the gold facts with `judge.py`, read every figure,
and wrote a `notes` entry for anything the codebook did not fit. Labels:
`eval/judgements/<results stem>.labels.jsonl`.

**Misfits.** 17 of 48 labels (13 gemma4, 4 qwen3.8). The main ones:
- gemma4's S1 states are vacuous in 5 of 6 problems (positions repeated, everything else UNKNOWN
  or a placeholder zero); its S states mostly too.
- Placeholders are not harmless: on 129~v1, gemma4 S2 read S1's placeholder "acceleration (0, 0,
  0)" as "the block is static" and gave the original problem's answer.
- Correct by accident: gemma4 A on 9.66 reports a correct number its own working does not give;
  qwen3.8 S2 on 137 is right only within the 5% tolerance, by a wrong method.
- gemma4 three times ends SOLVE at a substitution and reports a number that is not its value
  (once, on 2.24~v1 S, the original's answer: a recall case).
- Graph readings made inside SOLVE, where SCENE was defined by section.
- S2 behaviour relative to a wrong or insufficient state, and S1 states that give the answer.
- The first error is sometimes harmless (a misread scale when the target is a ratio).

## 40. Codebook v1.0 frozen (2026-10-12)

**Aim.** Resolve the step-39 misfits and freeze the codebook, so the full labelling and the human
agreement check use fixed definitions. **Reason.** Kappa and error profiles are only meaningful if
the definitions do not change while labelling; later changes mean a new version, and versions are
not pooled.

**Changes** (full table at the end of `eval/codebook.md`):
- Rule 1 now labels the first error *the answer depends on*.
- Rule 6: an error on a correct response gets a location and the new flag `CORRECT_DESPITE_ERROR`.
- Rule 7: states are read literally, so a placeholder asserts its value.
- Rule 9: location follows content, not section.
- Rule 10: a constant the problem does not give.
- Rule 11: a reported value that is not from the working gives flag `ANSWER_UNSUPPORTED`; the
  DERIVATION/ANSWER boundary is defined.
- Rule 12: S2 is judged against its state (`STATE_ERROR_INHERITED` widened; a correct refusal is
  `NONE` + `STATE_INSUFFICIENT`).
- New flags `STATE_VACUOUS` and `TARGET_LEAKED`.
- `VP` covers an unread figure; `LD` can sit at REGIME in A and S2; the SP tie rule is extended;
  `CHANGE_MISSED` is allowed at any location.
- Decided: dissociation on a correct response is reported separately from accuracy.

`judge.py validate` enforces the new flags' conditions and the `CORRECT_DESPITE_ERROR` pairing;
`INCOMPLETE` no longer needs a skill. Locations, the skill codes and the record format are
unchanged, so v0.2 labels map to v1.0 by rule. The 48 labels were redone under v1.0 (20 changed,
all valid) and are kept as the judge's first v1.0 labels.

**What the sample already shows** (48 responses, not a result):
- gemma4's errors start early: 6 perception errors (`SCENE.figure` · `VP`), 10 of 12 S/S1 states
  vacuous, 4 answers not from its own working.
- qwen3.8 answers 11 of 18 correctly (gemma4: 3 of 18) and has no error in 13 of its 24
  responses; its errors come later in the solution (REGIME, EVOLUTION).
- `STATE_ANSWER_DISSOCIATION` appears 5 times, including 2 correct S responses whose states
  contradict their algebra: the post-hoc-narration signature the study looks for.

**Next:** decide the scope of the full labelling (suggested: all S1 states plus the incorrect
responses of A, S and S2), then the human double-labelling sample for kappa (codebook §6).

## 41. Scope of the error labelling (2026-10-12)

**Decision (user).** Label two sets with codebook v1.0, both models:
- **Every incorrect S response**: gemma4 94 + 95, qwen3.8 56 + 61 = 306.
- **The A response on every problem where A is wrong and S is right**: gemma4 21 + 19,
  qwen3.8 23 + 25 = 88.

That is 394 in all (Exp 1 + Exp 2); 10 were already labelled in the step-39 sample.

**Aim.**
- The paper's two error figures: (1) error type counts for incorrect S; (2) error type counts for
  the A errors that S fixed.
- Figure 2 is the mechanism behind S > A: it shows which errors writing the states removes (for
  example, perception errors on image problems).

**Reason.**
- S is the paper's main condition, and its responses contain both states and algebra, so its
  errors span every location.
- S1 labels are dropped. The S1 states differ from S's states, but the sufficiency result rests
  on accuracy (S2 vs S is level), so S1 labels would not change a claim.
- A and S2 share the same algebra format. Labelling all of them would mostly repeat calculation
  labels, at about five times the cost.
- Not labelled: correct S responses. So `STATE_ANSWER_DISSOCIATION` on correct answers is not
  counted; 2 turned up in the 48-response sample. This is a limitation to state in the paper.

The human agreement sample is scaled to about 80 responses drawn from this set (codebook §6).
`judge.py next --scope paper` serves only these responses, and `validate` reports how many of
the in-scope responses are labelled.

## 42. Error labelling of the paper's set completed (2026-10-12)

**Aim.** Label every response in the step-41 set with codebook v1.0, so the two error figures
rest on a complete set rather than a sample. **Reason.** A partial set would let the order of
labelling (originals first, then variants) bias the counts.

**Done.** All 394 in-scope responses are labelled and pass `judge.py validate`: gemma4 229/229,
qwen3.8 165/165 (`eval/judgements/*.labels.jsonl`; outside the set, the 48 step-39 labels remain).

**How the codebook was applied where it was not explicit.** These are readings of v1.0, not
changes to it, so labels stay pooled under v1.0. They go into the codebook as worked examples at
the next version:
- A construction error (geometry, vector components, stage breakdown) written in S's EQUATIONS or
  SOLVE is located at `EVOLUTION`; in A, which has no states, the same error is `REGIME` (rule 9).
- A law or formula that is wrong in itself (invented arc field, Clapeyron without T, wrong
  stoichiometry) is `REGIME` · `SL` in both conditions.
- `STATE_ANSWER_DISSOCIATION` for a placeholder state only when SOLVE uses the contradicted
  quantity; a concrete state value that SOLVE contradicts is always flagged.
- A reported value within about 1% of its own expression counts as supported (no
  `ANSWER_UNSUPPORTED`).
- A correct value reported in the wrong unit (J as mJ, SI where nN or uC is asked) is `ANSWER` ·
  `CA`.
- Results of a numerical integration or root-finding asserted without working, and wrong, are
  `DERIVATION` · `CA` with a note ("asserted without working"); 4 cases, 3 of them qwen3.8 on the
  rocket problems.
- A response cut off before answering is labelled by an earlier visible error if there is one
  (rule 8); `INCOMPLETE` only when nothing before the cut is wrong.
- A slip in arithmetic made while writing a given (6378 + 3500 written 10178) is `DERIVATION` ·
  `CA`, not `SCENE`: location follows content (rule 9).
- `ORIGINAL_RECALLED` is used only when the runner matched the original's answer
  (`validate` enforces this); when a response reproduces the original's reasoning but the runner
  did not match (for example a sign difference), only `CHANGE_MISSED` is used and the note says so.

**For human review: 6 `GOLD_DISPUTE` labels** (location `NONE`, left out of the figures):
- 140 (gemma4 S): the item asks for two values; the key holds one.
- class:2.6 B. (both models, S): the 30 m margin the key uses is missing from the problem text.
- class:9.22 A. (qwen3.8 S): two kinematic branches; the problem does not say which.
- class:Problem 9.36 (qwen3.8 S): the key 5.83 looks like m2/m1; u1/u2 = 2.414.
- class:Problem 9.12~v1 (qwen3.8 S): "velocity relative to himself" fits both 30 (after the
  throw) and the key's 27 (his frame before the throw).

fund:4.06 (qwen3.8 S, Exp 1) is noted but not disputed: the text asks "in g units" while the unit
line and key are in m/s^2.

## 43. Error profiles: incorrect S, and the A errors S fixed (2026-10-12)

**Aim.** The paper's two error figures (step 41). **Reason.** Accuracy shows S > A; the labels
show which errors S still makes and which errors it removes.

**Method.** `python eval/error_profile.py <gemma4 results> <qwen3.8 results>` (new). It reads the
labels, checks the step-41 set is fully labelled, counts the primary skill of the first error the
answer depends on (codebook rule 1) and its location, leaves out the 6 `GOLD_DISPUTE` labels,
prints markdown tables, and writes `eval/figures/fig_errors_S.png` and
`eval/figures/fig_errors_A_fixed.png`. Skill is the "type of error" because it is defined the same
way in A and S; location is not (A has no EVOLUTION).

**Figure 1, incorrect S** (gemma4 187, qwen3.8 113):
- Calculation is the largest type: gemma4 64 (34%), qwen3.8 26 (23%).
- Spatial errors together: SP.dir 21 + 24, SP.geom 11 + 18. For qwen3.8 they are 37% of its
  errors, its largest group.
- Visual perception 22 + 12, all on image problems (34 of 138 image-problem errors).
- Wrong law or formula 25 + 15; wrong assumption 14 + 6; logical/reading 18 + 5.
- Location: qwen3.8's errors sit later in the solution (EVOLUTION 43 of 113); gemma4's are spread
  from SCENE (48) to DERIVATION (56).
- States carry little: `STATE_VACUOUS` on 89 of 187 gemma4 and 46 of 113 qwen3.8 incorrect S
  responses; `STATE_ANSWER_DISSOCIATION` 17 + 7.
- Experiment 2: `CHANGE_MISSED` 16 + 9, `ORIGINAL_RECALLED` 9 + 6.

**Figure 2, A errors that S fixed** (gemma4 40, qwen3.8 48):
- Calculation 40 of 88 (gemma4 16, qwen3.8 24). 19 of these 40 are A stopping at a substitution
  and reporting a number that does not follow from it (`ANSWER_UNSUPPORTED`). In all, 32 of the 88
  carry that flag.
- The other 48 errors are reasoning errors S avoided: law/formula 12, spatial 13 (SP.dir 7,
  SP.geom 6), assumption 5, decomposition 5, logical/reading 5, visual perception 4, route 3,
  abstract reasoning 1.

**Caveat for the paper.** Part of S's gain over A is a format effect: A's output ends in a
substitution line, which invites reporting a number without evaluating it. Reasoning errors
(48 of 88) are the part the states plausibly fix. Figure 2 should show the split, or the text
should state it. The figures count first errors only; responses with more than one error are
counted once.

**Next:** human double-labelling of about 80 responses from this set for kappa (codebook §6);
human review of the 6 gold disputes.

## 44. Annotation dashboard for the human agreement check (2026-10-12)

**Aim.** Let a human label responses with codebook v1.0 in the browser, for the agreement check
of codebook §6. **Reason.** Kappa needs a second labeller working blind to the judge, with the
same codes and checks, and labels in the same record format so the two can be compared per field.
Writing JSON by hand would invite format errors and make the human slower than the judge.

**What was built.** `eval/annotate.py`, a local page (loopback only) in the style of `review.py`:
- Shows each response with the problem text and figure, ground truth, prediction, the gold facts
  (click to cite) and, for S2, the stage-1 state.
- Offers only the codes the condition allows: no EVOLUTION in A; SCENE.figure only on image
  problems; Exp-2 flags only on variants; CORRECT_DESPITE_ERROR only on correct responses.
- Checks on save with `judge.check_label`, the per-label checks factored out of
  `judge.py validate` (behaviour unchanged; both runs still validate).
- Saves to `eval/judgements/<stem>.human.labels.jsonl` with an `annotator` field. The judge's
  file is never written.
- Keeps the check blind: the judge's labels are hidden unless the dashboard is started with
  `--compare`, and then shown only for responses already labelled.

**Agreement sample.** On first start the dashboard drew 80 responses from the step-41 set into
`eval/judgements/agreement_sample.json` (seed 20261012): 10 per model x condition (S, A) x
modality (image, text). Responses the judge marked GOLD_DISPUTE were not eligible. The sample is
read back, never redrawn, so it cannot shift during labelling.

**Tested** by API calls against a running server:
- A figure is served for an image problem.
- An invalid label returns the validator's messages and is not saved.
- A valid label saves.
- The judge's label appears only after saving in compare mode.
- Delete works.
- A cross-origin-style POST is refused.

The test label was removed. The page's JavaScript passes `node --check`, but the page has not been
looked at in a browser yet.

**Next:** the human labels the sample. Then a kappa script compares
`*.human.labels.jsonl` with the judge's labels per field: location, skill, each flag.

## 45. Rule 1 when an earlier error cannot affect the answer; problem 91 relabelled (2026-10-12)

**Question (user, while annotating).** Problem 91, S: the model uses a wrong arc-field formula,
then declares the field at each arc's centre zero "by symmetry" and reports 0. Which error is
labelled?

**Answer: the later one.** Codebook v1.0 rule 1 labels the first error *the answer depends on*;
an earlier error that cannot change the answer goes in `notes`. The test is a counterfactual on
the response's own reasoning: fix only that error and keep everything else as written.
- If the reported answer would change, the answer depends on that error.
- The earliest error that passes the test is labelled.

In 91, correcting the formula, the radius or the charges still gives 0, because the symmetry claim
discards every computed field. Correcting the symmetry claim changes the answer. So the label is
the symmetry claim.

When both errors would change the answer (e.g. 82, 92, 3.40, 91~v1, where the later error is the
bigger one), the earlier one is labelled and the later one is noted, as before.

**Correction.** gemma4 91 S had been labelled at the earlier scene error (`SCENE.text` · `CA`),
which misapplies rule 1. It is now `EVOLUTION` · `AR`, with the earlier errors in `notes`.
A search of the notes for the same pattern found no other case where the labelled error could not
affect the answer.

Figure 1 and results.md §7 are updated: gemma4 `CA` 65 → 64, `AR` 1 → 2, `SCENE.text` 24 → 23,
`EVOLUTION` 42 → 43.

## 46. Calculator conditions A+calc and S+calc: built, not yet run (2026-11-12)

**Aim.** Separate arithmetic from reasoning. A and S are run again with a calculator tool, so
neither condition has to do arithmetic itself. **Reason.**
- Calculation is the largest error type in incorrect S responses: gemma4 64 of 187, qwen3.8 26 of 113
  (step 43).
- Step 43's caveat says part of S's gain over A may come from a format effect (A reporting a number
  that does not follow from its own substitution). If S still beats A when the tool does the
  arithmetic, S's gain is not a calculation effect.
- These are new conditions. The runs of record stay as they are, because their calculation errors
  are a finding of the study.

**Why a local calculator and not Wolfram Alpha.**
- The GPU nodes have no internet.
- Runs must stay reproducible (step 35).
- Problem text should not be sent to an outside service.
- The arithmetic needed (powers, roots, trig) is small enough for a short, safe evaluator.

**What was built.**
- `eval/calculator.py`: `calculate(expression)`, standard library only.
  - Parses the expression and evaluates only numbers, + - * / ** (with ^ read as **), and a
    whitelist of functions: sqrt, cbrt, exp, ln, log10, trig in radians, trig in degrees (sind,
    cosd, ...), abs, hypot, min, max. The only constant is pi; there is no `e`, because the prompts
    use e for the elementary charge.
  - Returns 10 significant digits, or an `error: ...` message the model can act on. A unit,
    a variable name, code, overflow or a complex result is refused. Self-tested.
- `prompts/tool_calculator.txt`: appended after PROTOCOL RULES, so the condition text is
  otherwise unchanged. It asks the model to:
  - use the tool for every computed number;
  - copy returned values as returned;
  - add `result: <tool value>` after SOLVE's substitution line and report that value in ANSWER.
- `run_pilot.py --calculator` (Ollama only; conditions A and S only):
  - `/api/chat` with `tools`; the runner loops until the model stops calling the tool.
  - Every call is evaluated locally and sent back as a tool message.
  - One 8,000-token output budget covers all rounds, as in the plain runs.
  - Caps: 40 calls, after which the tool is withdrawn, and 60 rounds.
  - Records add `calculator_calls` (expression, result, and `at`, the position in `raw_response`
    where the call was made), `calculator_rounds` and `answer_matches_calc` (the reported value
    equals a value the tool returned).
  - Violations note a response that never called the tool, tool errors, and a SOLVE without the
    `result:` line.
  - Output goes to `<set>-calc_*.json`. `--resume` refuses to mix plain and calculator records.
  - A model whose `ollama show` lacks `tools` is refused.
  - Self-tests cover the loop, the budget, the caps, the record and the guards.
- `eval/cluster/run_study.sh`: `CALCULATOR=1` (with its own resume glob and log).
- `judge.py` and `annotate.py` show each call inline as `[calculate: <expr> -> <result>]`.
- Fixed in passing: a network error on an HTTP request used `wait` before it was assigned, so the
  retry failed instead of waiting. It now waits like the other retries.
- Codebook unchanged (v1.0 is frozen). A wrong expression typed into the tool is still `CA` or
  `SL`. A possible new flag, "tool result not used or misquoted", is to be decided after
  open-coding calculator responses, as v1.0 was.

**Local test (laptop, gemma4 c6eb396dbd59, 9.6 GB, Ollama 0.40.16; not the cluster's 6.6 GB
build).** The tool interface works, but gemma4 does not use it under the protocol prompts.
- **With a short prompt:** gemma4 returns structured `calculate` calls, also after writing text
  first in the same turn.
- **With the protocol prompts: 0 tool calls in 12 responses** (A and S; addendum after PROTOCOL
  RULES, before OUTPUT, in the user message, or as a line inside the SOLVE template; thinking on
  or off).
  - It fills in the whole template in one pass and makes up the `result:` value.
  - Every made-up value was wrong. For example, √(2·9.8·23.7) = 21.55 came out as 21.52, 21.73 or
    21.78, and 2·9.8·23.7 = 464.52 as 463.08.
  - Building the prompt up block by block gave no single blocking block: calls appeared with some
    partial prompts and never with the OUTPUT template present.
  - The made-up results are themselves evidence for the error profile: the model writes
    calculator-like precision that does not come from any calculation.
- The test run's two records are kept outside the repository and are not data.

**Next.** Before a full run, check tool use on the cluster with a few pilot problems:
`CALCULATOR=1 PROBLEMS=... sbatch eval/cluster/run_study.sh qwen3.8:27b gemma4`. Count
responses with calls (`NOTE: calculator never called`). If a model rarely calls the tool, an
A+calc/S+calc comparison for it measures tool compliance, not arithmetic, and should not be run
at full scale.

## 47. Muse Glimmer 30B smoke test on the cluster; first calculator responses (2026-11-19)

**Why.** We need a second free, open model of about qwen3.8:27b's size, and the calculator
conditions (step 46) had not yet been tried with a model that calls the tool. Before any full run,
the test checks four things: that the model loads under the cluster's Ollama, that it obeys
`think=false` (the parity rule, prompts/README.md), that it keeps to the protocol format, and
that it calls the tool.

**Setup.**
- `muse-glimmer:30b-q4_K_M`: Meta, Apache 2.0, 27.9B parameters, 18.2 GB, pulled into the
  scratch store.
- `eval/cluster/test_model.sh`, job 19391: cn1, one A100, 26.5 min. It queued about 15 h on
  AssocGrpGRES.
- Ollama 0.40.0. The model needs 0.32.8 or later, and reports capabilities completion, vision,
  tools and thinking, with a 131,072-token context.
- Runner settings as in the study: temperature 0, `num_ctx` 16384, 8,000 output tokens.
- Pilot set, experiment 1: 6 originals × A, S and two_stage, then the lesions, then A+calc and
  S+calc.
- Results on the cluster:
  - `eval/results/pilot_ollama_muse-glimmer_30b-q4_K_M_20261119_091128_j19391.json`
  - `eval/results/lesion_..._20261119_092528_j19391.json`
  - `eval/results/pilot-calc_..._20261119_092857_j19391.json`
  - log `eval/results/logs/slurm_test_19391.out`

**Results.**
- **Format and accuracy.**
  - All responses start with the protocol header. None was truncated (all `stop`).
  - All 6 originals are correct in A, S and answer_from_state, which is expected on the easy pilot
    set.
  - Format: A was clean 6/6, S 3/6, state_only 5/6. S's violations are the familiar kind: state
    keys missing from some snapshots.
  - Lesions: 4 of 4 testable lesions tracked. The other 2 were skipped by the lesion builder, for
    the same reasons as with the earlier models.
  - S/A output-token ratio 1.95. The runs of record had 1.71 (gemma4) and 1.72 (qwen3.8), and
    earlier runs 1.14 to 1.46. Hidden reasoning (below) inflates A's tokens more than S's, so
    this ratio is not comparable to theirs.
- **Calculator: 12 of 12 responses called the tool, with 0 errors.**
  - In every response, `answer_matches_calc` is true.
  - Most responses made a single call, for the final substitution (2 calls on class:2.24). The
    prompt asked for a call for every number, which is more than the model did.
  - For comparison, gemma4 made 0 calls in 12 responses under the same prompts (step 46). With
    Muse Glimmer, the A+calc/S+calc contrast does measure the arithmetic.
  - Three calculator responses used markdown bold, which is a format violation.
- **`think=false` is not obeyed in the visible output, but the model still reasons hidden.**
  - The response has `thinking` empty and `reasoning_chars` 0, so the runner's hidden-reasoning
    check (run_pilot.py, the `reasoning_chars` test) does not fire.
  - But the token count does not match the visible text:

    | Probe on the ball-drop problem | Output tokens | Characters |
    |---|---|---|
    | `think=false` | 649 | 430 of content (about 190 tokens of text) |
    | `think=true` | 1,143 | 2,469 of thinking + 439 of content (2.5 per token, consistent) |

  - Over the pilot, the visible text runs at a median of about 0.9 characters per output token in
    A and 1.5 in S. The runs of record had 2.2 and 2.4 to 3.0 (gemma4, qwen3.8, llama4:scout).
    The lowest single gemma4 or qwen3.8 response was 1.44.
  - So with `think=false`, an estimated 40–60% of Muse Glimmer's output tokens are reasoning that
    Ollama generates and drops. The model's card sets reasoning strength from the system prompt
    and documents no way to turn it off.

**Decision.** Muse Glimmer is not a drop-in third model for the main A vs S comparison. A hidden
reasoning channel of this size breaks the parity rule, because the visible protocol is no longer
the only place the model works.
- It can be used only if hidden reasoning is recorded as a covariate, or switched off. Its
  content cannot be seen, only its estimated size.
- It is the first model that makes the calculator conditions meaningful.

**Next (not done).**
1. Try turning reasoning down or off: a "Reasoning strength: low" line, or a raw `/api/generate`
   call that shows what the dropped tokens are.
2. Add a visible-characters-per-token check to the runner's parity guard, so that dropped
   reasoning is flagged even when `thinking` comes back empty.
3. Decide whether to run A+calc/S+calc at scale with Muse Glimmer, and with qwen3.8 after a tool
   check of its own.

## 48. Tool-use tests of qwen3.8 and gemma4; Muse Glimmer full runs submitted (2026-11-21)

**Why.** Step 47 showed that Muse Glimmer reasons hidden. These tests had two aims:
- find out directly whether the two run-of-record models do the same;
- before any full calculator run, find out whether they call the calculator tool. Step 46 tested
  gemma4 on the laptop build only.

**Setup.** `eval/cluster/test_model.sh`, the same smoke test as step 47.
- Job 19524: qwen3.8:27b (`qwen3.8:27b-q4_K_M`, 27.3B parameters), 9 min on cn2.
- Job 19525: gemma4 (the cluster's 6.6 GB build, 7.5B parameters), 6.5 min on cn2.
- Both queued about 30 h on AssocGrpGRES.
- Results files: `eval/results/{pilot,lesion,pilot-calc}_ollama_{qwen3.8_27b,gemma4}_20261121_*_j1952{4,5}.json`.

**No hidden reasoning in either run-of-record model.** With `think=false`, the visible text accounts
for the output tokens:

| Model | `think=false` | `think=true` |
|---|---|---|
| qwen3.8 | 202 output tokens for 448 characters (2.2 per token) | 1,518 tokens, 2,097 characters of thinking |
| gemma4 | 266 tokens for 524 characters (2.0 per token) | 694 tokens, 1,215 characters of thinking |

Both models obey `think`, and the step-47 problem is specific to Muse Glimmer. The runs of record
are unaffected.

**Plain pilot.** Correct answers out of 6:

| Condition | qwen3.8 | gemma4 |
|---|---|---|
| A | 6 | 2 |
| S | 4 | 3 |
| answer_from_state | 5 | 2 |

Lesions:
- qwen3.8: 2 of 2 testable tracked (139's control was wrong).
- gemma4: no lesion control was correct.

**Calculator: 0 tool calls in 24 responses (12 per model).** Both models wrote the whole response in
one pass. Every SOLVE still has the `result:` line the addendum asks for, so its value was made up.
- The made-up values look like calculator output (up to 16 digits) and are often wrong even where
  the expression is right. qwen3.8 examples:
  - `4*sqrt(2/6)` gave "2.581988897471611" (the value is 2.3094);
  - `100*sin(17 deg)/(100*cos(17 deg)+70)` gave 0.1485 (0.1765);
  - the Coulomb force gave 1.48e-26 (4.68e-19).
- One gemma4 response wrote "Let's use the calculator tool for the final expression" and then did
  not call it.
- Accuracy fell with the addendum, from the plain pilot to the calculator pilot:

  | | qwen3.8 | gemma4 |
  |---|---|---|
  | A | 6/6 → 2/6 | 2/6 → 3/6 |
  | S | 4/6 → 2/6 | 3/6 → 0/6 |

  The prompt to rely on a tool, when the model does not call it, makes it report a guessed number
  in place of its own working.
- This agrees with step 46 (laptop gemma4: 0 of 12) and contrasts with Muse Glimmer (12 of 12,
  step 47).

**Decision.**
- No full calculator runs for qwen3.8 or gemma4. With 0 calls, A+calc and S+calc would measure
  made-up tool output, not arithmetic.
- The calculator conditions are run for Muse Glimmer only.
- The fabricated `result:` values are worth a sentence in the paper, as further evidence on how
  these models produce numbers. They are not a calculator condition.

**Muse Glimmer full runs submitted** (06:31, on the user's instruction, without waiting for this
analysis):
- Job 19653: `sbatch --mem=40G --time=20:00:00 eval/cluster/run_study.sh muse-glimmer:30b-q4_K_M`.
  The full study, 1,008 calls plus lesions.
- Job 19654: `CALCULATOR=1 sbatch --mem=40G --time=12:00:00 eval/cluster/run_study.sh
  muse-glimmer:30b-q4_K_M`. A+calc and S+calc, 504 calls.
- Plain prompt fingerprints in its step-47 test equal the runs of record's (dd09939932, 65c63ac3de,
  e3c47ff7f8, a86d4b4ca7).
- Its results carry the step-47 caveat: there is hidden reasoning with `think=false`, so its A vs S
  comparison is not parity-clean, and it is reported apart from gemma4 and qwen3.8. Hidden reasoning
  per response can be estimated from output tokens against visible characters.

## 49. Paper: main results of the runs of record added (2026-11-21)

**Aim.** Move the main results of gemma4 and qwen3.8 (results.md §1–7, step 38 lesions) into
`paper/main.tex`, which had placeholders in every results slot.

**Reason.** The study's main findings existed only in results.md and this log.

**Results added.**
- Main accuracy table: all, text and image, with S−A.
- Lesion table: applied, valid, tracked, unchanged, other, overrides. Recomputed from the lesion
  files of record:
  - gemma4: 72 applied, 10 valid (5/1/4);
  - qwen3.8: 67 applied, 41 valid (36/0/5);
  - 0 overrides for either model.
- Variants table: original against variant, p, recalled.
- Error-type table (step 43).
- An appendix table by modality and regime.
- Results paragraphs (accuracy, errors, sufficiency, lesions, variants) and the abstract,
  introduction and contribution findings.
- Sign-test p-values for the regime split were computed here: qwen3.8 dynamic 9/3 p = 0.146,
  spatial 13/10 p = 0.678; gemma4 dynamic 8/8 p = 1.0, spatial 10/4 p = 0.180.

**Method text corrected to match what was run.** These had drifted from the design:
- S: it is states followed by A's algebra (step 31), not "answer read off the final state". S2
  solves in A's format (step 33).
- A is no longer called length-matched. S/A length (1.71×, 1.72×) is reported as a covariate.
- Decoding:
  - Runs under fixed settings are byte-identical (step 35), so the old "not reproducible" claim
    and its "Appendix X" placeholder are gone.
  - The truncation counts of the runs of record (1 and 5) replace "no reported response reached
    its limit".
  - The thinking-off check of step 48 is stated.
- Error labels:
  - the 394-response scope (step 41);
  - the 80-response human sample (step 44; it was "about 150");
  - the codebook frozen before labelling, not before the run;
  - the judge's family differs from all the evaluated models.

**Still open (`\tbd`).** Further models (Muse Glimmer, jobs 19653/19654), κ, the judge's model
version, the overview figure, the release URL. LaTeX is not installed on this machine, so the
paper was not compiled. A script found no mismatched environments, undefined references or
citations, unbalanced braces or math, or wrong column counts in the new tables.

## 50. Muse Glimmer runs: results, and why they are not comparable (2026-11-28)

**Aim.** Score the two Muse Glimmer runs submitted in step 48: the standard study (job 19653) and
A+calc/S+calc (job 19654). Decide whether Muse Glimmer can join the paper's main comparison.

**Files** (downloaded through the bridge, md5 checked):
- `study_ollama_muse-glimmer_30b-q4_K_M_20261121_110950_j19653.json`: complete, 1,008 records,
  0 errors, 17 truncated at 8,000 tokens.
- `lesion_ollama_muse-glimmer_30b-q4_K_M_20261122_005536_j19653.json`: complete.
- `study-calc_ollama_muse-glimmer_30b-q4_K_M_20261122_083004_j19654.json`: partial. 471 of 504
  records, because the job hit its 12 h limit at problem 236/252. 14 records are HTTP 500 errors
  from Ollama's parser for the model's tool calls ("missing ATEM func").

**Study (no calculator).** From `python eval/analyze_run.py <study> <lesion>`.

| | A | S | S2 | S vs A (only S / only A, p) |
|---|---|---|---|---|
| Exp 1 originals | 107/130 (82%) | 97/130 (75%) | 103/130 (79%) | 4 / 14, p = 0.031 |
| Exp 2 variants | 104/122 (85%) | 105/122 (86%) | 101/122 (83%) | 6 / 5, p = 1.00 |

- S is *behind* A on originals, the opposite of gemma4 and qwen3.8. Truncation does not explain
  this: with pairs that have a truncated response removed, the counts are 3 / 13.
- S2 vs S: p = 0.29 (Exp 1) and 0.50 (Exp 2). The states are sufficient here too.
- Variants are not harder: in S, the variant is right more often than the original (19 vs 5,
  p = 0.007). Only 1 to 3 variant answers per condition equal the original's answer.
- Lesions: 58 applied, 45 valid (control correct). 43 tracked, 0 unchanged, 2 other, 0 overrides.
- Hidden reasoning is larger than in the smoke test (step 47). Visible characters per output token
  are A 0.44, S 0.94, S1 1.03 and S2 0.56; normal text is about 2 to 3. `reasoning_tokens` is 0 in
  every record, so the runner's guard did not catch it. S/A length ratio is 1.27, against 1.7 for
  the other models.

**Calculator run (partial, compared with the same problems without the calculator).**

| | n | with calc | without | only calc / only without, p | used the tool |
|---|---|---|---|---|---|
| Exp 1 A | 128 | 84 | 105 | 1 / 22, p < 0.001 | 128 |
| Exp 1 S | 128 | 86 | 97 | 8 / 19, p = 0.052 | 123 |
| Exp 2 A | 102 | 71 | 87 | 2 / 18, p < 0.001 | 98 |
| Exp 2 S | 99 | 63 | 84 | 3 / 24, p < 0.001 | 98 |

- The calculator lowers accuracy. Most lost problems are runs that never reach an answer: of the
  83 lost, 77 have no parseable answer and 52 hit the 8,000-token limit. The model makes 5 to 6.5
  calls per response and often repeats the same expression.
- Visible characters per token fall further, to 0.16 to 0.44, so the token budget goes to hidden
  reasoning between calls.

**Recommendation (not yet agreed with the user).** Keep Muse Glimmer out of the main A vs S tables. Its hidden reasoning breaks the
parity rule (step 47): S−A for this model measures visible states on top of a hidden chain of
thought, not the effect of writing the states. Its results can go in a clearly separated section
or appendix as a reasoning model, with characters per token reported. The calculator run is not
worth finishing as is: at this token limit the tool adds truncations, not accuracy.
