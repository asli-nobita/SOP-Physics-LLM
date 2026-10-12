#!/usr/bin/env python3
"""Format compliance of two results files on the problems they share, scored with the current
checker and parser, so a difference reflects the prompts (or model), not the scoring.

  python eval/compare_format.py <old results> <new results>

Reports per condition: fully clean responses, LaTeX in key: value lines, the "The answer is"
line, missing sections, bare headings, state-key consistency, mean output tokens and accuracy;
for SCENE: givens repeated as given.<property>, and how many lesions apply (and in which form)."""
from __future__ import annotations

import collections as C
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_pilot as rp  # noqa: E402


def load(path):
    return {(r["condition"], str(r["problem_id"])): r for r in rp.read_result_records(Path(path))
            if not r.get("lesion_arm") and r.get("raw_response")}


def scene_repeats(raw):
    """SCENE lines that restate another SCENE line's property under given."""
    keys = [re.sub(r"^given\.", "", k.lower()) for k in rp.parse_response(raw).keys("SCENE")]
    return sum(n - 1 for n in C.Counter(keys).values() if n > 1)


def main():
    old, new = load(sys.argv[1]), load(sys.argv[2])
    shared = sorted(set(old) & set(new))
    probs = sorted({p for _, p in shared})
    print(f"{len(probs)} problems, {len(shared)} responses in both files\n")
    rows = C.OrderedDict()
    for cond in ("algebraic", "simulation", "state_only", "answer_from_state"):
        keys = [k for k in shared if k[0] == cond]
        if not keys:
            continue
        for tag, src in (("old", old), ("new", new)):
            stats = C.Counter()
            for k in keys:
                r = src[k]
                raw = r["raw_response"]
                parsed = rp.parse_response(raw)
                v = [x for x in rp.check_compliance(parsed, cond, raw) if not x.startswith("NOTE")]
                stats["n"] += 1
                stats["clean"] += not v
                stats["latex_in_data"] += any("LaTeX in key" in x for x in v)
                stats["no_answer_line"] += any("answer is" in x for x in v)
                stats["missing_section"] += any("missing section" in x for x in v)
                stats["bare_heading"] += bool(parsed.bare)
                stats["state_keys"] += any("missing keys" in x for x in v)
                stats["no_target"] += any("never wrote TARGET" in x for x in v)
                stats["tokens"] += r.get("completion_tokens") or 0
                if cond != "state_only":
                    stats["correct"] += rp.grade(rp.extract_answer(parsed), r["ground_truth"])["correct"]
                if cond in ("simulation", "state_only"):
                    stats["scene_repeats"] += scene_repeats(raw) > 0
            rows[(cond, tag)] = stats
    cols = ["clean", "latex_in_data", "no_answer_line", "missing_section", "bare_heading",
            "state_keys", "no_target", "scene_repeats", "correct"]
    print(f"{'condition':<18}{'':5}" + "".join(f"{c[:13]:>14}" for c in cols) + f"{'mean_tok':>10}")
    for (cond, tag), s in rows.items():
        n = s["n"]
        print(f"{cond:<18}{tag:<5}" + "".join(f"{s[c]:>9}/{n:<4}" for c in cols) + f"{s['tokens'] // max(n, 1):>10}")

    specs = [l for l in json.loads(rp.LESIONS.read_text(encoding="utf-8"))["lesions"] if l["problem"] in probs]
    print(f"\nlesions on these problems: {len(specs)}")
    for tag, src in (("old", old), ("new", new)):
        res = C.Counter()
        for sp in specs:
            r = src.get(("state_only", sp["problem"]))
            if not r:
                res["no state"] += 1
                continue
            les, note = rp.apply_lesion(rp.truncated_state(r["raw_response"]), sp["find"], sp["replace"], sp.get("unit"))
            if les is None:
                res["skip: not found" if "occurs 0" in note else "skip: different keys"] += 1
            else:
                res["applied, in SI" if "matched in SI" in note else "applied, as written"] += 1
                res["  of which: repeated given"] += "the same given repeated" in note
        print(f"  {tag}: {dict(res)}")


if __name__ == "__main__":
    main()
