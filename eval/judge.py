#!/usr/bin/env python3
"""
Error judging against the codebook (eval/codebook.md), with Claude as the judge.

The judge is not called through an API: Claude reads each response next to its gold facts in a
session and writes one label per response. This script does everything around that, so the labels
stay checkable:

  python eval/judge.py next <results file> [--n 5]     # show the next unlabelled responses
                                   [--scope paper]     # only the paper's set (METHODS_LOG step 41)
  python eval/judge.py validate <results file>         # check every label against the codebook
  python eval/judge.py summarize <results file>        # tables by location, skill, flag
  python eval/judge.py packets <results file>          # dump all judge packets as JSONL

Labels live in eval/judgements/<results stem>.labels.jsonl, one JSON object per line, in the
record format of codebook section 4. `next` prints each response with everything the judge needs:
problem text (or the variant's text), figure path, ground truth, prediction, gold facts (and, for a
variant, what changed from the original), the full response, and for stage 2 the stage-1 state it
was given.

What `validate` enforces (codebook sections 0-4):
  - every judgeable record has exactly one label, and every label matches a record;
  - location, skill and flag codes come from the codebook, and the location is allowed for the
    condition (no EVOLUTION in condition A; S1 has no DERIVATION or ANSWER; S2 has no SCENE or
    EVOLUTION);
  - SCENE.figure only on image problems; ORIGINAL_RECALLED and CHANGE_MISSED only on Experiment 2;
  - evidence is quoted verbatim from the response (whitespace-insensitive), unless location NONE;
  - gold_ref names a gold fact that exists (scene[i], evolution[i], changed_from_original[i]) or
    is "none";
  - `correct` agrees with the runner's grade; location NONE only on a correct response unless a
    flag explains it; an error location on a correct response comes with CORRECT_DESPITE_ERROR
    and vice versa (v1.0 rule 6); confidence in [0, 1]; the codebook version matches the
    codebook file.
Lesion arms are graded automatically; only lesioned arms with outcome "other" are judged (codebook
section 1). Records with an error, a dry run or a skipped lesion are not judged.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import run_pilot as rp  # noqa: E402

CODEBOOK = HERE / "codebook.md"
JUDGEMENTS = HERE / "judgements"
TEXT_GOLD = ROOT / "data" / "text_problems" / "gold_facts.json"
IMAGE_GOLD = ROOT / "data" / "image_problems" / "gold_facts.json"
VARIANT_GOLD = ROOT / "data" / "variants" / "gold_facts.json"

LOCATIONS = {"NONE", "SCENE.figure", "SCENE.text", "REGIME", "EVOLUTION", "DERIVATION", "ANSWER",
             "INCOMPLETE"}
SKILLS = {"VP", "SP.geom", "SP.dir", "AI", "SL", "LD", "CR", "PD", "AR", "LR", "CA"}
FLAGS = {"STATE_ANSWER_DISSOCIATION", "STATE_VACUOUS", "TARGET_LEAKED", "STATE_OVERRIDDEN",
         "STATE_INSUFFICIENT", "STATE_ERROR_INHERITED", "ANSWER_UNSUPPORTED", "CORRECT_DESPITE_ERROR",
         "ORIGINAL_RECALLED", "CHANGE_MISSED", "TARGET_MISREAD", "GOLD_DISPUTE"}
# codebook section 1, "How locations map to conditions"
ALLOWED = {
    "algebraic": LOCATIONS - {"EVOLUTION"},
    "simulation": LOCATIONS,
    "state_only": {"NONE", "SCENE.figure", "SCENE.text", "REGIME", "EVOLUTION", "INCOMPLETE"},
    # codebook v0.2+: S2 writes EQUATIONS, so it can choose the wrong physics (REGIME)
    "answer_from_state": {"NONE", "REGIME", "DERIVATION", "ANSWER", "INCOMPLETE"},
}
FLAG_CONDITIONS = {
    "STATE_ANSWER_DISSOCIATION": {"simulation"},
    "STATE_VACUOUS": {"simulation", "state_only"},
    "TARGET_LEAKED": {"state_only"},
    "ANSWER_UNSUPPORTED": {"algebraic", "simulation", "answer_from_state"},
    "STATE_OVERRIDDEN": {"answer_from_state"},
    "STATE_INSUFFICIENT": {"answer_from_state"},
    "STATE_ERROR_INHERITED": {"answer_from_state"},
}
REQUIRED = ("key", "condition", "problem_id", "correct", "location", "skill_primary",
            "skill_secondary", "flags", "gold_ref", "evidence", "explanation", "confidence",
            "notes", "codebook_version")
GOLD_REF = re.compile(r"^(scene|evolution|changed_from_original)\[(\d+)\]$")


def codebook_version() -> str:
    m = re.search(r"v(\d+\.\d+)", CODEBOOK.read_text(encoding="utf-8").splitlines()[0])
    return m.group(1) if m else "unknown"


def load_gold() -> dict:
    gold = {}
    for g in json.loads(TEXT_GOLD.read_text(encoding="utf-8")):
        gold[f"{g['source']}:{g['problemid']}"] = g
    for g in json.loads(IMAGE_GOLD.read_text(encoding="utf-8")):
        gold[g["folder"]] = g
    if VARIANT_GOLD.exists():
        for g in json.loads(VARIANT_GOLD.read_text(encoding="utf-8")):
            gold[g["id"]] = g
    return gold


def record_key(r: dict) -> str:
    """Stable id of a judged record: condition, problem, and lesion arm when there is one."""
    k = f"{r.get('condition')}|{r.get('problem_id')}"
    if r.get("lesion_id"):
        k += f"|{r['lesion_id']}|{r.get('lesion_arm')}"
    return k


def judgeable(r: dict) -> bool:
    if r.get("error") or r.get("dry_run") or r.get("skipped") or not r.get("raw_response"):
        return False
    if r.get("lesion_arm"):
        return r.get("lesion_arm") == "lesioned" and r.get("lesion_outcome") == "other"
    return True


def resolve(path: str) -> Path:
    p = Path(path)
    if not p.exists():
        p = rp.RESULTS / path
    if not p.exists():
        sys.exit(f"no such results file: {path}")
    return p


def labels_path(results: Path) -> Path:
    return JUDGEMENTS / f"{results.stem}.labels.jsonl"


def read_labels(path: Path) -> list:
    if not path.exists():
        return []
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                sys.exit(f"{path.name} line {i} is not valid JSON: {e}")
    return out


def packets(results: Path) -> list:
    """Everything the judge needs for each judgeable record."""
    records = rp.read_result_records(results)
    stage1 = {str(r["problem_id"]): r.get("raw_response", "") for r in records
              if r.get("condition") == "state_only" and not r.get("lesion_arm")}
    gold = load_gold()
    out = []
    for r in records:
        if not judgeable(r):
            continue
        pid = str(r["problem_id"])
        prob = rp.load_problem(pid)
        g = gold.get(pid, {})
        pk = {
            "key": record_key(r),
            "file": results.name,
            "condition": r["condition"],
            "problem_id": pid,
            "set": prob.kind,
            "experiment": 2 if prob.variant_of else 1,
            "regime": r.get("regime"),
            "problem_text": prob.user_text,
            "question": prob.question,
            "figure": (str((rp.PROBLEMS / (pid.split("~v")[0]) / "img_question.png").relative_to(ROOT))
                       if prob.kind == "image" else None),
            "ground_truth": r.get("ground_truth"),
            "predicted": r.get("predicted"),
            "correct": r.get("correct"),
            "matches_original": r.get("matches_original"),
            "violations": r.get("violations"),
            "gold": {k: g.get(k) for k in ("target", "scene", "evolution", "changed_from_original",
                                           "unchanged_from_original", "notes") if g.get(k)},
            "response": r["raw_response"],
        }
        if r.get("calculator"):
            # calculator runs (METHODS_LOG step 46): each call shown where the model made it,
            # so the judge sees which numbers came from the tool and which the model wrote itself
            pk["response"] = rp.calculator.transcript(r["raw_response"],
                                                      r.get("calculator_calls") or [])
            pk["calculator"] = True
            pk["answer_matches_calc"] = r.get("answer_matches_calc")
        if r["condition"] == "answer_from_state":
            pk["stage1_state"] = (rp.truncated_state(stage1.get(pid, "")) if r.get("lesion_arm")
                                  else stage1.get(pid, ""))
            if r.get("lesion_id"):
                pk["lesion"] = {k: r.get(k) for k in ("lesion_id", "lesion_note", "lesion_outcome",
                                                      "matches_unlesioned")}
        out.append(pk)
    return out


def in_paper_scope(pks: list) -> set:
    """Keys the paper labels (METHODS_LOG step 41): every incorrect S response, plus the A response
    on each problem where A is wrong and S is right (the errors S fixed)."""
    s_right = {p["problem_id"] for p in pks if p["condition"] == "simulation" and p["correct"] is True}
    return ({p["key"] for p in pks if p["condition"] == "simulation" and p["correct"] is not True}
            | {p["key"] for p in pks if p["condition"] == "algebraic" and p["correct"] is not True
               and p["problem_id"] in s_right})


def show(pk: dict) -> str:
    lines = [f"{'=' * 90}", f"KEY {pk['key']}   [{pk['set']}, exp {pk['experiment']}, {pk['regime']}]",
             f"ground truth {pk['ground_truth']}   predicted {pk['predicted']}   correct {pk['correct']}"
             + (f"   matches_original {pk['matches_original']}" if pk["experiment"] == 2 else "")]
    if pk.get("figure"):
        lines.append(f"FIGURE {pk['figure']}")
    lines += ["", "PROBLEM", pk["problem_text"], "", "QUESTION STEM", str(pk["question"]), "", "GOLD"]
    for k, v in pk["gold"].items():
        if isinstance(v, list):
            lines.append(f"  {k}:")
            lines += [f"    [{i}] {x}" for i, x in enumerate(v)]
        else:
            lines.append(f"  {k}: {v}")
    if pk.get("violations"):
        lines += ["", "FORMAT VIOLATIONS (runner)"] + [f"  - {v}" for v in pk["violations"]]
    if pk.get("lesion"):
        lines += ["", f"LESION {json.dumps(pk['lesion'])}"]
    if pk.get("stage1_state") is not None:
        lines += ["", "STAGE-1 STATE GIVEN TO STAGE 2", pk["stage1_state"]]
    if pk.get("calculator"):
        lines += ["", "CALCULATOR RUN: [calculate: <expression> -> <result>] marks each tool call; "
                  f"reported value equals a tool result: {pk.get('answer_matches_calc')}"]
    lines += ["", f"RESPONSE ({pk['condition']})", pk["response"], ""]
    return "\n".join(lines)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def check_label(l: dict, pk: dict, version: str) -> list:
    """Codebook checks for one label against its packet; returns the problems found.
    Shared with the human annotation dashboard (annotate.py)."""
    missing = [f for f in REQUIRED if f not in l]
    if missing:
        return [f"missing fields {missing}"]
    errs = []
    if l["condition"] != pk["condition"] or str(l["problem_id"]) != pk["problem_id"]:
        errs.append("condition/problem_id disagree with the key")
    loc = l["location"]
    if loc not in LOCATIONS:
        errs.append(f"unknown location {loc!r}")
    elif loc not in ALLOWED[pk["condition"]]:
        errs.append(f"location {loc} is not allowed for condition {pk['condition']}")
    if loc == "SCENE.figure" and pk["set"] != "image":
        errs.append("SCENE.figure on a text problem (use SCENE.text)")
    for s in (l["skill_primary"], l["skill_secondary"]):
        if s is not None and s not in SKILLS:
            errs.append(f"unknown skill {s!r}")
    if loc not in ("NONE", "INCOMPLETE") and l["skill_primary"] is None:   # INCOMPLETE: no error visible (rule 8)
        errs.append("an error needs a primary skill")
    if l["skill_secondary"] is not None and l["skill_secondary"] == l["skill_primary"]:
        errs.append("secondary skill repeats the primary")
    flags = l["flags"] or []
    for f in flags:
        if f not in FLAGS:
            errs.append(f"unknown flag {f!r}")
        elif f in ("ORIGINAL_RECALLED", "CHANGE_MISSED") and pk["experiment"] != 2:
            errs.append(f"{f} only applies to Experiment 2 variants")
        elif f in FLAG_CONDITIONS and pk["condition"] not in FLAG_CONDITIONS[f]:
            errs.append(f"{f} does not apply to condition {pk['condition']}")
    if "ORIGINAL_RECALLED" in flags and pk.get("matches_original") is False:
        errs.append("ORIGINAL_RECALLED but the runner found no match with the original's answer")
    if bool(l["correct"]) != bool(pk["correct"]) and pk["condition"] != "state_only":
        errs.append(f"correct={l['correct']} but the runner graded {pk['correct']}")
    if pk["condition"] != "state_only":    # codebook v1.0 rule 6
        if pk["correct"] and loc != "NONE" and "CORRECT_DESPITE_ERROR" not in flags:
            errs.append("an error on a correct response needs CORRECT_DESPITE_ERROR")
        if "CORRECT_DESPITE_ERROR" in flags and (not pk["correct"] or loc == "NONE"):
            errs.append("CORRECT_DESPITE_ERROR needs a correct response with an error location")
    if loc == "NONE" and pk["correct"] is False and not flags:
        errs.append("location NONE on an incorrect response needs a flag (e.g. GOLD_DISPUTE)")
    if loc not in ("NONE", "INCOMPLETE"):     # INCOMPLETE may have nothing to quote (rule 8)
        ev = l["evidence"]
        if not ev or norm(ev) not in norm(pk["response"]):
            errs.append("evidence is not a verbatim quote from the response")
    ref = l["gold_ref"]
    if ref != "none":
        m = GOLD_REF.match(ref or "")
        if not m:
            errs.append(f"gold_ref {ref!r} is not scene[i], evolution[i], changed_from_original[i] or none")
        else:
            facts = pk["gold"].get(m.group(1)) or []
            if int(m.group(2)) >= len(facts):
                errs.append(f"gold_ref {ref} does not exist ({len(facts)} {m.group(1)} facts)")
    c = l["confidence"]
    if not isinstance(c, (int, float)) or isinstance(c, bool) or not 0 <= c <= 1:
        errs.append(f"confidence {c!r} not in [0, 1]")
    if str(l["codebook_version"]) != version:
        errs.append(f"codebook_version {l['codebook_version']} but the codebook is v{version}")
    return errs


def validate(results: Path) -> int:
    pks = {p["key"]: p for p in packets(results)}
    path = labels_path(results)
    labels = read_labels(path)
    version = codebook_version()
    errs = []
    seen = Counter(l.get("key") for l in labels)
    for k, n in seen.items():
        if n > 1:
            errs.append(f"{k}: labelled {n} times")
    for l in labels:
        k = l.get("key")
        pk = pks.get(k)
        if pk is None:
            errs.append(f"{k}: no judgeable record with this key in {results.name}")
            continue
        errs += [f"{k}: {e}" for e in check_label(l, pk, version)]
    unlabelled = [k for k in pks if k not in seen]
    scope = in_paper_scope(list(pks.values()))
    print(f"{results.name}: {len(pks)} judgeable responses, {len(labels)} labels, "
          f"{len(unlabelled)} still unlabelled  (codebook v{version}); "
          f"paper scope {len(scope & set(seen))}/{len(scope)} labelled")
    if errs:
        print(f"\n{len(errs)} problem(s):")
        for e in errs:
            print(f"  - {e}")
        return 1
    print("all labels valid")
    return 0


def summarize(results: Path) -> int:
    labels = read_labels(labels_path(results))
    pks = {p["key"]: p for p in packets(results)}
    if not labels:
        sys.exit("no labels yet")
    rows = [(l, pks.get(l["key"], {})) for l in labels]
    by = defaultdict(Counter)
    for l, p in rows:
        by[(p.get("set"), p.get("experiment"), l["condition"])][l["location"]] += 1
    locs = ["NONE", "SCENE.figure", "SCENE.text", "REGIME", "EVOLUTION", "DERIVATION", "ANSWER", "INCOMPLETE"]
    print(f"{'set':<6}{'exp':>4} {'condition':<19}" + "".join(f"{c:>13}" for c in locs))
    for (s, e, c), cnt in sorted(by.items(), key=lambda x: tuple(str(v) for v in x[0])):
        print(f"{str(s):<6}{str(e):>4} {c:<19}" + "".join(f"{cnt.get(x, 0):>13}" for x in locs))
    print("\nskills (primary):", dict(Counter(l["skill_primary"] for l, _ in rows if l["skill_primary"])))
    print("flags:", dict(Counter(f for l, _ in rows for f in (l["flags"] or []))))
    by_regime = defaultdict(Counter)
    for l, p in rows:
        by_regime[p.get("regime")][l["location"]] += 1
    print("\nby regime:")
    for reg, cnt in by_regime.items():
        print(f"  {reg}: {dict(cnt)}")
    disputes = [l["key"] for l, _ in rows if "GOLD_DISPUTE" in (l["flags"] or [])]
    if disputes:
        print(f"\nGOLD_DISPUTE (needs a human before analysis): {disputes}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["next", "validate", "summarize", "packets"])
    ap.add_argument("results", help="results file (path, or name under eval/results)")
    ap.add_argument("--n", type=int, default=5, help="next: how many responses to show")
    ap.add_argument("--condition", default=None, help="next: only this condition")
    ap.add_argument("--scope", choices=["all", "paper"], default="all",
                    help="next: 'paper' = incorrect S, plus incorrect A where S is right")
    args = ap.parse_args()
    results = resolve(args.results)
    JUDGEMENTS.mkdir(exist_ok=True)

    if args.command == "validate":
        return validate(results)
    if args.command == "summarize":
        return summarize(results)
    pks = packets(results)
    if args.command == "packets":
        out = JUDGEMENTS / f"{results.stem}.packets.jsonl"
        out.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pks), encoding="utf-8")
        print(f"wrote {len(pks)} packets to {out.relative_to(ROOT)}")
        return 0
    done = {l.get("key") for l in read_labels(labels_path(results))}
    scope = in_paper_scope(pks) if args.scope == "paper" else {p["key"] for p in pks}
    todo = [p for p in pks if p["key"] not in done and p["key"] in scope
            and (args.condition is None or p["condition"] == args.condition)]
    print(f"{len(todo)} unlabelled of {len(pks)}; labels go to {labels_path(results).relative_to(ROOT)}"
          f" (codebook v{codebook_version()})")
    for p in todo[:args.n]:
        print(show(p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
