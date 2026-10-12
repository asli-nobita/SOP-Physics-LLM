#!/usr/bin/env python3
"""Headline numbers for one model's study run (EXPERIMENTS.md measures), before error judging.

  python eval/analyze_run.py <study results file> [<lesion results file>] [--compare <older study file>]

Every response is re-graded with the current parser. Paired comparisons (S vs A, S2 vs S,
original vs variant) count discordant pairs and give an exact two-sided sign-test p-value
(McNemar). Small cells are reported as counts, never as bare percentages.
"""
from __future__ import annotations

import argparse
import collections as C
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_pilot as rp  # noqa: E402

CONDS = ("algebraic", "simulation", "answer_from_state")
SHORT = {"algebraic": "A", "simulation": "S", "answer_from_state": "S2", "state_only": "S1"}


def binom_two_sided(k: int, n: int) -> float:
    """Exact two-sided sign test: P(at least as extreme as k of n under p = 0.5)."""
    if n == 0:
        return 1.0
    lo = min(k, n - k)
    p = sum(math.comb(n, i) for i in range(lo + 1)) / 2 ** n
    return min(1.0, 2 * p)


def pct(a, n):
    return f"{a}/{n} ({100 * a / n:.0f}%)" if n else "-"


def load(path):
    out = {}
    for r in rp.read_result_records(Path(path)):
        if r.get("lesion_arm") or r.get("dry_run"):
            continue
        r = dict(r)
        if r["condition"] != "state_only" and r.get("raw_response") is not None:
            pred = rp.extract_answer(rp.parse_response(r["raw_response"]))
            r["correct"] = rp.grade(pred, r["ground_truth"])["correct"]
            r["predicted"] = pred
            if r.get("original_ground_truth") is not None or "~v" in str(r["problem_id"]):
                orig = rp.load_problem(str(r["problem_id"])).original_answer
                r["matches_original"] = rp.grade(pred, orig)["correct"] if orig is not None else None
        out[(r["condition"], str(r["problem_id"]))] = r
    return out


def paired(rs, pids, c1, c2):
    """(both, only c1, only c2, neither) over problems answered in both conditions."""
    cnt = C.Counter()
    for p in pids:
        a, b = rs.get((c1, p)), rs.get((c2, p))
        if not a or not b:
            continue
        cnt[(bool(a.get("correct")), bool(b.get("correct")))] += 1
    return cnt[(True, True)], cnt[(True, False)], cnt[(False, True)], cnt[(False, False)]


def show_pair(label, rs, pids, c1, c2):
    both, only1, only2, none = paired(rs, pids, c1, c2)
    n = both + only1 + only2 + none
    p = binom_two_sided(only1, only1 + only2)
    print(f"  {label:<34} n={n:<4} {SHORT[c1]} {both + only1:>3} vs {SHORT[c2]} {both + only2:>3}   "
          f"only {SHORT[c1]}: {only1:<3} only {SHORT[c2]}: {only2:<3} p={p:.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("study")
    ap.add_argument("lesions", nargs="?")
    ap.add_argument("--compare", default=None, help="an older study file (e.g. other prompts)")
    args = ap.parse_args()
    rs = load(args.study)
    entries = {e["id"]: e for e in rp.study_entries()}
    for (c, p), r in rs.items():
        e = entries.get(p, {})
        r.setdefault("regime", e.get("regime"))
        r["image_needed"] = e.get("image_needed")
        r["set"] = e.get("set", r.get("set"))
    exp1 = sorted({p for _, p in rs if entries.get(p, {}).get("experiment") == 1})
    exp2 = sorted({p for _, p in rs if entries.get(p, {}).get("experiment") == 2})

    # ---------------------------------------------------------------- overview
    allr = list(rs.values())
    print(f"== {Path(args.study).name}")
    print(f"records {len(allr)} | problems: originals {len(exp1)}, variants {len(exp2)} | errors "
          f"{sum(1 for r in allr if r.get('error'))} | truncated {sum(1 for r in allr if r.get('finish_reason') == 'length')} | "
          f"no parseable answer {sum(1 for r in allr if r['condition'] != 'state_only' and r.get('predicted') is None)}")
    tok = {c: [r.get("completion_tokens") or 0 for r in allr if r["condition"] == c] for c in SHORT}
    print("mean output tokens: " + ", ".join(f"{SHORT[c]} {sum(v) // max(len(v), 1)}" for c, v in tok.items()),
          f"| S/A length ratio {sum(tok['simulation']) / max(sum(tok['algebraic']), 1):.2f}")

    # ---------------------------------------------------------------- accuracy
    print("\n== Accuracy")
    groups = [("all", lambda r: True), ("text", lambda r: r["set"] == "text"),
              ("image", lambda r: r["set"] == "image"), ("dynamic", lambda r: r["regime"] == "dynamic"),
              ("spatial", lambda r: r["regime"] == "spatial"), ("plug-in", lambda r: r["regime"] == "plug-in")]
    for exp_name, pids in (("Exp 1 originals", exp1), ("Exp 2 variants", exp2)):
        print(f"  {exp_name}")
        for gname, f in groups:
            cells = []
            for c in CONDS:
                sub = [rs[(c, p)] for p in pids if (c, p) in rs and f(rs[(c, p)])]
                cells.append(f"{SHORT[c]} {pct(sum(1 for r in sub if r.get('correct')), len(sub)):<15}")
            if any("-" != x.split()[-1] for x in cells):
                print(f"    {gname:<9} " + "  ".join(cells))

    # ---------------------------------------------------------------- S - A
    print("\n== Simulation effect, S vs A (paired)")
    for exp_name, pids in (("Exp 1", exp1), ("Exp 2", exp2)):
        show_pair(f"{exp_name} all", rs, pids, "simulation", "algebraic")
        for reg in ("dynamic", "spatial"):
            sub = [p for p in pids if rs.get(("simulation", p), {}).get("regime") == reg]
            show_pair(f"{exp_name} {reg}", rs, sub, "simulation", "algebraic")

    # ---------------------------------------------------------------- sufficiency
    print("\n== Sufficiency, S2 (state only, no image, no problem text) vs S (paired)")
    for exp_name, pids in (("Exp 1", exp1), ("Exp 2", exp2)):
        show_pair(f"{exp_name} all", rs, pids, "answer_from_state", "simulation")
        img = [p for p in pids if rs.get(("simulation", p), {}).get("set") == "image"]
        for need in (True, False):
            sub = [p for p in img if rs[("simulation", p)].get("image_needed") is need]
            show_pair(f"{exp_name} image, image_needed={need}", rs, sub, "answer_from_state", "simulation")

    # ---------------------------------------------------------------- variants
    print("\n== Counterfactual variants: original -> variant (paired by problem)")
    pairs = [(p.split("~v")[0], p) for p in exp2]
    for c in CONDS:
        cnt = C.Counter()
        for o, v in pairs:
            if (c, o) in rs and (c, v) in rs:
                cnt[(bool(rs[(c, o)].get("correct")), bool(rs[(c, v)].get("correct")))] += 1
        n = sum(cnt.values())
        lost, gained = cnt[(True, False)], cnt[(False, True)]
        rec = [rs[(c, v)] for _, v in pairs if (c, v) in rs]
        recall = sum(1 for r in rec if r.get("matches_original"))
        print(f"  {SHORT[c]:<3} original {cnt[(True, True)] + lost:>3}/{n} -> variant {cnt[(True, True)] + gained:>3}/{n}   "
              f"right on original only: {lost:<3} variant only: {gained:<3} p={binom_two_sided(lost, lost + gained):.3f}   "
              f"variant answer = original's answer: {recall}/{len(rec)}")

    # ---------------------------------------------------------------- lesions
    if args.lesions:
        L = rp.read_result_records(Path(args.lesions))
        ctl = {r["lesion_id"]: r for r in L if r.get("lesion_arm") == "control"}
        les = [r for r in L if r.get("lesion_arm") == "lesioned"]
        ok = [r for r in les if ctl.get(r["lesion_id"], {}).get("correct")]
        skipped = [r for r in L if r.get("skipped")]
        why = C.Counter("not found" if "occurs 0" in r["skipped"] else "different keys" for r in skipped)
        out = C.Counter(r.get("lesion_outcome") for r in ok)
        print("\n== Lesions (Experiment 1)")
        print(f"  specs {len(les) + len(skipped)}: applied {len(les)}, skipped {len(skipped)} {dict(why)}")
        print(f"  control arm correct: {len(ok)} of {len(les)}  -> interpretable lesions")
        print(f"  outcomes: tracked {out['tracked']}, unchanged {out['unchanged']}, other {out['other']}; "
              f"overrode_state=yes {sum(1 for r in ok if str(r.get('overrode_state', '')).lower().startswith('yes'))}")
        for reg in ("dynamic", "spatial"):
            sub = [r for r in ok if entries.get(str(r["problem_id"]), {}).get("regime") == reg]
            o = C.Counter(r.get("lesion_outcome") for r in sub)
            print(f"    {reg}: tracked {o['tracked']}, unchanged {o['unchanged']}, other {o['other']} (of {len(sub)})")

    # ---------------------------------------------------------------- format
    print("\n== Format compliance (current checker)")
    for c in SHORT:
        sub = [r for r in allr if r["condition"] == c and r.get("raw_response") is not None]
        vs = [[v for v in rp.check_compliance(rp.parse_response(r["raw_response"]), c, r["raw_response"])
               if not v.startswith("NOTE")] for r in sub]
        top = C.Counter(v.split(":")[0].split(" (")[0] for x in vs for v in set(x)).most_common(3)
        print(f"  {SHORT[c]:<3} clean {pct(sum(1 for x in vs if not x), len(vs)):<14} top: " + "; ".join(f"{k} {n}" for k, n in top))

    # ---------------------------------------------------------------- vs older run
    if args.compare:
        old = load(args.compare)
        print(f"\n== vs {Path(args.compare).name} (same problems; outputs also vary run to run)")
        for exp_name, pids in (("Exp 1", exp1), ("Exp 2", exp2)):
            cells = []
            for c in CONDS:
                ks = [p for p in pids if (c, p) in rs and (c, p) in old]
                cells.append(f"{SHORT[c]} {sum(1 for p in ks if old[(c, p)].get('correct'))} -> "
                             f"{sum(1 for p in ks if rs[(c, p)].get('correct'))} (of {len(ks)})")
            print(f"  {exp_name}: " + "   ".join(cells))


if __name__ == "__main__":
    main()
