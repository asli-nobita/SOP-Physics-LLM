# TODO

- add remarks field for state-only scenario, commenting if model's states are valid or not 
- how to annotate all problems? 
- in review dashboard, add ground truth solution also to compare against

ways to improve: 
- few shot prompting 
- chain of thought prompting 
- add tool like wolfram for computation

models to consider: 
- openai: gpt5.5 
- anthropic: claude sonnet 5
- google: gemma4/gemini3.8 
- qwen3.8 
- meta: llama4 
- kimik3 

Next steps for the visual-reasoning-in-physics project. Roughly in order.

## 1. Scope the physics visual subset
- [x] Filtered `scibench/dataset/` down to physics-only content into [`data/`](data):
      - `data/image_problems/problem/` — 63 problems needing a figure (58 `fund`, 2 `class`,
        2 `matter`, 1 `stat`)
      - `data/image_problems/problem_solution/` — 4 problems where only the solution has a
        figure (3 `fund`, 1 `class`)
      - `data/text_problems/` — 4 physics subjects, text-only (`fund`, `class`, `thermo`,
        `matter` + their `_sol` files, 234 problems total; `stat` dropped as non-physics,
        6 missing-context problems removed)
- [x] Tagged the text pool dynamic / spatial / plug-in (`data/text_problems/tags.json`):
      68 problems (38 dynamic, 30 spatial) enter the simulation study.
- [x] Gold facts written: 68 text problems (`data/text_problems/gold_facts.json`) and 62 image
      problems (`data/image_problems/gold_facts.json`; folder 106 excluded as non-physics).
- [ ] Have a second person skim the gold facts, starting with entries that have `notes`.
- [ ] Decide whether to drop or fix: text `matter` 2.1(a)
      (g typo), and image folders 106 / 123 / 138 (non-physics or physical chemistry).
- [x] Wrote question stems for all 130 study problems (`data/question_split.json`); see
      METHODS_LOG.md step 6 for why image problems are included too.
- [x] Reworded the TASK block of `prompts/system_answer_from_state.txt` for question-only input.
- [x] `eval/run_pilot.py` sends the question stem (not the full problem) in stage 2.
- [ ] Re-run the pilot two-stage condition: earlier S2 results saw the problem text.
- [x] New 6-problem pilot (3 text + 3 image) with structural CF interventions and CF gold facts
      (`eval/pilot_problems.json`, `data/cf_gold_facts.json`); runner loads text problems and
      grades CF against the CF answer. METHODS_LOG.md step 9.
- [x] Reorganised into Experiment 1 (originals + lesions) and Experiment 2 (physics-modified
      variants); CF condition retired. EXPERIMENTS.md, METHODS_LOG.md step 13.
- [ ] Re-run the pilot on one model (both experiments); check format compliance, and that each
      variant's change was read as intended.
      (The 2026-10-02 gemma4 run is invalid: truncated by the 4096-token context and hidden
      thinking. Fixed in METHODS_LOG.md step 14.)
- [ ] Check the lesions (now run automatically after the pilot); hand-apply any lesion the runner
      skips as ambiguous.
- [x] Scale up: variants (122) and lesions (98, plus 24 documented non-lesions) for all
      dynamic/spatial study problems, derived by script in `data/derive/`. METHODS_LOG.md step 21.
- [ ] Write the error-category codebook for the LLM judge before judging any responses.
- [x] Extend the runner beyond the pilot file: `--set study` runs all 130 originals and the 122
      variants (756 calls per model), with `--resume`. METHODS_LOG.md steps 20-21.
- [x] Judge script with Claude as judge (`eval/judge.py`). METHODS_LOG.md step 23.
- [ ] Freeze the codebook at v1.0 (open-code the pilot responses first), then judge the full run.
- [x] Fixed the trailing `$` that `strip_power` left on 10 `$10^n ...$` units.
- [ ] Manually skim each of the 63 `image_problems/problem` images to tag *what kind* of visual
      is involved (free-body diagram, vector diagram, circuit schematic, motion/position-time
      graph, geometric setup, etc.). This taxonomy will matter for error analysis later.
- [ ] Decide whether the 4 `image_problems/problem_solution` problems are in scope for
      evaluation at all, or purely a grading aid (their question is text-only).
- [ ] Decide whether/how to use the much larger `text_problems/` pool (312 problems) — e.g. as
      a text-only control group, or sampled down to match the image-problem count for a fairer
      text vs. image comparison.

## 2. Research question — settled
- [x] Framed as: *do multimodal models perform physics via visual mental simulation, and can we
      measure whether such simulation actually occurs?* Operationalized as four criteria —
      the externalized state must be accurate, sufficient, load-bearing, and counterfactually
      responsive. See [prompts/README.md](prompts/README.md).
- [x] Prompt suite written: 5 provider-neutral system prompts in [`prompts/`](prompts).

## 3. Pick models and access
- [ ] Decide which multimodal LLMs to evaluate (at least 3 providers, so "provider-neutral" is
      actually exercised — e.g. Claude, GPT, Gemini).
- [ ] Confirm API access/keys for each.
- [ ] Per the parity checklist in [prompts/README.md](prompts/README.md): fix temperature at 0,
      disable native extended thinking / reasoning effort where possible (otherwise the
      manipulated variable is invisible), set one shared max-token limit.

## 4. Build the runner
- [x] [`eval/run_pilot.py`](eval/run_pilot.py) — runner over (condition × problem), against
      **OpenRouter** (hosted, `--backend openrouter`, the default) or **Ollama**
      (local, `--backend ollama --model <tag>`, no API key/cost). Both share the same prompts,
      parser, and grader — only the HTTP call and model-verification step differ.
      `--self-test` (offline) and `--dry-run` both pass on either backend.
- [x] MIME sniffing from magic bytes, so the 3 JPEGs named `.png` don't get rejected.
- [x] Parser for the `### SECTION` / `key: value` format, incl. optional `STATE_REVISED` and
      numbered `STATE_INTERMEDIATE_n`.
- [x] Grading at SciBench's `rel_tol=0.05`, replicating the unit-power convention
      (`answer_number` 2.583 with unit `$10^5$ N` → ground truth 258300, model told "N").
      Raw relative error also logged so results can be re-graded tighter without re-running.
- [x] Compliance checker: required sections per condition, banned LaTeX/markdown/code fences,
      state-key consistency across states, answer leakage in `state_only`, truncation.
- [x] Per-call logging of raw response, tokens, cost, latency, params.
- [ ] **Image upscaling — still missing** (PIL not installed). Needed before any cross-provider
      comparison, since 33 of 61 figures are small and providers resize differently.

## 4b. Run the pilot
- [ ] `export OPENROUTER_API_KEY=...` then `python eval/run_pilot.py --model <multimodal model>`.
- [ ] Read several raw responses by hand — the summary alone won't show you a prompt that is
      being followed in letter but not in spirit (e.g. states that are written but not used).
- [ ] Confirm the `clean` column is 5/5 per condition. Fix prompts and re-run until it is.
- [ ] Check the printed simulation/algebraic token ratio. If it's far from 1, the S−A contrast
      is length-confounded — adjust the prompts or report it as a covariate.
- [ ] Multiply the pilot cost by ~63/5 (× conditions × models) to budget the full run.
- [ ] Sanity-check problem 100's counterfactual: it's an invariance test, so the answer must
      *not* move. If it does, that's a consistency failure worth noting early.

## 5. Run experiments
- [ ] Conditions A, S on all 63 image problems × N models. S−A is the simulation effect.
- [ ] Two-stage S1 → S2 pipeline. Compare acc(S2 | clean state, no image) against acc(S) for
      the sufficiency criterion.
- [ ] **Lesioning runs** — the core of the design. For items where S1 and S2 both succeeded,
      corrupt one state key at a time and re-run S2. Lesion keys both inside and outside the
      model's self-reported `DEPENDS_ON` list, and compute the causal dependency index.
- [ ] Counterfactual runs (CF) with interventions on mass, friction, angle, velocity, charge
      sign. Metrics are *consistency* metrics — SciBench has no labels for intervened problems.
- [ ] Derive ground-truth answers by hand for ~20 stratified counterfactual items to calibrate
      those consistency metrics against real correctness.
- [ ] State stability: re-run S1 k times per item and diff states key by key.

## 6. Analysis
- [ ] Grade states for *perception* error (SCENE vs. figure) separately from *evolution* error
      (later state wrong though SCENE was right) — the separation is what lets you answer
      whether state errors explain answer errors.
- [ ] Build the {state correct/wrong} × {answer correct/wrong} contingency table. Check whether
      wrong answers match what the wrong state implies (the signature of genuine dependence).
- [ ] **Test the differential prediction**: is the S−A benefit larger on the 27 dynamic items
      than on the 36 static ones? Report the two regimes separately throughout; never pool.
- [ ] Calibration: `confidence` vs. correctness; `image_needed` vs. the measured accuracy drop
      without the image.
- [ ] Tag each of the 63 figures by visual type (free-body diagram, field/charge configuration,
      graph, circuit, geometric setup) and break results down by tag.

## 7. Write up
- [ ] Lead with the lesion result — it is the finding that distinguishes this from prior work.
- [ ] State the validity limits plainly: verbalizable ≠ internal; the schema is itself a
      scaffold; hidden native reasoning is uncontrolled.
- [ ] Limitations: n=27 for the core temporal claim, heavy single-textbook bias
      (Halliday/Resnick dominates), small source figures.

## Open questions to resolve early
- Is the final deliverable a paper/report, an internal write-up, or a reusable eval pipeline?
- Any compute/API budget constraints that limit which models/conditions are feasible? The
  lesioning runs multiply call volume (one extra S2 call per lesioned key per item), so they
  dominate the budget — decide how many keys per item to lesion.
- Is n=27 dynamic items enough for the headline claim? If not, the natural extension is
  authoring new dynamic problems in the same state schema rather than broadening beyond physics.
- Do the prompts need a pilot pass (~5 problems, 1 model) to check format compliance before
  committing to a full run? Strongly recommended — a format bug found after 63×2×N calls is
  expensive.
