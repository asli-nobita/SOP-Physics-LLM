"""Print problems with their answer keys and gold facts: python data/derive/show.py <id> ..."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
gt = {f"{g['source']}:{g['problemid']}": g for g in json.loads((ROOT/"data/text_problems/gold_facts.json").read_text(encoding="utf-8"))}
gi = {g["folder"]: g for g in json.loads((ROOT/"data/image_problems/gold_facts.json").read_text(encoding="utf-8"))}
for pid in sys.argv[1:]:
    if ":" in pid:
        src, p = pid.split(":", 1)
        d = next(r for r in json.loads((ROOT/f"data/text_problems/{src}.json").read_text(encoding="utf-8")) if r["problemid"].strip() == p)
        g = gt[pid]
    else:
        d = json.loads((ROOT/f"data/image_problems/problem/{pid}/data.json").read_text(encoding="utf-8")); g = gi[pid]
    print(f"\n===== {pid} [{g['tag']}{', image_needed=' + str(g['image_needed']) if 'image_needed' in g else ''}]")
    print("TEXT:", d["problem_text"].strip()); print("KEY:", repr(d["answer_number"]), "|", repr(d["unit"]))
    print("SCENE:"); [print("  -", s) for s in g["scene"]]
    print("EVOL:"); [print("  -", s) for s in g["evolution"]]
    if g.get("notes"): print("NOTES:", g["notes"])
