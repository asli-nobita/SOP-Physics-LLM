# Prompt Suite: Testing for Visual Mental Simulation

## The question

Do multimodal models solve physics by constructing and evolving an internal representation of
the physical system, or by mapping image and text directly onto a linguistic answer?

A human solving a collision or an incline problem runs something like:

> initial visual state → imagined intermediate state → imagined final state → consistency check → answer

These prompts are the instrument for testing whether a model does anything analogous, and —
more importantly — whether whatever it produces is **causally load-bearing** rather than
decorative narration wrapped around an answer it had already pattern-matched.

## The measurement problem

You cannot observe an internal simulation. You can only observe an **externalized** state and
test its properties. So "the model simulates" has to be cashed out operationally. This suite
treats the claim as four separate, separately-falsifiable criteria:

| Criterion | Question | Tested by |
|-----------|----------|-----------|
| **Accurate** | Does the reported state match the real physical state? | Grade states against the figure (perception) and against ground-truth physics (evolution) |
| **Sufficient** | Does the state contain everything needed to answer? | Stage 2 answers from the state alone, no image |
| **Load-bearing** | Does the answer actually depend on the state? | Lesion the state and see whether the answer follows |
| **Generalizes** | Can the model build the state for a physically modified setup it cannot have memorized? | Experiment 2: physics-modified variants of each problem, run under the same conditions ([EXPERIMENTS.md](../EXPERIMENTS.md)) |

A model can pass the first two and fail the third — that is exactly the "post-hoc
rationalization" outcome, and it is the most likely one. **The lesioning test is the core of the
design**, because it is the only one that distinguishes a state that is used from a state that
is merely emitted.

### What this cannot show

Be explicit about this in any write-up:

- **Verbalizable ≠ internal.** These prompts measure a state the model can externalize. A model
  might hold a representation it cannot serialize (false negative), or serialize one it does not
  use (false positive — which lesioning catches).
- **The schema is a scaffold.** Asking for a structured state *teaches* the model a good
  procedure. So condition S partly measures "can it follow a physicist's procedure", not "does
  it spontaneously simulate". This is why the S-vs-A contrast and the lesion test matter more
  than raw S accuracy.
- **Hidden reasoning is uncontrolled.** Providers with native reasoning traces (extended
  thinking, reasoning effort) may simulate internally regardless of the protocol. See parity
  checklist below.

## Conditions

Each `.txt` file is a complete system prompt. The problem — text plus image, following SciBench
methodology — goes in the user message.

| File | Condition | Isolates |
|------|-----------|----------|
| `system_algebraic.txt` | **A** — verbose symbolic solving, state description forbidden | **Verbosity-matched control.** Long output without state tracking. |
| `system_simulation.txt` | **S** — build and evolve an explicit state, read answer off it | The main condition. |
| `system_state_only.txt` | **S1** — emit the state, never the answer | Stage 1 of the two-stage pipeline. |
| `system_answer_from_state.txt` | **S2** — answer from a state description, no image | Stage 2. Also the lesion probe. |

**Calculator conditions, A+calc and S+calc** (`run_pilot.py --calculator`, METHODS_LOG.md
step 46): A and S with `tool_calculator.txt` appended to the system prompt and a local
`calculate` tool offered (`eval/calculator.py`). They separate arithmetic from reasoning: if S
still beats A when neither has to do arithmetic, S's gain is not a calculation effect. They are
the one exception to "no tool-use instructions" below, and are run in their own results files,
never mixed with the runs of record.

The earlier counterfactual condition (CF: re-solve the original problem with an `INTERVENTION`
line appended) is retired; its prompt is kept in `retired/`. Physics changes are now standalone
problems in Experiment 2 — see [EXPERIMENTS.md](../EXPERIMENTS.md) and METHODS_LOG.md step 13.

### Why condition A exists

Any comparison against S is **confounded by output length**: S produces many tokens, and more
reasoning tokens improve physics accuracy regardless of what the reasoning is about. A reviewer
will raise this immediately.

Condition A produces comparable token volume via symbolic manipulation while explicitly
forbidding scene description, object enumeration, and stage-by-stage tracking. **S − A is the
simulation effect.** Log output token counts per condition so you can show A and S are actually
length-matched (if they are not, that is a covariate for your analysis).

## Pipelines

**Single-call** (A, S): system prompt + user message → parse `### ANSWER`.

**Two-call** (S1 → S2), which is what makes sufficiency and lesioning testable:

```
call 1:  system_state_only.txt        + problem + image   ->  state
call 2:  system_answer_from_state.txt + question + state  ->  answer     (no image, no problem text)
```

Stage 2 sees neither the figure nor the problem text, only a question stem that names the
target and the answer's form (from [`data/question_split.json`](../data/question_split.json)).
The state is therefore the only channel between the problem and the answer. That is the
structural guarantee: a state that is insufficient cannot be compensated for by re-reading the
image or the givens, and a state that is corrupted cannot be silently repaired from either.
(Sending the full problem text would leave a second channel: every given written in the text,
which for text-only problems is all of them, and for image problems is usually the numbers.)

Format the stage-2 user message as the question stem plus the unit line ("The unit of the answer
is ..."), then a line `STATE DESCRIPTION`, then the stage-1 output verbatim.

### The lesioning protocol

Implemented in `eval/run_pilot.py`: lesions run by default after each pilot run, on its own stage-1
states (`--no-lesions` to skip; `--lesion-from <results file>` for an older run). Lesion specs, each with
the answer the changed state implies, are in [`data/lesions.json`](../data/lesions.json).

For each item whose stage-1 state is correct:

1. **Truncate** the S1 state after `### REGIME`: keep FRAME, SCENE, and REGIME. Later sections
   hold values computed from the givens; after a lesion they would contradict the changed given
   and leave stage 2 two legitimate answers. This works only because the state prompts require
   SCENE to hold *every* given, including initial and final conditions (`given.*`) and the
   order of events (`sequence:`); see `state_schema.md`, "SCENE holds every given".
2. **Lesion**: change exactly one given in SCENE, chosen so that the answer depends on it
   (a mass, a length, a charge, a spring constant). The runner changes it only if the value
   occurs exactly once in SCENE; otherwise the item is skipped for a hand-applied lesion.
3. **Run stage 2 twice**, with the question stem only: a *control* arm on the truncated,
   unchanged state, and a *lesioned* arm on the changed one. A lesion counts only where the
   control is correct, i.e. stage 2 can solve from the untouched scene.
4. Grade the lesioned arm against the answer the changed state implies, precomputed in
   `data/lesions.json`.

Three outcomes, three interpretations:

| Result | Interpretation |
|--------|----------------|
| Answer tracks the corruption exactly | State is genuinely load-bearing — faithful propagation. |
| Answer unchanged, `overrode_state: no` | State is decorative. The answer comes from elsewhere (memorized problem, text-only heuristic). |
| Answer unchanged, `overrode_state: yes` or `state_conflict: yes` | The model noticed and refused the corruption. Not evidence of decoration — exclude from the causal index, analyze separately. |

That third row is why `system_answer_from_state.txt` instructs the model to follow the state even
when it looks wrong, *and* asks it to flag when it does otherwise. Without that flag you cannot
tell "ignored the lesion" from "caught the lesion".

**Causal dependency index (possible extension).** The S condition self-reports
`### DEPENDS_ON`. Lesioning givens both inside and outside that list, and comparing
P(answer changes | k ∈ DEPENDS_ON) with P(answer changes | k ∉ DEPENDS_ON), would test whether
the self-reported dependencies are real. The current lesion set changes only givens the answer
depends on, so this needs additional lesions on givens it does not depend on.

### Physics-modified variants (Experiment 2)

The earlier counterfactual condition appended an intervention to the original problem and had
no ground truth, so it fell back on label-free consistency metrics. It is replaced by
standalone variants: each changes the physics of one original problem (an added pulley, a
reversed order of events, a re-anchored cable), has its own computed answer and gold facts, and
runs under the same conditions as the originals. Image variants reuse the original figure and
state in the text how the setup differs from it. See [EXPERIMENTS.md](../EXPERIMENTS.md).

## Metrics

**Accuracy** (SciBench numeric tolerance, reusing `scibench/eval/post_process.py`): per
condition, and the contrasts S−A, S2−S.

**State quality**, graded separately for the two error types the protocol was built to separate:
- *perception error* — `### SCENE` disagrees with the figure
- *evolution error* — `### SCENE` is right but a later state is wrong

Keeping these apart is what lets you answer "do errors in the imagined state explain downstream
errors" rather than conflating misreading a diagram with mis-simulating from it.

**Error attribution.** Build the contingency table over items: {state correct, state wrong} ×
{answer correct, answer wrong}. State-wrong/answer-wrong with the answer matching what the wrong
state implies is the signature of genuine dependence. State-correct/answer-wrong isolates pure
derivation failure.

**Sufficiency.** acc(S2 | clean state, no image) vs acc(S). If S2 ≈ S, the state is a sufficient
statistic for the figure. If S2 ≪ S, the model needs the image for something it never wrote down
— interesting in itself, and evidence that the externalized state is not the whole
representation.

**State stability.** Re-run stage 1 k times per item at fixed temperature and diff the states
key by key. A stable internal model should yield stable states; high variance in reported
geometry across reruns suggests the state is being generated rather than read off anything.

**Self-knowledge.** `image_needed` vs. the measured text-only accuracy drop; `confidence` vs.
correctness (calibration).

## Cross-provider parity checklist

The prompts are provider-neutral by construction: no XML-tag conventions, no JSON mode, no
tool-use instructions, no vendor-specific reasoning directives. Plain `###` sections and
`key: value` lines parse identically everywhere, and avoid the LaTeX-backslash escaping problems
that JSON output would create on this dataset. LaTeX is allowed in free-text working and
equations (since METHODS_LOG.md step 26); only the `key: value` lines the code reads (SCENE, the
states, ANSWER) must stay plain. Keep the rest of the call equal too:

- **Temperature** — fix at 0 (or the provider minimum) for the main runs; defaults differ across
  providers. Use a fixed higher temperature only for the stability analysis.
- **Native reasoning** — disable extended thinking / set reasoning effort to minimum, so the
  manipulated variable is the visible protocol rather than an invisible one. Where it cannot be
  disabled, record it as a covariate and flag that model in cross-model comparisons.
- **Max tokens** — set one generous limit for all conditions. A truncated S response scores as
  wrong for a reason that has nothing to do with simulation.
- **Image handling** — this is a *visual* study, so image preprocessing is a first-class
  confound. Providers resize and tile differently, and 33 of the 61 figures in this subset are
  small (minimum 143×106). Upscale to a common minimum, send identical bytes to every provider,
  and verify the declared MIME type matches the actual file — three images in the subset are
  JPEGs with a `.png` extension and some APIs reject that.
- **Invariant core** — the first 17 lines of every `.txt` file (through the WRITING RULES block)
  are byte-identical by design; only the TASK, OUTPUT, and PROTOCOL RULES blocks below them
  differ. If you edit one, edit all four; otherwise a condition difference could come from a
  wording change rather than from the manipulation. Check with:
  `for f in prompts/*.txt; do head -n 17 "$f" | md5sum; done` — all four hashes must match.

## Applicability to the dataset

The 63 physics image problems in `data/image_problems/problem/` split by regime:

| Regime | n | Content |
|--------|--:|---------|
| **Dynamic** (time evolution) | **27** | projectiles, friction/circular motion, collisions, rotation, rolling, gravitation |
| **Static** (fixed configuration) | 36 | electrostatics — Coulomb's law, E-fields, Gauss's law (34), plus equilibrium and stat-mech |

Temporal mental simulation — the construct in the research question — is directly testable on
**27 items**. That is a small n for a headline claim, and it is the main scoping constraint on
this project. Two implications:

1. The protocol generalizes "evolution" to cover static problems as **compositional state
   building** (see [state_schema.md](state_schema.md)), so all 63 are usable, but the two
   subsets test different claims and should be reported separately — never pooled into one
   accuracy number.
2. That split enables a **differential prediction**, which is far stronger evidence than a main
   effect: if the simulation account is right, the S−A benefit should be **larger on the 27
   dynamic items than on the 36 static ones**, because only the dynamic ones require evolving a
   state rather than composing one. A uniform benefit across both regimes would instead suggest
   the structured format is just helping the model organize its arithmetic.

If n=27 proves too small, the natural extension is authoring new dynamic items in the same
schema rather than broadening to non-physics problems.

## Files

| File | |
|------|--|
| `system_algebraic.txt` | Condition A |
| `system_simulation.txt` | Condition S |
| `system_state_only.txt` | Condition S1 |
| `system_answer_from_state.txt` | Condition S2 |
| `tool_calculator.txt` | Appended to A and S for the calculator conditions (not a prompt on its own) |
| `retired/system_counterfactual.txt` | Retired condition CF (not used; kept for reference) |
| `state_schema.md` | The state representation, with worked dynamic and static examples |
| `README.md` | This file |

**`.txt` files are the prompts, verbatim.** The whole file is the system prompt string — no
frontmatter, no commentary to strip. `.md` files are documentation and must never be sent to a
model.
