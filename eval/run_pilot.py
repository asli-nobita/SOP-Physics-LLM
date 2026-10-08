#!/usr/bin/env python3
"""
Pilot runner for the visual-mental-simulation prompt suite, against OpenRouter or a
local Ollama server.

Purpose: verify FORMAT COMPLIANCE and the grading path on a handful of problems
before committing to a full run. Accuracy numbers from a pilot mean nothing;
the compliance report is the point. The two experiments it serves are described in
EXPERIMENTS.md: Experiment 1 (original problems, plus lesions via --lesion-from) and
Experiment 2 (physics-modified variants of the same problems).

  python eval/run_pilot.py --self-test              # no API key needed
  python eval/run_pilot.py --dry-run                # build requests, don't send
  python eval/run_pilot.py --model openai/gpt-4o-mini
  python eval/run_pilot.py --backend ollama --model qwen2.5vl:7b
  python eval/run_pilot.py --conditions simulation,two_stage
  python eval/run_pilot.py --experiment 2           # only the variants
  python eval/run_pilot.py --no-lesions             # skip the lesions that follow the pilot
  python eval/run_pilot.py --lesion-from <results file> --model ...   # lesions only, on an old run
  python eval/run_pilot.py --full-log             # also persist violations/tokens/cost/latency
  python eval/run_pilot.py --set study --backend ollama --model gemma4   # all 130 problems
  python eval/run_pilot.py --set study ... --resume <results file>   # continue a killed run

--backend openrouter (default): set OPENROUTER_API_KEY in the environment.
--backend ollama: needs a running `ollama serve` (default http://localhost:11434,
override with --ollama-url or $OLLAMA_HOST) and the model already pulled
(`ollama pull qwen2.5vl:7b`) -- no API key, no cost, and everything stays on your
machine. The two backends share every prompt, the parser, and the grader unchanged,
per the provider-neutral design in prompts/README.md; only the HTTP call differs.

By default the saved JSONL keeps only condition, problem_id, raw_response, ground_truth,
predicted, and correct -- enough to read a response next to the answer it should have gotten.
Compliance diagnostics (violations, tokens, cost, latency) are still computed and printed to
the console every run; --full-log persists them to the file too.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("This script needs 'requests'.  pip install requests")

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "prompts"
PROBLEMS = ROOT / "data" / "image_problems" / "problem"
TEXT_PROBLEMS = ROOT / "data" / "text_problems"
PILOT_SPEC = Path(__file__).resolve().parent / "pilot_problems.json"
# Experiment 2: physics-modified variants, id "<original id>~v<n>", each a standalone
# problem with its own answer (image variants reuse the original figure).
VARIANTS = ROOT / "data" / "variants" / "variants.json"
# Experiment 1 lesions: one given in the model's own S1 scene changed (see run_lesions).
LESIONS = ROOT / "data" / "lesions.json"
# Stage 2 (answer_from_state) sees only a question stem, never the problem text: the text
# carries the givens, which would let stage 2 bypass or repair the state. See
# prompts/README.md (two-call pipeline) and METHODS_LOG.md step 6.
QUESTIONS = ROOT / "data" / "question_split.json"
# The full Experiment 1 study set (--set study) is exactly the 130 problems with a question
# stem; regime and image_needed come from the tag files. See EXPERIMENTS.md.
TEXT_TAGS = TEXT_PROBLEMS / "tags.json"
IMAGE_TAGS = ROOT / "data" / "image_problems" / "tags.json"
RESULTS = Path(__file__).resolve().parent / "results"

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
OLLAMA_DEFAULT_URL = "http://localhost:11434"
# Timeouts differ: a local model can spend a while loading into memory (or running
# on CPU) before it produces a token; a hosted API rarely needs that long.
TIMEOUT_S = {"openrouter": 300, "ollama": 600}

CONDITION_PROMPTS = {
    "algebraic": "system_algebraic.txt",
    "simulation": "system_simulation.txt",
    "state_only": "system_state_only.txt",
    "answer_from_state": "system_answer_from_state.txt",
}

# Sections each condition must produce, per prompts/README.md. STATE_REVISED is
# conditional (only when a check fails) so it is never required.
REQUIRED_SECTIONS = {
    "algebraic": ["SYMBOLS", "EQUATIONS", "SOLVE", "FLAGS", "ANSWER"],
    "simulation": [
        "FRAME", "SCENE", "REGIME", "STATE_INITIAL", "EVENTS",
        "STATE_INTERMEDIATE_1", "STATE_FINAL", "CHECKS", "DEPENDS_ON",
        "FLAGS", "ANSWER",
    ],
    "state_only": [
        "FRAME", "SCENE", "REGIME", "STATE_INITIAL", "EVENTS",
        "STATE_INTERMEDIATE_1", "STATE_FINAL", "CHECKS", "FLAGS",
    ],
    "answer_from_state": ["USED", "DERIVATION", "FLAGS", "ANSWER"],
}
OPTIONAL_SECTIONS = {"STATE_REVISED", "STATE_INTERMEDIATE_2", "STATE_INTERMEDIATE_3",
                     "STATE_INTERMEDIATE_4"}


# --------------------------------------------------------------------------
# problem loading
# --------------------------------------------------------------------------

MAGIC = [
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
]


def sniff_mime(raw: bytes) -> str:
    """Trust the bytes, not the extension: 3 files in this subset are JPEGs
    named .png, and some provider APIs reject a mismatched declared type."""
    for magic, mime in MAGIC:
        if raw.startswith(magic):
            return mime
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"


def strip_power(unit: str):
    """SciBench convention: a unit like ' $10^5$ N' means answer_number is
    expressed in units of 1e5. Returns (base_unit, exponent).

    Mirrors remove_not() in scibench/eval/post_process.py so our numbers stay
    comparable with published SciBench results.
    """
    pattern = re.compile(r"[\$]?\ *10\^[{]?\ *(-?[0-9]+)\ *[}]?\ *[\$]?")
    m = pattern.search(unit or "")
    if not m:
        return (unit or "").strip(), 0
    base = pattern.split(unit)[-1].strip()
    # The pattern can eat the opening $ of "$10^5 \mathrm{N}$" but not the closing
    # one, leaving an unpaired $ in the unit shown to the model. Display-only fix:
    # the exponent (what grading depends on) is untouched.
    if base.count("$") % 2:
        base = base[:-1].rstrip() if base.endswith("$") else base.lstrip("$").lstrip()
    return base, int(m.group(1))


@dataclass
class Problem:
    pid: str
    text: str
    answer: float          # ground truth, scaled into the base unit
    unit: str              # base unit shown to the model
    raw_unit: str
    exponent: int
    image: bytes           # empty for text problems and text variants
    mime: str
    meta: dict = field(default_factory=dict)
    question: str | None = None   # stage-2 stem; None if not in the study
    kind: str = "image"           # "text" or "image"
    variant_of: str | None = None       # Experiment 2: id of the original problem
    original_answer: float | None = None  # Experiment 2: the original problem's answer

    def _with_unit(self, text: str) -> str:
        # SciBench appends the unit to the problem text; keep that so the model
        # answers in the same unit the ground truth uses.
        if self.unit:
            return f"{text} The unit of the answer is {self.unit}."
        return text

    @property
    def user_text(self) -> str:
        return self._with_unit(self.text)

    @property
    def stage2_text(self) -> str:
        if not self.question:
            raise ValueError(
                f"problem {self.pid} has no question stem; stage 2 must not fall back to "
                "the full problem text")
        return self._with_unit(self.question)


def load_questions() -> dict:
    """Question stems keyed by problem id: folder for image, "source:problemid" for text."""
    if not QUESTIONS.exists():
        return {}
    out = {}
    for r in json.loads(QUESTIONS.read_text(encoding="utf-8")):
        pid = r["folder"] if r.get("set") == "image" else f"{r['source']}:{r['problemid']}"
        out[pid] = r["question"]
    return out


def study_entries() -> list:
    """The 130-problem Experiment 1 study set, in the same entry shape as
    pilot_problems.json: 68 text (dynamic/spatial) + 62 image (dynamic/spatial/plug-in).
    Variants and lesions for this set are not written yet, so it is Experiment 1 only."""
    text_tags = {(t["source"], t["problemid"].strip()): t
                 for t in json.loads(TEXT_TAGS.read_text(encoding="utf-8"))}
    image_tags = {t["folder"]: t for t in json.loads(IMAGE_TAGS.read_text(encoding="utf-8"))}
    out = []
    for r in json.loads(QUESTIONS.read_text(encoding="utf-8")):
        if r["set"] == "image":
            pid, tag = r["folder"], image_tags[r["folder"]]
        else:
            pid = f"{r['source']}:{r['problemid']}"
            tag = text_tags[(r["source"], r["problemid"].strip())]
        out.append({"id": pid, "experiment": 1, "set": r["set"], "regime": tag["tag"],
                    "image_needed": tag.get("image_needed")})
    return out


_QUESTIONS: dict | None = None
_VARIANTS: dict | None = None


def load_problem(pid: str, meta: dict | None = None) -> Problem:
    """Problem ids:
        "150"                 image problem, a folder under PROBLEMS
        "class:Problem 2.24"  text problem, source:problemid in TEXT_PROBLEMS
        "150~v1"              Experiment 2 variant from VARIANTS; image variants reuse
                              the original figure, and their text says what differs
    Text problems and text variants carry no image."""
    global _QUESTIONS, _VARIANTS
    if _QUESTIONS is None:
        _QUESTIONS = load_questions()
    if _VARIANTS is None:
        _VARIANTS = ({v["id"]: v for v in json.loads(VARIANTS.read_text(encoding="utf-8"))}
                     if VARIANTS.exists() else {})

    variant_of = original_answer = None
    if "~v" in pid:
        data = _VARIANTS.get(pid)
        if data is None:
            raise ValueError(f"variant {pid} not found in {VARIANTS.name}")
        kind, question, variant_of = data["set"], data["question"], data["variant_of"]
        folder = PROBLEMS / data["folder"] if kind == "image" else None
        original_answer = load_problem(variant_of).answer
    elif ":" in pid:
        source, problemid = pid.split(":", 1)
        rows = json.loads((TEXT_PROBLEMS / f"{source}.json").read_text(encoding="utf-8"))
        data = next((r for r in rows if r["problemid"].strip() == problemid), None)
        if data is None:
            raise ValueError(f"{problemid} not found in {source}.json")
        kind, question, folder = "text", _QUESTIONS.get(pid), None
    else:
        folder = PROBLEMS / pid
        data = json.loads((folder / "data.json").read_text(encoding="utf-8"))
        kind, question = "image", _QUESTIONS.get(pid)

    if folder is not None:
        raw = (folder / "img_question.png").read_bytes()
        mime = sniff_mime(raw)
    else:
        raw, mime = b"", ""

    raw_unit = data.get("unit", "")
    base_unit, exponent = strip_power(raw_unit)
    answer = float(str(data["answer_number"]).strip()) * (10 ** exponent)
    return Problem(
        pid=pid,
        text=data["problem_text"].strip(),
        answer=answer,
        unit=base_unit,
        raw_unit=raw_unit,
        exponent=exponent,
        image=raw,
        mime=mime,
        meta=meta or {},
        question=question,
        kind=kind,
        variant_of=variant_of,
        original_answer=original_answer,
    )

# --------------------------------------------------------------------------
# response parsing
# --------------------------------------------------------------------------

@dataclass
class Parsed:
    sections: dict           # name -> {"keys": {...}, "lines": [...]}
    order: list

    def keys(self, section: str) -> dict:
        return self.sections.get(section, {}).get("keys", {})

    def lines(self, section: str) -> list:
        return self.sections.get(section, {}).get("lines", [])


SECTION_RE = re.compile(r"^\s*#{2,4}\s*([A-Z][A-Z0-9_]*)\s*$")
KEYVAL_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_.]*)\s*:\s*(.*)$")


def parse_response(text: str) -> Parsed:
    sections, order, current = {}, [], None
    for line in (text or "").splitlines():
        m = SECTION_RE.match(line)
        if m:
            current = m.group(1).upper()
            if current not in sections:
                sections[current] = {"keys": {}, "lines": []}
                order.append(current)
            continue
        if current is None or not line.strip():
            continue
        sections[current]["lines"].append(line.rstrip())
        kv = KEYVAL_RE.match(line)
        if kv and not line.lstrip().startswith("-"):
            sections[current]["keys"][kv.group(1)] = kv.group(2).strip()
    return Parsed(sections, order)


NUM_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")
# "1.75 \times 10^{-19}", "1.75 x 10^-19", "1.75 × 10^-19", "1.75*10^-19". SciBench's own
# grader reads this form (parse_not + cal_not in scibench/eval/post_process.py), so a
# full value written this way must not be truncated to its mantissa.
SCI_RE = re.compile(r"([-+]?\d*\.?\d+)\s*(?:\\times|\\cdot|×|·|\*|x)\s*10\s*\^\s*\{?\s*([-+−]?\d+)\s*\}?")


def parse_number(s: str) -> float | None:
    s = (s or "").replace(",", "").replace("$", "").replace("−", "-")
    m = SCI_RE.search(s)
    if m:
        return float(m.group(1)) * 10 ** int(m.group(2).replace("−", "-"))
    m = NUM_RE.search(s)
    if m:
        try:
            return float(m.group(0))
        except ValueError:
            return None
    return None


def extract_answer(parsed: Parsed) -> float | None:
    """ANSWER.value first; fall back to the SciBench-compatible trailing line."""
    raw = parsed.keys("ANSWER").get("value")
    if raw:
        v = parse_number(raw)
        if v is not None:
            return v
    for line in parsed.lines("ANSWER"):
        if "answer is" in line.lower():
            v = parse_number(line.lower().split("answer is", 1)[1])
            if v is not None:
                return v
    return None


def grade(predicted: float | None, truth: float) -> dict:
    """SciBench tolerance: math.isclose(..., rel_tol=0.05). We also record the
    actual relative error so results can be re-graded at a tighter tolerance
    without re-running the model."""
    if predicted is None:
        return {"correct": False, "rel_error": None, "predicted": None}
    correct = math.isclose(predicted, truth, rel_tol=0.05)
    rel = abs(predicted - truth) / abs(truth) if truth else None
    return {"correct": correct, "rel_error": rel, "predicted": predicted}


# --------------------------------------------------------------------------
# compliance checking  -- the actual point of the pilot
# --------------------------------------------------------------------------

STATE_SECTIONS = ("STATE_INITIAL", "STATE_INTERMEDIATE_1", "STATE_FINAL")


def check_compliance(parsed: Parsed, condition: str, raw: str) -> list:
    v = []
    required = REQUIRED_SECTIONS[condition]

    for name in required:
        if name not in parsed.sections:
            v.append(f"missing section ### {name}")

    allowed = set(required) | OPTIONAL_SECTIONS
    for name in parsed.order:
        if name not in allowed:
            v.append(f"unexpected section ### {name}")

    if not parsed.sections:
        v.append("no ### sections found at all (model ignored the output format)")

    # "Plain text only" rules from the invariant core.
    if "```" in raw:
        v.append("contains a code fence")
    if "**" in raw:
        v.append("contains markdown bold")
    if re.search(r"\\[a-zA-Z]{2,}|\$\$?[^$]*\$", raw):
        v.append("contains LaTeX")

    if "ANSWER" in required:
        ans = parsed.keys("ANSWER")
        if "value" not in ans:
            v.append("ANSWER has no 'value' key")
        elif extract_answer(parsed) is None:
            v.append(f"ANSWER.value is not numeric: {ans['value']!r}")
        if "unit" not in ans:
            v.append("ANSWER has no 'unit' key")
        conf = ans.get("confidence")
        if conf is None:
            v.append("ANSWER has no 'confidence' key")
        else:
            try:
                c = float(conf)
                if not 0.0 <= c <= 1.0:
                    v.append(f"confidence out of range: {c}")
            except ValueError:
                v.append(f"confidence not numeric: {conf!r}")
        if not any("answer is" in ln.lower() for ln in parsed.lines("ANSWER")):
            v.append("missing the SciBench-compatible 'The answer is <x>' line")

    # state_only must not leak the answer
    if condition == "state_only":
        if "ANSWER" in parsed.sections:
            v.append("state_only emitted an ANSWER section (answer leak)")
        if "TARGET" not in raw:
            v.append("state_only never wrote TARGET (may have solved the problem)")

    # The schema requires the same keys in every state so states can be diffed
    # line by line. This is what the lesioning analysis depends on.
    if condition in ("simulation", "state_only"):
        keysets = {}
        for s in STATE_SECTIONS:
            if s in parsed.sections:
                keysets[s] = {k for k in parsed.keys(s) if k != "time"}
        if len(keysets) > 1:
            union = set().union(*keysets.values())
            for s, ks in keysets.items():
                missing = union - ks
                if missing:
                    sample = ", ".join(sorted(missing)[:4])
                    v.append(f"{s} is missing keys present in other states: {sample}")
        for s in keysets:
            if "time" not in parsed.keys(s):
                v.append(f"{s} has no 'time' key")

    if condition == "answer_from_state":
        flags = parsed.keys("FLAGS")
        if flags.get("overrode_state", "").lower().startswith("yes"):
            v.append("NOTE: overrode_state=yes (expected for lesion runs, not clean runs)")

    return v


# --------------------------------------------------------------------------
# backends: OpenRouter (hosted) and Ollama (local)
# --------------------------------------------------------------------------
#
# Both speak an OpenAI-shaped chat-completions API, Ollama via its built-in
# /v1/chat/completions compatibility layer, images included (a vision model
# gets the same {"type": "image_url", "image_url": {"url": "data:..."}}
# content part on either backend). So build_content(), the parser, the
# compliance checker, and the grader are shared unchanged across both -- only
# the HTTP endpoint, auth, and model-verification step differ.

def build_content(problem: Problem, with_image: bool, extra: str = "",
                  text: str | None = None) -> list:
    parts = [{"type": "text", "text": (problem.user_text if text is None else text) + extra}]
    if with_image and problem.image:   # text problems have no image
        b64 = base64.b64encode(problem.image).decode("ascii")
        parts.append({
            "type": "image_url",
            "image_url": {"url": f"data:{problem.mime};base64,{b64}"},
        })
    return parts


def ollama_native_payload(model: str, system: str, content: list, max_tokens: int,
                          temperature: float, num_ctx: int, think: bool) -> dict:
    """Ollama's native /api/chat request. The OpenAI-compatible endpoint silently
    ignores the context size, so prompt + output were capped at the server default
    (4096 tokens), and thinking models such as gemma4 spent that budget on hidden
    reasoning: responses came back truncated or empty. See METHODS_LOG.md step 14."""
    text = "".join(p["text"] for p in content if p["type"] == "text")
    images = [p["image_url"]["url"].split(",", 1)[1] for p in content if p["type"] == "image_url"]
    user = {"role": "user", "content": text}
    if images:
        user["images"] = images
    return {
        "model": model,
        "messages": [{"role": "system", "content": system}, user],
        "stream": False,
        "think": think,
        "options": {"num_ctx": num_ctx, "num_predict": max_tokens, "temperature": temperature},
    }


def describe_http_error(r) -> str:
    """The useful part of an error response. OpenRouter wraps upstream failures as
    {"error": {"message": "Provider returned error", "metadata": {"provider_name": ...,
    "raw": ...}}}; the provider name and raw message say *who* refused and why (e.g. a
    free model rate-limited upstream), which the generic message hides."""
    try:
        err = r.json().get("error") or {}
    except ValueError:
        return r.text[:400]
    meta = err.get("metadata") or {}
    parts = [str(err.get("message", ""))]
    if meta.get("provider_name"):
        parts.append(f"provider={meta['provider_name']}")
    if meta.get("raw"):
        parts.append(f"raw={str(meta['raw'])[:300]}")
    return " | ".join(p for p in parts if p) or r.text[:400]


def call_model(model: str, system: str, content: list, backend: str, api_key: str,
               ollama_url: str, max_tokens: int, temperature: float,
               retries: int = 6, num_ctx: int = 16384, think: bool = False) -> dict:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": content},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if backend == "openrouter":
        url = OPENROUTER_API_URL
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-Title": "scibench-visual-simulation-pilot",
        }
        payload["usage"] = {"include": True}  # ask OpenRouter to report cost
    else:
        url = f"{ollama_url.rstrip('/')}/api/chat"
        headers = {"Content-Type": "application/json"}
        payload = ollama_native_payload(model, system, content, max_tokens, temperature,
                                        num_ctx, think)

    delay = 3.0
    last = None
    for attempt in range(retries):
        started = time.monotonic()
        try:
            r = requests.post(url, headers=headers, json=payload,
                              timeout=TIMEOUT_S[backend])
        except requests.RequestException as e:
            last = f"network error: {e}"
            if backend == "ollama":
                last += f"  (is `ollama serve` running at {ollama_url}?)"
        else:
            if r.status_code == 200:
                body = r.json()
                latency = round(time.monotonic() - started, 2)
                if backend == "ollama":
                    msg = body.get("message") or {}
                    return {
                        "ok": True,
                        "text": msg.get("content") or "",
                        "reasoning_chars": len(msg.get("thinking") or ""),
                        "finish_reason": body.get("done_reason"),
                        "prompt_tokens": body.get("prompt_eval_count"),
                        "completion_tokens": body.get("eval_count"),
                        "cost": 0.0,
                        "latency_s": latency,
                    }
                if "choices" not in body:
                    return {"ok": False, "error": f"no choices in response: {body}"}
                usage = body.get("usage") or {}
                msg = body["choices"][0]["message"]
                details = usage.get("completion_tokens_details") or {}
                return {
                    "ok": True,
                    "text": msg.get("content") or "",
                    "reasoning_chars": len(msg.get("reasoning") or ""),
                    "reasoning_tokens": details.get("reasoning_tokens"),
                    "finish_reason": body["choices"][0].get("finish_reason"),
                    "prompt_tokens": usage.get("prompt_tokens"),
                    "completion_tokens": usage.get("completion_tokens"),
                    "cost": usage.get("cost"),
                    "latency_s": latency,
                }
            last = f"HTTP {r.status_code}: {describe_http_error(r)}"
            if r.status_code not in (408, 429, 500, 502, 503, 504):
                break
            wait = delay
            if r.status_code == 429:
                # a rate limit needs a real pause, not 3 s: honor Retry-After when the
                # server sends one, otherwise wait at least 20 s
                ra = r.headers.get("Retry-After", "")
                wait = float(ra) if ra.replace(".", "", 1).isdigit() else max(delay, 20.0)
        if attempt < retries - 1:
            print(f"      retry {attempt + 1}/{retries - 1} in {wait:.0f}s ({last[:160]})")
            time.sleep(wait)
            delay *= 2
    return {"ok": False, "error": last}


def verify_model_openrouter(model: str, api_key: str) -> None:
    """Catch a bad model id, and a text-only model on a visual benchmark,
    before burning a whole run on it."""
    try:
        r = requests.get(OPENROUTER_MODELS_URL,
                         headers={"Authorization": f"Bearer {api_key}"}, timeout=60)
        r.raise_for_status()
        models = r.json().get("data", [])
    except Exception as e:
        print(f"  ! could not fetch model list ({e}); continuing anyway")
        return
    ids = {m["id"]: m for m in models}
    if model not in ids:
        stem = model.split("/")[-1].split(":")[0][:12]
        near = [i for i in ids if stem and stem in i][:8]
        print(f"  ! model '{model}' not found on OpenRouter.")
        if near:
            print("    close matches: " + ", ".join(near))
        sys.exit(1)
    arch = ids[model].get("architecture") or {}
    modalities = arch.get("input_modalities") or []
    if modalities and "image" not in modalities:
        print(f"  ! '{model}' does not accept image input "
              f"(modalities: {modalities}). This benchmark is visual.")
        sys.exit(1)
    print(f"  model ok: {model}  (input: {', '.join(modalities) or 'unknown'})")


def verify_model_ollama(model: str, ollama_url: str) -> None:
    """Same purpose as verify_model_openrouter, against a local server: catch
    a model that hasn't been pulled, and warn (but don't block -- older Ollama
    versions don't report this) on one that isn't a vision model."""
    base = ollama_url.rstrip("/")
    try:
        r = requests.get(f"{base}/api/tags", timeout=10)
        r.raise_for_status()
        local = r.json().get("models", [])
    except requests.RequestException as e:
        print(f"  ! could not reach Ollama at {ollama_url} ({e})")
        print(f"    is `ollama serve` running? check --ollama-url / $OLLAMA_HOST")
        sys.exit(1)
    names = {m.get("name") for m in local}
    candidates = {model} if ":" in model else {model, f"{model}:latest"}
    if not candidates & names:
        stem = model.split(":")[0]
        near = sorted(n for n in names if n and stem in n)[:8]
        print(f"  ! model '{model}' is not pulled in this Ollama instance.")
        if near:
            print("    close matches: " + ", ".join(near))
        else:
            print(f"    pull it first:  ollama pull {model}")
        sys.exit(1)
    try:
        r = requests.post(f"{base}/api/show", json={"name": model}, timeout=10)
        r.raise_for_status()
        caps = r.json().get("capabilities") or []
    except requests.RequestException:
        caps = None
    if caps is not None and caps and "vision" not in caps:
        print(f"  ! '{model}' does not report vision support "
              f"(capabilities: {caps}). This benchmark is visual.")
        sys.exit(1)

    matched = next((m for m in local if m.get("name") in candidates), None)
    size_gb = (matched.get("size") or 0) / 1e9 if matched else 0
    cap_note = ", ".join(caps) if caps else "unknown (older Ollama?)"
    size_note = f"{size_gb:.1f} GB on disk" if size_gb else "size unknown"
    print(f"  model ok: {model}  (capabilities: {cap_note}; {size_note})")
    if size_gb > 12:
        # A model this large won't fit in a typical laptop's 4-8 GB of VRAM, so
        # most of it runs on CPU -- and if it's also bigger than system RAM, it
        # can't even load without heavy paging. Symptom: a call that just never
        # returns, indistinguishable from a hang. Diagnosed against a real
        # RTX 3050 (4 GB VRAM) / 16 GB RAM laptop, where a 27B model (17.7 GB)
        # produced a 90s timeout with zero bytes back.
        print(f"  ! heads up: {size_gb:.0f} GB is large for a laptop GPU (most "
              f"have 4-8 GB VRAM) and may exceed system RAM too -- if a call "
              f"never returns, this is almost certainly why, not a script bug. "
              f"Try a smaller vision model instead, e.g. qwen2.5vl:3b/7b, "
              f"llava:7b, or moondream.")


def verify_model(args) -> None:
    if args.backend == "openrouter":
        verify_model_openrouter(args.model, os.environ.get("OPENROUTER_API_KEY", ""))
    else:
        verify_model_ollama(args.model, args.ollama_url)


# --------------------------------------------------------------------------
# runner
# --------------------------------------------------------------------------

def read_prompt(condition: str) -> str:
    return (PROMPTS / CONDITION_PROMPTS[condition]).read_text(encoding="utf-8")


def run_one(condition: str, problem: Problem, model: str, api_key: str,
            args, stage1_text: str | None = None, truth: float | None = None,
            extra_record: dict | None = None) -> dict:
    """truth overrides the problem's answer (lesion runs grade against the answer the
    lesioned state implies); extra_record is merged into the record."""
    system = read_prompt(condition)

    if condition == "answer_from_state":
        # question stem only: the state must be the sole route to the givens
        extra = "\n\nSTATE DESCRIPTION\n" + (stage1_text or "")
        content = build_content(problem, with_image=False, extra=extra,
                                text=problem.stage2_text)
    else:
        content = build_content(problem, with_image=True)

    if truth is None:
        truth = problem.answer
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "backend": args.backend,
        "model": model,
        "condition": condition,
        "problem_id": problem.pid,
        "set": problem.kind,
        "experiment": 2 if problem.variant_of else 1,
        "variant_of": problem.variant_of,
        "regime": problem.meta.get("regime"),
        "topic": problem.meta.get("topic"),
        "image_needed": problem.meta.get("image_needed"),
        "ground_truth": truth,
        "unit_shown": problem.unit,
        "unit_raw": problem.raw_unit,
        "unit_exponent": problem.exponent,
        "image_mime": problem.mime,
        "image_bytes": len(problem.image),
    }
    if condition == "answer_from_state":
        record["stage2_input"] = "question_stem"
    if problem.variant_of:
        record["original_ground_truth"] = problem.original_answer
    record.update(extra_record or {})

    if args.dry_run:
        record["dry_run"] = True
        record["system_prompt_chars"] = len(system)
        record["user_text_chars"] = len(content[0]["text"])
        return record

    res = call_model(model, system, content, backend=args.backend, api_key=api_key,
                     ollama_url=args.ollama_url, max_tokens=args.max_tokens,
                     temperature=args.temperature, num_ctx=args.num_ctx, think=args.think)
    if not res["ok"]:
        record["error"] = res["error"]
        return record

    raw = res["text"]
    parsed = parse_response(raw)
    record.update({
        "raw_response": raw,
        "finish_reason": res["finish_reason"],
        "prompt_tokens": res["prompt_tokens"],
        "completion_tokens": res["completion_tokens"],
        "cost_usd": res["cost"],
        "latency_s": res["latency_s"],
        "reasoning_chars": res.get("reasoning_chars"),
        "reasoning_tokens": res.get("reasoning_tokens"),
        "sections_found": parsed.order,
        "violations": check_compliance(parsed, condition, raw),
    })
    if res["finish_reason"] == "length":
        record["violations"].append("response truncated (raise --max-tokens, or --num-ctx "
                                    "for ollama)")
    if res.get("reasoning_chars") or res.get("reasoning_tokens"):
        # parity rule (prompts/README.md): native reasoning must be off, or recorded as a
        # covariate -- it is an uncontrolled second channel next to the visible protocol
        record["violations"].append("NOTE: model produced hidden reasoning "
                                    f"({res.get('reasoning_chars') or res.get('reasoning_tokens')})")

    if condition != "state_only":
        record.update(grade(extract_answer(parsed), truth))
        # Experiment 2: did the model answer the *original* problem instead of the
        # variant? (codebook flag ORIGINAL_RECALLED). Meaningless if a variant's answer
        # is within grading tolerance of its original's; none of the pilot variants is.
        if problem.original_answer is not None:
            record["matches_original"] = grade(extract_answer(parsed),
                                               problem.original_answer)["correct"]
    return record


MINIMAL_KEYS = (
    "condition", "problem_id", "set", "experiment", "variant_of", "regime", "image_needed",
    "lesion_id", "lesion_arm",
    "raw_response", "ground_truth", "predicted", "correct", "matches_original",
    "matches_unlesioned", "lesion_outcome", "error", "skipped", "dry_run",
    "system_prompt_chars", "user_text_chars",
    # always kept: without these, truncation and hidden reasoning are invisible on disk
    "finish_reason", "prompt_tokens", "completion_tokens", "reasoning_chars",
    "reasoning_tokens",
)


def minimal_record(r: dict) -> dict:
    """The on-disk default: just enough to identify a record and grade it.
    Compliance/cost diagnostics (violations, tokens, cost, latency, ...) are
    still computed and printed to the console during the run -- they are
    what makes this a *pilot* rather than a plain eval -- but are not
    persisted here. Pass --full-log to keep them in the JSONL too."""
    return {k: r[k] for k in MINIMAL_KEYS if k in r}


# --------------------------------------------------------------------------
# Experiment 1 lesions
# --------------------------------------------------------------------------
#
# Does the answer come from the state? Take a model's own S1 state, change exactly
# one given in its SCENE, and have stage 2 re-derive the answer from the changed
# state with only the question stem (no image, no problem text). Everything after
# REGIME is dropped first: those sections hold values computed from the givens,
# which would contradict the changed given. A control arm runs the same truncated
# state unchanged, so a lesion only counts where stage 2 can solve the untouched
# scene. Lesion specs, with the answer each changed state implies: data/lesions.json.

LESION_KEEP = ("FRAME", "SCENE", "REGIME")
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def truncated_state(raw: str) -> str:
    """An S1 response cut down to its FRAME, SCENE and REGIME sections, verbatim."""
    out, keep = [], False
    for line in (raw or "").splitlines():
        m = SECTION_RE.match(line)
        if m:
            keep = m.group(1) in LESION_KEEP
        if keep:
            out.append(line)
    return "\n".join(out).strip()


def apply_lesion(state: str, find: float, replace: float) -> tuple:
    """Replace the single number in the SCENE section equal to `find` (relative
    tolerance 1e-6) with `replace`. Returns (new_state, note); new_state is None when
    the value occurs zero or several times in SCENE, since then which given to change
    is ambiguous -- such items need a hand-applied lesion, never a guess."""
    lines = state.splitlines()
    in_scene, hits = False, []
    for i, line in enumerate(lines):
        m = SECTION_RE.match(line)
        if m:
            in_scene = m.group(1) == "SCENE"
            continue
        kv = KEYVAL_RE.match(line) if in_scene else None
        if not kv:
            continue
        for nm in _NUM_RE.finditer(line, kv.start(2)):   # search the value, not the key
            if math.isclose(float(nm.group()), find, rel_tol=1e-6):
                hits.append((i, nm.start(), nm.end()))
    if len(hits) != 1:
        return None, f"value {find:g} occurs {len(hits)} times in SCENE (need exactly 1)"
    i, a, b = hits[0]
    lines[i] = lines[i][:a] + f"{replace:g}" + lines[i][b:]
    return "\n".join(lines), f"changed line: {lines[i].strip()}"


def read_result_records(path: Path) -> list:
    text = path.read_text(encoding="utf-8-sig").strip()   # -sig: tolerate a Windows BOM
    if text.startswith("["):
        return json.loads(text)
    return [json.loads(l) for l in text.splitlines() if l.strip()]


def run_lesions(args, api_key: str, src: Path | None = None, after_pilot: bool = False) -> int:
    """Lesion the state_only responses in a results file: `src`, or --lesion-from.
    after_pilot=True is the automatic follow-on to a pilot run: the model was already
    verified, and finding nothing to lesion is a note rather than an error."""
    if src is None:
        src = Path(args.lesion_from)
        if not src.exists():
            src = RESULTS / args.lesion_from
        if not src.exists():
            sys.exit(f"no such results file: {args.lesion_from}")
    stage1 = [r for r in read_result_records(src)
              if r.get("condition") == "state_only" and r.get("raw_response")]
    specs = {}
    for spec in json.loads(LESIONS.read_text(encoding="utf-8"))["lesions"]:
        specs.setdefault(spec["problem"], []).append(spec)
    jobs = [(r, spec) for r in stage1 for spec in specs.get(str(r["problem_id"]), [])]
    if not jobs:
        msg = (f"{src.name} has no state_only responses for problems with lesions in "
               f"{LESIONS.name}")
        if after_pilot:
            print(f"\nlesions: none run ({msg})")
            return 0
        sys.exit(msg)

    print(f"\n{'=' * 74}\nlesions: {len(jobs)} from {src.name}  [backend: {args.backend}]")
    if not args.dry_run and not after_pilot:
        verify_model(args)
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RESULTS / f"lesion_{args.backend}_{args.model.replace('/', '_').replace(':', '_')}_{stamp}.json"

    records = []
    with open(out, "w", encoding="utf-8") as fh:
        def keep(r):
            records.append(r)
            fh.write(json.dumps(r if args.full_log else minimal_record(r),
                                ensure_ascii=False) + "\n")
            fh.flush()

        for r1, spec in jobs:
            prob = load_problem(str(r1["problem_id"]))
            base = truncated_state(r1["raw_response"])
            lesioned, note = apply_lesion(base, spec["find"], spec["replace"])
            tag = {"lesion_id": spec["id"], "lesion_source_file": src.name,
                   "lesion_note": note}
            print(f"\n{spec['id']}: {spec['quantity']} {spec['find']:g} -> "
                  f"{spec['replace']:g} {spec['unit']}")
            if lesioned is None:
                print(f"   skipped: {note}")
                keep({"condition": "answer_from_state", "problem_id": prob.pid,
                      "skipped": note, **tag})
                continue
            print(f"   {note}")
            arms = [("control", base, prob.answer), ("lesioned", lesioned, spec["answer_lesioned"])]
            for arm, state, truth in arms:
                rec = run_one("answer_from_state", prob, args.model, api_key, args,
                              stage1_text=state, truth=truth,
                              extra_record={**tag, "lesion_arm": arm})
                if not rec.get("dry_run") and not rec.get("error"):
                    flags = parse_response(rec.get("raw_response", "")).keys("FLAGS")
                    rec["overrode_state"] = flags.get("overrode_state")
                    if arm == "lesioned":
                        rec["matches_unlesioned"] = grade(rec.get("predicted"), prob.answer)["correct"]
                        rec["lesion_outcome"] = ("tracked" if rec.get("correct") else
                                                 "unchanged" if rec["matches_unlesioned"] else
                                                 "other")
                    print(f"   {arm:<9} predicted {rec.get('predicted')}  want {truth:g}  "
                          f"{rec.get('lesion_outcome', 'correct' if rec.get('correct') else 'wrong')}")
                keep(rec)
                time.sleep(args.sleep)

    if args.dry_run:
        print(f"\ndry run complete: {len(records)} lesion requests built, none sent")
    else:
        summarize(records)
        print("\nLesion outcomes count only where the control arm is correct:")
        print("  tracked   = answer follows the changed given (state is used)")
        print("  unchanged = answer stays at the original (state not used, unless "
              "overrode_state=yes)")
        print("  other     = moved, but not to the implied value")
    print(f"wrote {out}")
    return 0


def summarize(records: list) -> None:
    by_cond = {}
    for r in records:
        if r.get("skipped") or r.get("dry_run"):
            continue
        # keep the two experiments (and lesion arms) apart in the summary
        label = r["condition"]
        if r.get("lesion_arm"):
            label = f"lesion:{r['lesion_arm']}"
        elif r.get("experiment") == 2:
            label += " [exp2]"
        by_cond.setdefault(label, []).append(r)

    print("\n" + "=" * 74)
    print("PILOT SUMMARY")
    print("=" * 74)
    print(f"{'condition':<26}{'n':>3}{'err':>5}{'clean':>7}{'correct':>9}"
          f"{'out_tok':>9}{'cost$':>9}")
    print("-" * 74)
    total_cost = 0.0
    for cond, rs in by_cond.items():
        errs = sum(1 for r in rs if r.get("error"))
        ok = [r for r in rs if not r.get("error")]
        clean = sum(1 for r in ok if not r.get("violations"))
        graded = [r for r in ok if "correct" in r]
        correct = sum(1 for r in graded if r["correct"])
        toks = [r.get("completion_tokens") or 0 for r in ok]
        costs = [r.get("cost_usd") or 0 for r in ok]
        total_cost += sum(costs)
        acc = f"{correct}/{len(graded)}" if graded else "n/a"
        print(f"{cond:<26}{len(rs):>3}{errs:>5}{clean:>6}/{len(ok):<1}{acc:>9}"
              f"{(sum(toks)//max(len(toks),1)):>9}{sum(costs):>9.4f}")
    print("-" * 74)
    print(f"total cost this pilot: ${total_cost:.4f}")

    if "algebraic" in by_cond and "simulation" in by_cond:
        def mean_tok(c):
            t = [r.get("completion_tokens") or 0 for r in by_cond[c] if not r.get("error")]
            return sum(t) / len(t) if t else 0
        a, s = mean_tok("algebraic"), mean_tok("simulation")
        if a and s:
            ratio = s / a
            verdict = "well matched" if 0.7 <= ratio <= 1.4 else "NOT matched"
            print(f"\nverbosity control: simulation/algebraic output tokens = "
                  f"{ratio:.2f}  [{verdict}]")
            if not 0.7 <= ratio <= 1.4:
                print("  -> S-A is confounded by length. Note it, or pad/trim a condition.")

    print("\nFORMAT VIOLATIONS")
    any_v = False
    for cond, rs in by_cond.items():
        for r in rs:
            if r.get("violations"):
                any_v = True
                print(f"  [{cond} / problem {r['problem_id']}]")
                for x in r["violations"]:
                    print(f"      - {x}")
            if r.get("error"):
                any_v = True
                print(f"  [{cond} / problem {r['problem_id']}] ERROR: {r['error'][:160]}")
    if not any_v:
        print("  none -- prompts are safe to scale to the full run")


# --------------------------------------------------------------------------
# self-test (no API key)
# --------------------------------------------------------------------------

FIXTURE = """### FRAME
origin: the foot of the incline
axes: +x horizontal, +y up, +z out of the page
sign_conventions: down-slope is +x

### SCENE
block.kind: point mass
block.mass: 2.0 kg
geometry.incline_angle: 30 deg

### REGIME
principles: Newton's second law; conservation of energy
conserved: mechanical energy
idealizations: frictionless

### STATE_INITIAL
time: 0 s
block.position: (-1.299, 0.750, 0) m
block.velocity: (0, 0, 0) m/s

### EVENTS
- t=0 to t=0.782 s: the block slides down the slope

### STATE_INTERMEDIATE_1
time: 0.553 s
block.position: (-0.650, 0.375, 0) m
block.velocity: (2.348, -1.356, 0) m/s

### STATE_FINAL
time: 0.782 s
block.position: (0, 0, 0) m
block.velocity: TARGET

### CHECKS
- energy conservation: pass : KE + PE is 14.7 J throughout

### DEPENDS_ON
- block.velocity: the speed read off the final state

### FLAGS
image_present: yes
image_legible: yes
image_needed: yes
missing_info: none
assumptions: none

### ANSWER
value: 3.83
unit: m/s
confidence: 0.90
The answer is 3.83
"""


def self_test() -> int:
    fails = []

    p = parse_response(FIXTURE)
    if extract_answer(p) != 3.83:
        fails.append(f"extract_answer gave {extract_answer(p)}, want 3.83")
    # full values written with a power of ten keep it (SciBench's parse_not/cal_not do)
    for txt, want in [("1.75e-19", 1.75e-19), ("1.75 \\times 10^{-19}", 1.75e-19),
                      ("1.75 x 10^-19", 1.75e-19), ("1.75 × 10^-19", 1.75e-19),
                      ("$-2.5*10^{3}$", -2500.0), ("1,234.5", 1234.5), ("-14", -14.0),
                      ("4.3 m/s", 4.3)]:
        got = extract_answer(parse_response(f"### ANSWER\nvalue: {txt}\nunit: N\n"))
        if got is None or not math.isclose(got, want, rel_tol=1e-9):
            fails.append(f"extract_answer({txt!r}) gave {got}, want {want}")
    got = extract_answer(parse_response("### ANSWER\nThe answer is 6.23 \\times 10^{-19}\n"))
    if got is None or not math.isclose(got, 6.23e-19, rel_tol=1e-9):
        fails.append(f"trailing 'The answer is' line with a power of ten gave {got}")
    if p.keys("SCENE").get("block.mass") != "2.0 kg":
        fails.append("dotted-key parsing broken")
    if len(p.lines("EVENTS")) != 1:
        fails.append("list-item parsing broken")

    v = check_compliance(p, "simulation", FIXTURE)
    real = [x for x in v if not x.startswith("NOTE")]
    if real:
        fails.append(f"clean fixture flagged: {real}")

    # a state-key mismatch must be caught (that is what lesioning relies on)
    broken = FIXTURE.replace("block.position: (0, 0, 0) m\n", "")
    if not any("missing keys" in x for x in
               check_compliance(parse_response(broken), "simulation", broken)):
        fails.append("state-key mismatch not detected")

    # answer leak in state_only must be caught
    if not any("answer leak" in x for x in
               check_compliance(p, "state_only", FIXTURE)):
        fails.append("state_only answer leak not detected")

    # unit scaling: SciBench puts the power in the unit
    base, exp = strip_power(" $10^5$ N")
    if (base, exp) != ("N", 5):
        fails.append(f"strip_power(' $10^5$ N') gave {(base, exp)}, want ('N', 5)")
    if strip_power(" m/s") != ("m/s", 0):
        fails.append("strip_power mangled a plain unit")
    got = strip_power("$10^{-10} \\mathrm{~N} / \\mathrm{C} $ ")
    if got != ("\\mathrm{~N} / \\mathrm{C}", -10):
        fails.append(f"strip_power left an unpaired $: {got}")
    if strip_power("$\\mathrm{~m}$")[0] != "$\\mathrm{~m}$":
        fails.append("strip_power altered a balanced $...$ unit with no power")

    g = grade(258000.0, 258300.0)
    if not g["correct"]:
        fails.append("grade() rejected a value inside the 5% tolerance")
    if grade(3.0, 258300.0)["correct"]:
        fails.append("grade() accepted a wildly wrong value")
    if grade(None, 1.0)["correct"]:
        fails.append("grade() accepted an unparseable answer")

    # every prompt file must exist and share the invariant core
    cores = set()
    for cond, fn in CONDITION_PROMPTS.items():
        path = PROMPTS / fn
        if not path.exists():
            fails.append(f"missing prompt file {fn}")
            continue
        cores.add("\n".join(path.read_text(encoding="utf-8").splitlines()[:17]))
    if len(cores) > 1:
        fails.append(f"invariant core differs across prompts ({len(cores)} variants)")
    # lesions keep only FRAME/SCENE/REGIME, so both state prompts must put every given in SCENE
    for cond in ("simulation", "state_only"):
        text = read_prompt(cond)
        if "given.<object>.<property>" not in text or "SCENE must contain every given" not in text:
            fails.append(f"{cond} prompt no longer requires every given in SCENE")
    if "given only the question being asked" not in read_prompt("state_only"):
        fails.append("state_only prompt does not say stage 2 sees only the question")

    # the real problems must load, with correct mime sniffing
    for pid in ("143", "100"):
        try:
            prob = load_problem(pid)
        except Exception as e:
            fails.append(f"problem {pid} failed to load: {e}")
            continue
        if not prob.mime.startswith("image/"):
            fails.append(f"problem {pid} mime sniffed as {prob.mime}")
        if "The unit of the answer is" not in prob.user_text and prob.unit:
            fails.append(f"problem {pid} user_text missing unit line")
    p143 = load_problem("143")
    if not math.isclose(p143.answer, 258300.0, rel_tol=1e-9):
        fails.append(f"problem 143 ground truth is {p143.answer}, want 258300.0")
    if load_problem("123").mime != "image/jpeg":
        fails.append("problem 123 should sniff as JPEG despite its .png name")
    p96 = load_problem("96")
    if not math.isclose(p96.answer, 1.02e5, rel_tol=1e-9):
        fails.append(f"problem 96 ground truth is {p96.answer}, want 1.02e5 (10^5 in unit)")

    # stage 2 must get the question stem, never the problem text
    spec = json.loads((Path(__file__).resolve().parent / "pilot_problems.json")
                      .read_text(encoding="utf-8"))
    for e in spec["problems"]:
        if not load_problem(e["id"]).question:
            fails.append(f"pilot problem {e['id']} has no question stem")
    s2 = build_content(p96, with_image=False, extra="\n\nSTATE DESCRIPTION\nq2.charge: x",
                       text=p96.stage2_text)
    s2_text = s2[0]["text"]
    if len(s2) != 1:
        fails.append("stage-2 content includes an image")
    if not s2_text.startswith(p96.question):
        fails.append("stage-2 text does not start with the question stem")
    if "The unit of the answer is" not in s2_text:
        fails.append("stage-2 text missing unit line")
    if "20.0" in s2_text or p96.text in s2_text:
        fails.append("stage-2 text leaks the problem's givens")
    try:
        Problem(pid="x", text="t", answer=1.0, unit="", raw_unit="", exponent=0,
                image=b"", mime="", question=None).stage2_text
        fails.append("stage2_text fell back silently when the stem was missing")
    except ValueError:
        pass

    # pilot: both experiments load; text problems carry no image; variants are graded
    # against their own answer and keep a link to the original
    from types import SimpleNamespace
    dry = SimpleNamespace(backend="ollama", dry_run=True)
    for e in spec["problems"]:
        try:
            prob = load_problem(e["id"], e)
        except Exception as ex:
            fails.append(f"pilot problem {e['id']} failed to load: {ex}")
            continue
        content = build_content(prob, with_image=True)
        if prob.kind != e.get("set"):
            fails.append(f"pilot problem {e['id']} loaded as {prob.kind}, spec says {e.get('set')}")
        if prob.kind == "text" and (prob.image or len(content) != 1):
            fails.append(f"text pilot problem {e['id']} carries an image")
        if prob.kind == "image" and len(content) != 2:
            fails.append(f"image pilot problem {e['id']} lost its image")
        rec = run_one("simulation", prob, "m", "", dry)
        if rec["experiment"] != e.get("experiment"):
            fails.append(f"pilot problem {e['id']} recorded as experiment {rec['experiment']}")
        if e.get("experiment") == 2:
            orig = load_problem(prob.variant_of)
            if prob.original_answer != orig.answer or rec["ground_truth"] != prob.answer:
                fails.append(f"variant {e['id']} not graded against its own answer")
            if math.isclose(prob.answer, orig.answer, rel_tol=0.05):
                fails.append(f"variant {e['id']} answer is within tolerance of the original's")
    # the full study set: 130 problems, each loads, carries a stem and a regime
    study = study_entries()
    if len(study) != 130 or len({e["id"] for e in study}) != 130:
        fails.append(f"study set has {len(study)} entries, want 130 distinct")
    for e in study:
        try:
            prob = load_problem(e["id"], e)
        except Exception as ex:
            fails.append(f"study problem {e['id']} failed to load: {ex}")
            continue
        if not prob.question or not e["regime"] or prob.kind != e["set"]:
            fails.append(f"study problem {e['id']} lacks a stem/regime or has the wrong set")

    v150 = load_problem("150~v1")
    if not math.isclose(v150.answer, 8.88) or "second pulley" not in v150.text:
        fails.append("variant 150~v1 has the wrong text or answer")

    # lesions: truncate after REGIME, change exactly one SCENE value, refuse ambiguity
    s1 = ("### FRAME\norigin: pulley\n### SCENE\nblockS.mass: 3.3 kg\nblockH.mass: 2.1 kg\n"
          "### REGIME\nprinciples: Newton's second law\n### STATE_INITIAL\ntime: 0 s\n"
          "blockH.acceleration: (0, -3.81, 0) m/s^2\n### STATE_FINAL\ntension: TARGET\n")
    base = truncated_state(s1)
    if "STATE_INITIAL" in base or "-3.81" in base or "REGIME" not in base:
        fails.append("truncated_state kept derived sections or dropped REGIME")
    les, _ = apply_lesion(base, 2.1, 4.2)
    if not les or "blockH.mass: 4.2 kg" not in les or "blockS.mass: 3.3 kg" not in les:
        fails.append("apply_lesion did not change exactly the one matching given")
    if apply_lesion(base + "\n### SCENE\nother.mass: 2.1 kg", 2.1, 4.2)[0] is not None:
        fails.append("apply_lesion applied a lesion although the value was ambiguous")
    if apply_lesion(base, 9.9, 1.0)[0] is not None:
        fails.append("apply_lesion applied a lesion although the value was absent")
    for L in json.loads(LESIONS.read_text(encoding="utf-8"))["lesions"]:
        p = load_problem(L["problem"])
        if not math.isclose(L["answer_original"], p.answer, rel_tol=0.05):
            fails.append(f"lesion {L['id']}: answer_original disagrees with the answer key")
        if math.isclose(L["answer_lesioned"], p.answer, rel_tol=0.05):
            fails.append(f"lesion {L['id']} does not change the answer beyond tolerance")

    # backend dispatch: hit the right URL with the right payload shape, for
    # both backends, without any network call or API key.
    from unittest import mock

    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(("POST", url, headers, json, timeout))
        if url.endswith("/api/chat"):     # ollama native response shape
            return mock.Mock(status_code=200, json=lambda: {
                "message": {"content": "hi", "thinking": ""}, "done_reason": "stop",
                "prompt_eval_count": 1, "eval_count": 1})
        return mock.Mock(status_code=200, json=lambda: {
            "choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        })

    img_part = {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}}
    with mock.patch("requests.post", side_effect=fake_post):
        ores = call_model("m", "sys", [{"type": "text", "text": "x"}, img_part], backend="ollama",
                          api_key="", ollama_url="http://localhost:11434",
                          max_tokens=10, temperature=0)
        call_model("m", "sys", [{"type": "text", "text": "x"}], backend="openrouter",
                  api_key="k", ollama_url="", max_tokens=10, temperature=0)

    if len(calls) != 2:
        fails.append(f"call_model made {len(calls)} POSTs, want 2")
    else:
        (_, ourl, oheaders, opayload, _), (_, rurl, rheaders, rpayload, _) = calls
        if ourl != "http://localhost:11434/api/chat":
            fails.append(f"ollama call hit wrong URL (want native /api/chat): {ourl}")
        if "Authorization" in oheaders:
            fails.append("ollama call sent an Authorization header (no API key exists)")
        if "usage" in opayload:
            fails.append("ollama payload included OpenRouter's 'usage.include' extension")
        if opayload.get("think") is not False or opayload.get("stream") is not False:
            fails.append("ollama payload does not disable thinking and streaming")
        if opayload.get("options", {}).get("num_ctx", 0) < 8192:
            fails.append("ollama payload does not raise the context window")
        if opayload["messages"][1].get("images") != ["QUJD"] or opayload["messages"][1]["content"] != "x":
            fails.append("ollama payload did not carry the text and image in native form")
        if not (ores.get("ok") and ores.get("text") == "hi" and ores.get("finish_reason") == "stop"):
            fails.append(f"ollama native response not parsed: {ores}")
        if rurl != OPENROUTER_API_URL:
            fails.append(f"openrouter call hit wrong URL: {rurl}")
        if rheaders.get("Authorization") != "Bearer k":
            fails.append("openrouter call did not send the API key")
        if rpayload.get("usage") != {"include": True}:
            fails.append("openrouter payload missing 'usage.include'")

    tag_calls = []

    def fake_get(url, headers=None, timeout=None):
        tag_calls.append(url)
        return mock.Mock(status_code=200,
                         json=lambda: {"models": [{"name": "qwen2.5vl:7b"}]},
                         raise_for_status=lambda: None)

    def fake_show_post(url, json=None, timeout=None):
        return mock.Mock(status_code=200,
                         json=lambda: {"capabilities": ["completion", "vision"]},
                         raise_for_status=lambda: None)

    with mock.patch("requests.get", side_effect=fake_get), \
         mock.patch("requests.post", side_effect=fake_show_post):
        try:
            verify_model_ollama("qwen2.5vl:7b", "http://localhost:11434")
        except SystemExit:
            fails.append("verify_model_ollama rejected a model present in /api/tags")
    if not any(u.endswith("/api/tags") for u in tag_calls):
        fails.append("verify_model_ollama never called /api/tags")

    if fails:
        print("SELF-TEST FAILED")
        for f in fails:
            print(f"  - {f}")
        return 1
    print("SELF-TEST PASSED")
    print("  parser, grader, unit scaling, compliance checks, prompt files,")
    print("  problem loading, mime sniffing and the question-only stage-2 message")
    print("  all behave as expected.")
    return 0


# --------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["openrouter", "ollama"], default="openrouter",
                    help="openrouter (hosted, needs OPENROUTER_API_KEY) or ollama "
                         "(local server, needs the model already pulled)")
    ap.add_argument("--model", default=None,
                    help="model id -- an OpenRouter slug (e.g. openai/gpt-4o-mini) "
                         "or, with --backend ollama, a local tag (e.g. qwen2.5vl:7b, "
                         "see `ollama list`). Must accept image input either way. "
                         "Required unless --self-test.")
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_HOST", OLLAMA_DEFAULT_URL),
                    help=f"Ollama server base URL (default: {OLLAMA_DEFAULT_URL} "
                         "or $OLLAMA_HOST)")
    ap.add_argument("--conditions", default="algebraic,simulation,two_stage",
                    help="comma-separated: algebraic, simulation, two_stage")
    ap.add_argument("--set", choices=["pilot", "study"], default="pilot",
                    help="pilot = eval/pilot_problems.json (both experiments); study = the full "
                         "130-problem Experiment 1 set (data/question_split.json)")
    ap.add_argument("--problems", default="",
                    help="comma-separated ids from the chosen --set (default: all)")
    ap.add_argument("--resume", default=None, metavar="RESULTS_FILE",
                    help="append to an existing results file, skipping every (condition, "
                         "problem) it already holds without an error; for a long run that "
                         "was interrupted")
    ap.add_argument("--experiment", choices=["1", "2", "all"], default="all",
                    help="1 = original problems, 2 = physics-modified variants (EXPERIMENTS.md)")
    ap.add_argument("--lesion-from", default=None, metavar="RESULTS_FILE",
                    help="run only the Experiment 1 lesions, on the state_only responses in an "
                         "existing results file (data/lesions.json)")
    ap.add_argument("--no-lesions", action="store_true",
                    help="skip the lesions that otherwise run after the pilot, on its own "
                         "stage-1 states")
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--num-ctx", type=int, default=16384,
                    help="ollama only: context window (prompt + output). Ollama's server "
                         "default (4096) truncates simulation responses.")
    ap.add_argument("--think", action="store_true",
                    help="ollama only: allow the model's native thinking. Off by default, per "
                         "the parity rule in prompts/README.md.")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--sleep", type=float, default=1.0, help="pause between calls")
    ap.add_argument("--dry-run", action="store_true", help="build requests, send nothing")
    ap.add_argument("--self-test", action="store_true", help="offline checks, no API key")
    ap.add_argument("--full-log", action="store_true",
                    help="persist violations/tokens/cost/latency/etc. to the JSONL too "
                         "(default: console-only; the file keeps just response+grading)")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
                                                                                                 
    if args.model is None:
        sys.exit("--model is required (unless --self-test).")

    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if args.backend == "openrouter" and not api_key and not args.dry_run:
        sys.exit("Set OPENROUTER_API_KEY (or use --backend ollama / --dry-run / --self-test).")
    if args.lesion_from:
        return run_lesions(args, api_key)

    all_entries = (study_entries() if args.set == "study"
                   else json.loads(PILOT_SPEC.read_text(encoding="utf-8"))["problems"])
    wanted = [p.strip() for p in args.problems.split(",") if p.strip()]
    entries = [e for e in all_entries
               if (not wanted or e["id"] in wanted)
               and (args.experiment == "all" or str(e.get("experiment")) == args.experiment)]
    if not entries:
        sys.exit(f"no {args.set} problems match --problems / --experiment")
    problems = [load_problem(e["id"], e) for e in entries]

    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    for c in conditions:
        if c not in CONDITION_PROMPTS and c != "two_stage":
            sys.exit(f"unknown condition: {c}")
    if "two_stage" in conditions:
        missing = [p.pid for p in problems if not p.question]
        if missing:
            sys.exit(f"no question stem for problem(s) {missing}; "
                     "stage 2 needs one (it must not see the full problem text)")

    print(f"{args.set}: {len(problems)} problems x {conditions}  [backend: {args.backend}]")
    if not args.dry_run:
        verify_model(args)

    RESULTS.mkdir(parents=True, exist_ok=True)
    # Resume: successful records already on disk are kept and not re-run. A state_only
    # response is reused for its stage 2 if the run died between the two calls.
    done, prior_stage1 = set(), {}
    if args.resume:
        out = Path(args.resume)
        if not out.exists():
            out = RESULTS / args.resume
        if not out.exists():
            sys.exit(f"no such results file to resume: {args.resume}")
        for r in read_result_records(out):
            if r.get("error") or r.get("dry_run") or r.get("lesion_arm") or r.get("skipped"):
                continue
            done.add((r.get("condition"), str(r.get("problem_id"))))
            if r.get("condition") == "state_only" and r.get("raw_response"):
                prior_stage1[str(r["problem_id"])] = r
        print(f"resuming {out.name}: {len(done)} successful calls already on disk")
    else:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = args.model.replace("/", "_").replace(":", "_")
        out = RESULTS / f"{args.set}_{args.backend}_{slug}_{stamp}.json"

    def persist(r: dict) -> dict:
        return r if args.full_log else minimal_record(r)

    records = []
    with open(out, "a" if args.resume else "w", encoding="utf-8") as fh:
        for n, prob in enumerate(problems, 1):
            print(f"\n[{n}/{len(problems)}] problem {prob.pid} ({prob.meta.get('regime')}, "
                  f"{prob.meta.get('topic') or prob.kind})")
            for cond in conditions:
                if cond == "two_stage":
                    if ("answer_from_state", prob.pid) in done:
                        print("   two_stage: already done")
                        continue
                    print("   state_only -> answer_from_state")
                    if ("state_only", prob.pid) in done and prob.pid in prior_stage1:
                        r1 = prior_stage1[prob.pid]
                        print("      (reusing the stage-1 state already on disk)")
                    else:
                        r1 = run_one("state_only", prob, args.model, api_key, args)
                        records.append(r1)
                        fh.write(json.dumps(persist(r1), ensure_ascii=False) + "\n")
                        fh.flush()
                    if r1.get("error") or args.dry_run:
                        continue
                    time.sleep(args.sleep)
                    r2 = run_one("answer_from_state", prob, args.model, api_key,
                                 args, stage1_text=r1.get("raw_response", ""))
                    r2["stage1_violations"] = r1.get("violations")
                    records.append(r2)
                    fh.write(json.dumps(persist(r2), ensure_ascii=False) + "\n")
                else:
                    if (cond, prob.pid) in done:
                        print(f"   {cond}: already done")
                        continue
                    print(f"   {cond}")
                    r = run_one(cond, prob, args.model, api_key, args)
                    if r.get("skipped"):
                        print(f"      skipped: {r['skipped']}")
                        continue
                    records.append(r)
                    fh.write(json.dumps(persist(r), ensure_ascii=False) + "\n")
                    if r.get("error"):
                        print(f"      ERROR {r['error'][:120]}")
                    elif r.get("violations"):
                        print(f"      {len(r['violations'])} format violation(s)")
                fh.flush()
                time.sleep(args.sleep)

    if args.dry_run:
        print(f"\ndry run complete: {len(records)} requests built, none sent")
        print(f"wrote {out}")
        if not args.no_lesions and "two_stage" in conditions:
            print("lesions: not built in a dry run (they need real stage-1 states)")
        return 0

    summarize(records)
    print(f"\nraw responses: {out}")

    # Experiment 1 lesions run on this run's own stage-1 states by default
    if args.no_lesions:
        return 0
    if "two_stage" not in conditions:
        print("\nlesions: skipped (they need the two_stage condition's stage-1 states)")
        return 0
    return run_lesions(args, api_key, src=out, after_pilot=True)


if __name__ == "__main__":
    sys.exit(main())
