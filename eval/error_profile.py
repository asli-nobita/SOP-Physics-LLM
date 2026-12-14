#!/usr/bin/env python3
"""
Error profiles for the paper (METHODS_LOG steps 41-43): counts of error type in

  Figure 1  every incorrect S response;
  Figure 2  the A responses that S fixed (A wrong, S right on the same problem).

  python eval/error_profile.py <results file> [<results file> ...] [--out eval/figures]

Reads the codebook labels in eval/judgements/ (they must cover the paper scope; run
`judge.py validate` first). "Type of error" is the primary skill of the first error the answer
depends on (codebook rule 1); the location is tabulated alongside. Labels flagged GOLD_DISPUTE
with location NONE are left out of the counts and listed, since the error may be the key's.
Prints markdown tables and writes fig_errors_S.png and fig_errors_A_fixed.png.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import judge

SKILLS = ["VP", "SP.geom", "SP.dir", "AI", "SL", "LD", "CR", "PD", "AR", "LR", "CA", "INCOMPLETE"]
SKILL_NAMES = {
    "VP": "visual perception", "SP.geom": "spatial: geometry", "SP.dir": "spatial: direction/sign",
    "AI": "assumption", "SL": "law/formula", "LD": "decomposition", "CR": "causal reasoning",
    "PD": "route to target", "AR": "abstract reasoning", "LR": "logical/reading",
    "CA": "calculation", "INCOMPLETE": "no answer",
}
LOCATIONS = ["SCENE.figure", "SCENE.text", "REGIME", "EVOLUTION", "DERIVATION", "ANSWER", "INCOMPLETE"]
FLAGS = ["STATE_VACUOUS", "STATE_ANSWER_DISSOCIATION", "ANSWER_UNSUPPORTED", "CHANGE_MISSED",
         "ORIGINAL_RECALLED", "TARGET_MISREAD"]


def model_name(results: Path) -> str:
    stem = results.stem.replace("study_ollama_", "")
    return stem.rsplit("_", 2)[0]


def error_type(label: dict) -> str:
    return "INCOMPLETE" if label["location"] == "INCOMPLETE" else label["skill_primary"]


def collect(results: Path) -> dict:
    pks = {p["key"]: p for p in judge.packets(results)}
    scope = judge.in_paper_scope(list(pks.values()))
    labels = {l["key"]: l for l in judge.read_labels(judge.labels_path(results))}
    missing = scope - labels.keys()
    if missing:
        raise SystemExit(f"{results.name}: {len(missing)} in-scope responses unlabelled; label them first")
    sets = {"S": [], "A": [], "disputed": []}
    for key in sorted(scope):
        lab, pk = labels[key], pks[key]
        row = {**lab, "set": pk["set"], "experiment": pk["experiment"]}
        if lab["location"] == "NONE":
            sets["disputed"].append(row)
        else:
            sets["S" if pk["condition"] == "simulation" else "A"].append(row)
    return sets


def table(title: str, rows_by_model: dict, field, order: list, names: dict | None = None) -> str:
    models = list(rows_by_model)
    counts = {m: Counter(field(r) for r in rows) for m, rows in rows_by_model.items()}
    out = [f"**{title}**", "",
           "| " + " | ".join(["type"] + models + ["total"]) + " |",
           "|" + "---|" * (len(models) + 2)]
    for k in order:
        n = [counts[m][k] for m in models]
        if sum(n):
            label = f"`{k}` {names[k]}" if names else f"`{k}`"
            out.append("| " + " | ".join([label] + [str(x) for x in n] + [str(sum(n))]) + " |")
    tot = [len(rows_by_model[m]) for m in models]
    out.append("| " + " | ".join(["**all**"] + [f"**{x}**" for x in tot] + [f"**{sum(tot)}**"]) + " |")
    return "\n".join(out)


def by_set_table(title: str, rows_by_model: dict) -> str:
    """Error type split by problem modality (image vs text), both models pooled."""
    rows = [r for rs in rows_by_model.values() for r in rs]
    kinds = sorted({r["set"] for r in rows})
    counts = {k: Counter(error_type(r) for r in rows if r["set"] == k) for k in kinds}
    out = [f"**{title}**", "", "| " + " | ".join(["type"] + kinds) + " |", "|" + "---|" * (len(kinds) + 1)]
    for s in SKILLS:
        n = [counts[k][s] for k in kinds]
        if sum(n):
            out.append("| " + " | ".join([f"`{s}`"] + [str(x) for x in n]) + " |")
    out.append("| " + " | ".join(["**all**"] + [f"**{sum(counts[k].values())}**" for k in kinds]) + " |")
    return "\n".join(out)


def flag_table(title: str, rows_by_model: dict) -> str:
    models = list(rows_by_model)
    out = [f"**{title}**", "", "| " + " | ".join(["flag"] + models) + " |", "|" + "---|" * (len(models) + 1)]
    for f in FLAGS:
        n = [sum(f in (r.get("flags") or []) for r in rows_by_model[m]) for m in models]
        if sum(n):
            out.append("| " + " | ".join([f"`{f}`"] + [str(x) for x in n]) + " |")
    return "\n".join(out)


def figure(rows_by_model: dict, title: str, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    models = list(rows_by_model)
    counts = {m: Counter(error_type(r) for r in rows) for m, rows in rows_by_model.items()}
    kinds = [s for s in SKILLS if any(counts[m][s] for m in models)]
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    width = 0.8 / len(models)
    for i, m in enumerate(models):
        xs = [j + (i - (len(models) - 1) / 2) * width for j in range(len(kinds))]
        bars = ax.bar(xs, [counts[m][k] for k in kinds], width,
                      label=f"{m} (n = {len(rows_by_model[m])})")
        ax.bar_label(bars, fontsize=7, padding=1)
    ax.set_xticks(range(len(kinds)))
    ax.set_xticklabels([f"{k}\n{SKILL_NAMES[k]}" for k in kinds], fontsize=7, rotation=45, ha="right",
                       rotation_mode="anchor")
    ax.set_ylabel("count")
    ax.set_title(title, fontsize=10)
    ax.legend(fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", nargs="+")
    ap.add_argument("--out", default=str(judge.HERE / "figures"))
    args = ap.parse_args()

    data = {model_name(judge.resolve(r)): collect(judge.resolve(r)) for r in args.results}
    S = {m: d["S"] for m, d in data.items()}
    A = {m: d["A"] for m, d in data.items()}

    print(table("Figure 1. Incorrect S responses: type of first error", S, error_type, SKILLS, SKILL_NAMES))
    print()
    print(table("Incorrect S responses: location of first error", S, lambda r: r["location"], LOCATIONS))
    print()
    print(by_set_table("Incorrect S responses by modality (both models)", S))
    print()
    print(flag_table("Incorrect S responses: flags", S))
    print()
    print(table("Figure 2. A errors that S fixed: type of error", A, error_type, SKILLS, SKILL_NAMES))
    print()
    print(table("A errors that S fixed: location", A, lambda r: r["location"], LOCATIONS))
    print()
    print(by_set_table("A errors that S fixed, by modality (both models)", A))
    print()
    print(flag_table("A errors that S fixed: flags", A))
    print()
    print("**Left out (GOLD_DISPUTE, pending human review)**")
    for m, d in data.items():
        for r in d["disputed"]:
            print(f"- {m} {r['condition']} {r['problem_id']}")

    out = Path(args.out)
    figure(S, "Incorrect S responses: type of first error", out / "fig_errors_S.png")
    figure(A, "A errors fixed by S: type of error", out / "fig_errors_A_fixed.png")
    print(f"\nfigures written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
