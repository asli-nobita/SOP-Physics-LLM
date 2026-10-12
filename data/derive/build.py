#!/usr/bin/env python3
"""Check every derived lesion and variant, then write them into the data files.

    python data/derive/build.py --check     # verify only, write nothing
    python data/derive/build.py             # verify, then merge into the JSON files

Each topic module (coulomb.py, ...) holds solvers and an ITEMS list. For every item:
  - original() must reproduce the SciBench answer key within the grading tolerance (5%),
    using the runner's own loader, so unit and power-of-ten handling are the same as at
    grading time. A solver that cannot reproduce its original is not trusted for the rest;
  - the lesioned answer and the variant answer must each differ from the original beyond
    tolerance, so 'unchanged' and 'recalled the original' are detectable;
  - a variant's unit must carry exactly the power of ten its answer_number assumes, and the
    written variant must load back with the intended answer.
Entries for problems no module defines (the six pilot items, written by hand) are kept.
See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import argparse
import importlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(HERE))
import run_pilot  # noqa: E402  (loader, strip_power: the grading-time code paths)

MODULES = ["coulomb", "fields", "gauss", "kinematics", "energy", "momentum", "orbits", "misc"]
TOL = 0.05
LESIONS = ROOT / "data" / "lesions.json"
VARIANTS = ROOT / "data" / "variants" / "variants.json"
VARIANT_GOLD = ROOT / "data" / "variants" / "gold_facts.json"


def sig(x: float, n: int = 3) -> str:
    """n significant figures, keeping trailing zeros (9 -> '9.00')."""
    if x == 0:
        return "0"
    s = f"{x:#.{n}g}"
    if "e" in s:
        mant, ex = s.split("e")
        return f"{mant.rstrip('.')}e{int(ex)}"
    return s.rstrip(".")


def differs(a: float, b: float) -> bool:
    """True if a and b are distinguishable at the grading tolerance (also when one is 0)."""
    if b == 0 or a == 0:
        return abs(a - b) > 1e-12
    return not math.isclose(a, b, rel_tol=TOL)


def close(a: float, b: float) -> bool:
    if b == 0:
        return abs(a) < 1e-9
    return math.isclose(a, b, rel_tol=TOL)


NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?")


def mentions(lines: list, value: float) -> bool:
    """True if some number in the gold evolution matches the solver's answer within 1%, up
    to an SI prefix (the text may say 7.0 uC where the value is 7.0e-6 C). Catches gold text
    written by hand that disagrees with the computed answer."""
    if value == 0:
        return True
    for line in lines:
        for m in NUM.finditer(line.replace(",", "")):
            x = abs(float(m.group()))
            if x and any(math.isclose(x, abs(value) * 10 ** (3 * k), rel_tol=0.01) for k in range(-5, 6)):
                return True
    return False


def build_item(item: dict, fails: list) -> tuple:
    pid = item["problem"]
    prob = run_pilot.load_problem(pid)
    key = prob.answer
    orig = float(item["original"]())
    if not close(orig, key):
        fails.append(f"{pid}: solver gives {orig:.4g}, answer key {key:.4g}; nothing derived")
        return None, None, None, None
    line = [f"{pid:<24} key {key:<10.4g} solver {orig:<10.4g}"]

    lesion = skip = None
    L = item.get("lesion")
    if L:
        les = float(L["answer"]())
        if not differs(les, key):
            fails.append(f"{pid}: lesion answer {les:.4g} is within tolerance of {key:.4g}")
        lesion = {
            "id": f"{pid}#L1", "problem": pid, "quantity": L["quantity"],
            "find": L["find"], "replace": L["replace"], "unit": L["unit"],
            "answer_original": float(sig(key, 4)), "answer_lesioned": float(sig(les, 4)),
            "answer_unit": L["answer_unit"], "why": L["why"],
        }
        line.append(f"lesion {les:<10.4g}")
    else:
        skip = {"problem": pid, "reason": item["no_lesion_reason"]}
        line.append(f"{'no lesion':<17}")

    V = item["variant"]
    val = float(V["value"]())
    if not differs(val, key):
        fails.append(f"{pid}: variant answer {val:.4g} is within tolerance of the original {key:.4g}")
    if not mentions(V["evolution"], val):
        fails.append(f"{pid}: variant evolution never states the answer {val:.4g} "
                     "(hand-written gold text disagrees with the solver?)")
    if V.get("check") and not V["check"]():
        fails.append(f"{pid}: variant consistency check failed")
    _, unit_exp = run_pilot.strip_power(V["unit"])
    if unit_exp != V["exp"]:
        fails.append(f"{pid}: variant unit {V['unit']!r} carries 10^{unit_exp}, item says 10^{V['exp']}")
    vid = f"{pid}~v1"
    variant = {"id": vid, "variant_of": pid, "set": prob.kind}
    if prob.kind == "image":
        variant["folder"] = pid
    variant.update({
        "change": V["change"], "problem_text": V["problem_text"],
        "answer_number": sig(val / 10 ** V["exp"]), "unit": V["unit"], "question": V["question"],
    })
    gold = {
        "id": vid, "variant_of": pid, "set": prob.kind, "target": V["target"],
        "answer": {"value": float(sig(val)), "unit": V["answer_unit"]},
        "original_answer": {"value": float(sig(key)), "unit": V["answer_unit"]},
        "changed_from_original": V["changed"], "unchanged_from_original": V["unchanged"],
        "scene": V["scene"], "evolution": V["evolution"],
    }
    if V.get("notes"):
        gold["notes"] = V["notes"]
    line.append(f"variant {val:.4g}")
    print("  ".join(line))
    return lesion, skip, variant, gold


def merge(path: Path, new: list, key: str, container: str | None = None) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.setdefault(container, []) if container else data
    by_id = {r[key]: r for r in new}
    kept = [r for r in rows if r[key] not in by_id]
    out = kept + new
    if container:
        data[container] = out
    else:
        data = out
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="verify only; write nothing")
    args = ap.parse_args()

    fails, lesions, skips, variants, golds = [], [], [], [], []
    for name in MODULES:
        mod = importlib.import_module(name)
        print(f"== {name}: {len(mod.ITEMS)} items")
        for item in mod.ITEMS:
            les, skip, var, gold = build_item(item, fails)
            lesions += [les] if les else []
            skips += [skip] if skip else []
            variants += [var] if var else []
            golds += [gold] if gold else []

    if fails:
        print("\nFAILED:")
        for f in fails:
            print(f"  - {f}")
        return 1
    print(f"\nall checks pass: {len(lesions)} lesions, {len(skips)} problems without a lesion, "
          f"{len(variants)} variants")
    if args.check:
        return 0

    merge(LESIONS, lesions, "id", "lesions")
    merge(LESIONS, skips, "problem", "not_lesioned") if skips else None
    merge(VARIANTS, variants, "id")
    merge(VARIANT_GOLD, golds, "id")

    # read back through the runner: every variant must load with the intended answer
    run_pilot._VARIANTS = None
    for v, g in zip(variants, golds):
        got = run_pilot.load_problem(v["id"]).answer
        if not math.isclose(got, g["answer"]["value"], rel_tol=1e-3):
            print(f"  ! {v['id']} loads with answer {got}, gold says {g['answer']['value']}")
            return 1
    print(f"wrote {LESIONS.relative_to(ROOT)}, {VARIANTS.relative_to(ROOT)}, "
          f"{VARIANT_GOLD.relative_to(ROOT)}; all variants load back correctly")
    coverage()
    return 0


def coverage() -> None:
    """Which dynamic/spatial study problems still lack a lesion decision or a variant."""
    study = [e for e in run_pilot.study_entries() if e["regime"] in ("dynamic", "spatial")]
    les = json.loads(LESIONS.read_text(encoding="utf-8"))
    decided = {l["problem"] for l in les["lesions"]} | {s["problem"] for s in les.get("not_lesioned", [])}
    varied = {v["variant_of"] for v in json.loads(VARIANTS.read_text(encoding="utf-8"))}
    todo = [e["id"] for e in study if e["id"] not in decided or e["id"] not in varied]
    print(f"coverage: {len(study) - len(todo)}/{len(study)} static+dynamic problems done"
          + (f"; missing: {', '.join(todo)}" if todo else ""))


if __name__ == "__main__":
    sys.exit(main())
