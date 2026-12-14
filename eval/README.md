# Pilot Runner

`run_pilot.py` runs the [prompt suite](../prompts/README.md) on 5 problems against either a
hosted model via **OpenRouter** or a **local model served by Ollama** — no forced dependency on
a hosted API. Both backends speak an OpenAI-shaped chat-completions API (Ollama via its built-in
`/v1/chat/completions` compatibility layer, images included), so every prompt, the parser, and
the grader are shared unchanged; only the HTTP call and model-verification step differ.

**Its job is format compliance, not accuracy.** A dozen problems cannot tell you whether a model
is good at physics. They can tell you whether the prompts parse, whether the grader handles the
unit conventions, and what a full run will cost — which is what you need before spending
63 × 5 × N calls.

## Usage

```bash
python eval/run_pilot.py --self-test
```
Offline. Checks the parser, grader, unit scaling, compliance rules, prompt-file integrity, and
problem loading. No API key needed. Run this after editing any prompt.

```bash
python eval/run_pilot.py --dry-run
```
Builds every request without sending one. Confirms images load and problems resolve.

```bash
export OPENROUTER_API_KEY=sk-or-...
python eval/run_pilot.py --model openai/gpt-4o-mini
```
The real thing, against a hosted model. Default is 5 problems × {algebraic, simulation, two_stage}
= 20 calls (two_stage is two calls per problem).

```bash
ollama pull qwen2.5vl:7b        # any vision-capable model you have locally
python eval/run_pilot.py --backend ollama --model qwen2.5vl:7b
```
The same thing against a local model. No API key, no cost, nothing leaves your machine. Needs
`ollama serve` running (default `http://localhost:11434` — override with `--ollama-url` or
`$OLLAMA_HOST`) and the model already pulled. Pick a model that's actually vision-capable
(`qwen2.5vl`, `llama3.2-vision`, `llava`, `gemma3`, ...) — a text-only model will be rejected
before any calls are made, since this benchmark is visual.

**Size the model to your hardware, or a call will just never return.** Verification prints the
model's on-disk size and warns above ~12 GB, because that symptom is easy to mistake for a
script bug: on a real test (RTX 3050 laptop, 4 GB VRAM, 16 GB system RAM), a 27B model (17.7 GB)
made Ollama offload almost nothing to the GPU (`size_vram` in `/api/ps` was ~165 MB) and the
weights alone exceeded system RAM — a plain chat completion, no image, timed out at 90s with
zero bytes back. Not slow: it was never going to finish. If you hit this:
- `curl localhost:11434/api/ps` — is the model resident but making no progress?
- `curl localhost:11434/api/generate -d '{"model":"<name>","keep_alive":0}'` — unload it
- pull something that actually fits (a 3B–8B vision model on 4–8 GB VRAM):
  `qwen2.5vl:3b`, `qwen2.5vl:7b`, `llava:7b`, `moondream`, `minicpm-v`

Useful flags: `--conditions simulation,two_stage` · `--problems 150,128` ·
`--experiment 1|2` · `--no-lesions` · `--lesion-from <results file>` ·
`--max-tokens 6000` · `--temperature 0` · `--sleep 1`

## Full run: all 130 study problems

```bash
python eval/run_pilot.py --set study --backend ollama --model gemma4 --full-log --sleep 0
python eval/run_pilot.py --set study ... --resume eval/results/study_ollama_gemma4_<stamp>.json
```
`--set study` runs both experiments: the 130 originals in `data/question_split.json` and the
122 counterfactual variants in `data/variants/variants.json`, 756 calls per model, followed by
the lesions on the run's own stage-1 states (up to 98, two calls each). `--experiment 1|2`
runs one of them. Output goes to `study_<backend>_<model>_<stamp>.json`. `--resume` continues a
killed run in the same file, skipping every call that already succeeded.

### Calculator conditions (A+calc, S+calc)

```bash
python eval/run_pilot.py --set study --backend ollama --model gemma4 --full-log --sleep 0 --calculator
CALCULATOR=1 sbatch eval/cluster/run_study.sh gemma4        # on the cluster
python eval/calculator.py "sqrt(2*9.8*1.5)"                 # try the tool by hand
```
A and S again, with a `calculate` tool (METHODS_LOG.md step 46). The runner offers the tool
through Ollama's native `/api/chat`, evaluates each call locally with `eval/calculator.py`
(standard library only, no network), sends the result back, and loops until the model stops
calling it. The 8,000-token output limit covers all rounds together. Ollama only, and only A and
S: no S1/S2 and no lesions. `--calculator` refuses a model whose `ollama show` does not list
`tools`. Output goes to `study-calc_<backend>_<model>_<stamp>.json`, so it never mixes with the
runs of record; `--resume` refuses a file of the other kind.

Each record adds `calculator_calls` (expression, result, and `at`, the position in
`raw_response` where the call was made), `calculator_rounds`, and `answer_matches_calc` (the
reported value equals a value the tool returned). `violations` notes a response that never
called the tool, calls that returned an error, and a SOLVE without the `result:` line.
`judge.py` and `annotate.py` show each call inline as `[calculate: <expression> -> <result>]`.
`analyze_run.py` reads a calculator file as is; `--compare <plain run>` gives A and S, plain
against calculator, problem by problem.

Lesions and variants are generated, not hand-edited: change a solver or item in `data/derive/`,
then `python data/derive/build.py --check` (verify) and `python data/derive/build.py` (write).

## Error labels (Claude as judge)

```bash
python eval/judge.py next study_ollama_gemma4_<stamp>.json --n 5   # responses still to label
python eval/judge.py validate study_ollama_gemma4_<stamp>.json      # check labels vs the codebook
python eval/judge.py summarize study_ollama_gemma4_<stamp>.json     # tables
```
Labels go to `eval/judgements/<results stem>.labels.jsonl`, one per response, in the format of
codebook section 4. `validate` rejects codes outside the codebook, locations a condition cannot
have, evidence that is not a verbatim quote, gold references that do not exist, and labels that
disagree with the runner's grade.

### Human labels (agreement check)

```bash
python eval/annotate.py --annotator <your name>      # http://127.0.0.1:8766
python eval/annotate.py --annotator <name> --compare # also show the judge's label after you save
```
A local page for labelling responses with the same codebook. Each response is shown with the
problem text and figure, ground truth and prediction, the gold facts (click one to cite it) and,
for S2, the stage-1 state. The form offers only the codes the condition allows; *Use selected
text* copies a quote from the response into the evidence box, and the box shows whether the quote
is verbatim. Saving runs the same checks as `judge.py validate` and refuses an invalid label.
Labels go to `eval/judgements/<results stem>.human.labels.jsonl`, never into the judge's file.

The sidebar scope *Sample* is the agreement sample of codebook section 6: 80 responses (10 per
model x condition x image/text) from the paper's set, drawn once with a fixed seed into
`eval/judgements/agreement_sample.json`. The judge's labels stay hidden unless `--compare` is
given, and then only for responses you have already labelled.

On the CSIS GPU cluster, `eval/cluster/run_study.sh` is a SLURM job. It starts a private
Ollama server on the job's GPU and runs the study set on each model given, one after another.
Models must already be pulled on the login node, into
`/scratch/users/$USER/F20230673/ollama_models`, because most compute nodes have no internet.
Submit from the project root:
```bash
sbatch eval/cluster/run_study.sh gemma4
RESUME=1 sbatch eval/cluster/run_study.sh gemma4      # continue a killed run
squeue -u $USER                                       # queue state
tail -f eval/results/logs/study_gemma4.log            # progress
```

## Reviewing and annotating results

```bash
python eval/review.py                                          # pick a file in the browser
python eval/review.py pilot_ollama_gemma4_20260913_163314.json
```
Opens a local page (http://127.0.0.1:8765, loopback only) that shows one response at a time,
split into its `###` sections with LaTeX typeset, beside the problem text, figure, ground truth
and predicted value. Filter to *To annotate* (incorrect, no note yet), *Incorrect* or *All*;
move with ←/→ or Ctrl+Enter from the note box. An `answer_from_state` response also shows the
stage-1 state it was given.

The note you type saves automatically into that record's `error_reason` key **in the results
file itself**. Records split across lines by a hand edit are rejoined on the next save, and a
file with a record that can't be parsed at all is shown but never written, so it can't lose data.

## The 5 problems

Stratified across regime and visual type — see [pilot_problems.json](pilot_problems.json) for
why each was picked.

| id | regime | topic | visual type | answer |
|----|--------|-------|-------------|--------|
| 143 | dynamic | collision, impulse | vector diagram | 2.583e5 N |
| 150 | dynamic | pulley, Newton's laws | free-body schematic | 13 N |
| 133 | dynamic | relative velocity | vector triangle | 228 km/h |
| 100 | static | charged sheets | **graph** | −1.5 (ratio) |
| 82 | static | Coulomb equilibrium | 1-D charge layout | **−14 cm** |

143 exercises the unit-power grading path, 100 is the purest perception test (values must be
read off a graph), and 82's negative answer catches sign-convention failures that a
magnitude-only problem would hide.

## Two conventions it replicates from SciBench

Both are load-bearing — get either wrong and the pilot reports failures that aren't real.

**1. The exponent lives in the unit.** Problem 143 stores `answer_number: 2.583` with
`unit: " $10^5$ N"`. SciBench strips the power off the unit, tells the model to answer in
**N**, and scales ground truth to 258300 before comparing. `strip_power()` mirrors
`remove_not()` in `scibench/eval/post_process.py`. A naive comparison of 258000 against 2.583
would score every such problem wrong.

**2. The unit is appended to the problem text** — `" The unit of the answer is N."` — exactly as
`eval_zero.py` does, so the model answers in the unit the ground truth uses.

Grading matches SciBench's `math.isclose(..., rel_tol=0.05)`. The raw relative error is also
logged, so results can be re-graded at a tighter tolerance without re-running anything.

## What the compliance checker looks for

Per-condition required sections, plus:

- code fences, markdown bold, or LaTeX (all banned by the invariant core)
- `ANSWER.value` non-numeric, missing `unit`/`confidence`, confidence outside [0,1]
- missing the SciBench-compatible `The answer is <x>` line
- **state-key mismatch across `STATE_INITIAL` / `STATE_INTERMEDIATE_1` / `STATE_FINAL`** — the
  schema requires identical keys in every state so they diff line by line; without that the
  lesioning analysis has nothing to operate on
- `state_only` emitting an `ANSWER` section, or never writing `TARGET` (answer leak — it would
  contaminate the stage-2 sufficiency test)
- `DIRECTION.target` outside {increases, decreases, unchanged}
- truncation (`finish_reason == "length"`), which otherwise looks like a wrong answer

## Reading the summary

The `clean` column (responses with zero violations) is the number that decides whether to scale
up. Aim for 5/5 per condition; investigate anything below that before the full run.

The summary also prints **simulation/algebraic output-token ratio**. That is the verbosity
control from [prompts/README.md](../prompts/README.md) — if the ratio is far from 1, the S−A
contrast is confounded by length and you need to say so or adjust. Cost per condition is
reported too; multiply by 63/5 for a full-run estimate.

## Notes

- `--model` is verified before the run — against OpenRouter's live model list, or against a
  local Ollama server's `/api/tags` (+ `/api/show` for a best-effort vision-capability check on
  newer Ollama versions) — and the script refuses a model that does not accept image input.
- Retries with exponential backoff on 429/5xx. Ollama gets a longer timeout (10 min vs. 5) since
  a local model can spend a while loading into memory or running on CPU.
- Cost is always $0 on the Ollama backend, and the file/console output is unambiguous about
  which backend produced it (`pilot_ollama_<model>_<timestamp>.json` vs.
  `pilot_openrouter_<model>_<timestamp>.json`).
- Results land in `eval/results/*.json` (JSON-lines, one record per line per call). **By
  default each line carries only `condition`, `problem_id`, `raw_response`, `ground_truth`,
  `predicted`, `correct`** (plus `error`/`skipped` when relevant) — enough to read the response
  next to the answer it should have gotten. Compliance diagnostics (`violations`,
  `sections_found`, `finish_reason`, tokens, cost, latency) are still computed and printed to
  the console during the run — that reporting *is* the pilot — just not written to the file.
  Pass `--full-log` to persist those too, e.g. if you want to re-check compliance later without
  rerunning.
- For a format pilot you should actually read a few raw responses, not just the summary.
- Image upscaling is **not** implemented (PIL isn't installed). 33 of 61 figures are small
  (min 143×106) and providers resize differently, so add this before cross-provider comparison —
  see the parity checklist in [prompts/README.md](../prompts/README.md).
