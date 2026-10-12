#!/usr/bin/env python3
"""Several runs of one model side by side: accuracy, paired effects, lesions, and how much the
runs agree with each other (the run-to-run variation the results must be read against).

  python eval/analyze_runs.py --model gemma4 --run <study> [<lesions>] --run <study> [<lesions>] ...

Pass each run as --run STUDY [LESIONS]. Every response is re-graded with the current parser.
Paired effects are given per run as (right only in the first condition, right only in the
second), with an exact sign-test p-value, so the spread across runs is visible directly.
"""
from __future__ import annotations

import argparse
import collections as C
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_pilot as rp  # noqa: E402
from analyze_run import binom_two_sided, load  # noqa: E402

CONDS = ("algebraic", "simulation", "answer_from_state")
SHORT = {"algebraic": "A", "simulation": "S", "answer_from_state": "S2", "state_only": "S1"}


def lesion_summary(path):
    if not path:
        return None
    L = rp.read_result_records(Path(path))
    ctl = {r["lesion_id"]: r for r in L if r.get("lesion_arm") == "control"}
    les = [r for r in L if r.get("lesion_arm") == "lesioned"]
    ok = [r for r in les if ctl.get(r["lesion_id"], {}).get("correct")]
    out = C.Counter(r.get("lesion_outcome") for r in ok)
    return dict(applied=len(les), interp=len(ok), tracked=out["tracked"], unchanged=out["unchanged"],
                other=out["other"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--run", nargs="+", action="append", required=True, metavar="FILE")
    args = ap.parse_args()
    entries = {e["id"]: e for e in rp.study_entries()}
    runs = [(load(r[0]), r[1] if len(r) > 1 else None, Path(r[0]).name) for r in args.run]
    exp = {1: sorted(p for p, e in entries.items() if e["experiment"] == 1),
           2: sorted(p for p, e in entries.items() if e["experiment"] == 2)}

    print(f"### {args.model}: {len(runs)} run(s)")
    for i, (_, _, name) in enumerate(runs, 1):
        print(f"  run {i}: {name}")

    print("\n== Accuracy per run (correct / problems)")
    for e, label in ((1, "originals (130)"), (2, "variants (122)")):
        for c in CONDS:
            vals = [sum(1 for p in exp[e] if rs.get((c, p), {}).get("correct")) for rs, _, _ in runs]
            n = len(exp[e])
            print(f"  {label:<16} {SHORT[c]:<3} " + "  ".join(f"{v:>3}" for v in vals)
                  + f"   mean {sum(vals) / len(vals):5.1f} ({100 * sum(vals) / len(vals) / n:.0f}%)  range {min(vals)}-{max(vals)}")

    def paired(rs, pids, c1, c2):
        a = sum(1 for p in pids if rs.get((c1, p), {}).get("correct") and not rs.get((c2, p), {}).get("correct"))
        b = sum(1 for p in pids if rs.get((c2, p), {}).get("correct") and not rs.get((c1, p), {}).get("correct"))
        return a, b

    print("\n== Paired effects per run: (right only in first, right only in second), sign-test p")
    tests = [("S vs A", "simulation", "algebraic"), ("S2 vs S", "answer_from_state", "simulation"),
             ("S2 vs A", "answer_from_state", "algebraic")]
    for e, label in ((1, "originals"), (2, "variants")):
        for name, c1, c2 in tests:
            cells = []
            for rs, _, _ in runs:
                a, b = paired(rs, exp[e], c1, c2)
                cells.append(f"({a:>2},{b:>2}) p={binom_two_sided(a, a + b):.3f}")
            print(f"  {label:<10} {name:<8} " + "   ".join(cells))
        if e == 1:
            for reg in ("dynamic", "spatial"):
                sub = [p for p in exp[1] if entries[p]["regime"] == reg]
                cells = []
                for rs, _, _ in runs:
                    a, b = paired(rs, sub, "simulation", "algebraic")
                    cells.append(f"({a:>2},{b:>2}) p={binom_two_sided(a, a + b):.3f}")
                print(f"  {'  ' + reg:<10} {'S vs A':<8} " + "   ".join(cells))

    print("\n== Original -> variant, per run (right on original only, on variant only), p; recall")
    pairs = [(p.split("~v")[0], p) for p in exp[2]]
    for c in CONDS:
        cells = []
        for rs, _, _ in runs:
            lost = sum(1 for o, v in pairs if rs.get((c, o), {}).get("correct") and not rs.get((c, v), {}).get("correct"))
            gain = sum(1 for o, v in pairs if rs.get((c, v), {}).get("correct") and not rs.get((c, o), {}).get("correct"))
            rec = sum(1 for _, v in pairs if rs.get((c, v), {}).get("matches_original"))
            cells.append(f"({lost:>2},{gain:>2}) p={binom_two_sided(lost, lost + gain):.3f} recall {rec}")
        print(f"  {SHORT[c]:<3} " + "   ".join(cells))

    print("\n== Lesions per run: applied / interpretable (control right) -> tracked, unchanged, other")
    for i, (_, les, _) in enumerate(runs, 1):
        s = lesion_summary(les)
        print(f"  run {i}: " + (f"{s['applied']} / {s['interp']} -> {s['tracked']}, {s['unchanged']}, {s['other']}"
                                if s else "(no lesion file yet)"))

    if len(runs) > 1:
        print("\n== Agreement between runs (same condition, same problem)")
        for (i, (r1, _, _)), (j, (r2, _, _)) in itertools.combinations(enumerate(runs, 1), 2):
            for c in CONDS + ("state_only",):
                keys = [k for k in r1 if k[0] == c and k in r2]
                same_text = sum(1 for k in keys if r1[k].get("raw_response") == r2[k].get("raw_response"))
                if c == "state_only":
                    print(f"  runs {i}-{j} {SHORT[c]:<3} identical responses {same_text}/{len(keys)}")
                    continue
                same_grade = sum(1 for k in keys if bool(r1[k].get("correct")) == bool(r2[k].get("correct")))
                print(f"  runs {i}-{j} {SHORT[c]:<3} identical responses {same_text}/{len(keys)}   "
                      f"same grade {same_grade}/{len(keys)}")


if __name__ == "__main__":
    main()
