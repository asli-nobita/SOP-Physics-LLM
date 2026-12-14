#!/usr/bin/env python3
"""
Human error annotation in the browser, with the judge's codebook (eval/codebook.md v1.0).

  python eval/annotate.py                                  # agreement sample, both runs of record
  python eval/annotate.py --annotator hamza --port 8766 --no-browser
  python eval/annotate.py --compare                        # show the judge's label once yours is saved

Serves http://127.0.0.1:8766 (loopback only; Ctrl+C to stop). Each response is shown with the
problem text (and figure), the ground truth and prediction, the gold facts, and for S2 the stage-1
state it was given. The form takes one label in the record format of codebook section 4:
location, primary and secondary skill, flags, gold reference, a verbatim evidence quote,
explanation, confidence and notes. Only the codes a response's condition allows are offered, and
each label is checked on save with the same rules as `judge.py validate`.

Labels are saved to eval/judgements/<results stem>.human.labels.jsonl, one JSON object per line,
next to (never inside) the judge's <stem>.labels.jsonl. Each carries an "annotator" field.

Scope (sidebar):
  Sample     the agreement sample of codebook section 6: about 80 responses from the paper's set
             (METHODS_LOG step 41), 10 per model x condition (S, A) x modality (image, text), drawn
             once with a fixed seed into eval/judgements/agreement_sample.json. Responses the
             judge marked GOLD_DISPUTE are not drawn.
  Paper set  every response in the paper's set (incorrect S, plus incorrect A where S is right).
  All        every judgeable response in the file.

The judge's labels are never sent to the page unless --compare is given, and even then only for
a response you have already labelled, so the agreement check stays blind.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge  # noqa: E402
from run_pilot import sniff_mime  # noqa: E402

SAMPLE = judge.JUDGEMENTS / "agreement_sample.json"
SAMPLE_SEED = 20261012
PER_STRATUM = 10
FIELDS = ("location", "skill_primary", "skill_secondary", "flags", "gold_ref", "evidence",
          "explanation", "confidence", "notes")

_lock = threading.Lock()
_packets: dict = {}
CFG = {"annotator": "human", "compare": False}


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------

def labelled_results() -> list:
    """Results files the judge has labelled: the ones with a paper set to annotate."""
    out = []
    for lab in sorted(judge.JUDGEMENTS.glob("*.labels.jsonl")):
        if lab.name.endswith(".human.labels.jsonl"):
            continue
        res = judge.rp.RESULTS / (lab.name[:-len(".labels.jsonl")] + ".json")
        if res.is_file():
            out.append(res)
    return out


def resolve(name: str) -> Path | None:
    return next((p for p in labelled_results() if p.name == name), None)


def human_path(results: Path) -> Path:
    return judge.JUDGEMENTS / f"{results.stem}.human.labels.jsonl"


def model_name(results: Path) -> str:
    return results.stem.replace("study_ollama_", "").rsplit("_", 2)[0]


def packets(results: Path) -> dict:
    with _lock:
        if results.name not in _packets:
            _packets[results.name] = {p["key"]: p for p in judge.packets(results)}
        return _packets[results.name]


def judge_labels(results: Path) -> dict:
    return {l["key"]: l for l in judge.read_labels(judge.labels_path(results))}


def human_labels(results: Path) -> dict:
    return {l["key"]: l for l in judge.read_labels(human_path(results))}


def write_jsonl(path: Path, rows: list) -> None:
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".annotate_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def load_sample() -> dict:
    """The agreement sample; drawn once, then read back so it never changes under the annotator."""
    if SAMPLE.exists():
        return json.loads(SAMPLE.read_text(encoding="utf-8"))
    rng = random.Random(SAMPLE_SEED)
    items, strata = [], {}
    for res in labelled_results():
        pks, jl = packets(res), judge_labels(res)
        scope = judge.in_paper_scope(list(pks.values()))
        for cond in ("simulation", "algebraic"):
            for kind in ("image", "text"):
                pool = sorted(k for k in scope if pks[k]["condition"] == cond and pks[k]["set"] == kind
                              and "GOLD_DISPUTE" not in (jl.get(k, {}).get("flags") or []))
                pick = rng.sample(pool, min(PER_STRATUM, len(pool)))
                strata[f"{model_name(res)}|{cond}|{kind}"] = {"drawn": len(pick), "pool": len(pool)}
                items += [{"file": res.name, "key": k} for k in pick]
    sample = {"created": dt.date.today().isoformat(), "seed": SAMPLE_SEED,
              "per_stratum": PER_STRATUM, "codebook_version": judge.codebook_version(),
              "note": "codebook section 6 agreement sample; drawn by eval/annotate.py, do not edit",
              "strata": strata, "items": items}
    SAMPLE.write_text(json.dumps(sample, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"drew the agreement sample: {len(items)} responses -> {SAMPLE.relative_to(judge.ROOT)}")
    return sample


def sample_keys(name: str) -> list:
    return [it["key"] for it in load_sample()["items"] if it["file"] == name]


def codebook_defs() -> dict:
    """One-line definitions of every code, read from the codebook's tables (for tooltips)."""
    text = judge.CODEBOOK.read_text(encoding="utf-8")
    rows = {}
    for line in text.splitlines():
        m = re.match(r"^\|\s*`([A-Za-z_.]+)`\s*\|(.*)\|\s*$", line)
        if m and m.group(1) not in rows:
            rows[m.group(1)] = [re.sub(r"[`*]", "", c).strip() for c in m.group(2).split("|")]
    loc = {}
    for c in judge.LOCATIONS & rows.keys():
        cells = rows[c]   # location table: name | the first error is in... | compared against;
        loc[c] = f"{cells[1]}: {cells[0]}" if c.startswith("SCENE.") else cells[1]   # SCENE: when | name
    skills = {c: f"{rows[c][0]}: {rows[c][1]}" for c in judge.SKILLS & rows.keys()}
    flags = {c: rows[c][1] for c in judge.FLAGS & rows.keys()}
    return {"locations": loc, "skills": skills, "flags": flags}


# --------------------------------------------------------------------------
# api
# --------------------------------------------------------------------------

def list_files() -> list:
    out = []
    for res in labelled_results():
        pks, hl = packets(res), human_labels(res)
        scope = judge.in_paper_scope(list(pks.values()))
        sk = sample_keys(res.name)
        out.append({"name": res.name, "model": model_name(res),
                    "sample": [len(sk), sum(k in hl for k in sk)],
                    "paper": [len(scope), sum(k in hl for k in scope)],
                    "all": [len(pks), sum(k in hl for k in pks)]})
    return out


def file_payload(res: Path) -> dict:
    pks, hl = packets(res), human_labels(res)
    scope = judge.in_paper_scope(list(pks.values()))
    sample = set(sample_keys(res.name))
    items = [{"key": k, "condition": p["condition"], "problem_id": p["problem_id"], "set": p["set"],
              "experiment": p["experiment"], "correct": p["correct"],
              "sample": k in sample, "paper": k in scope, "done": k in hl}
             for k, p in pks.items()]
    return {"name": res.name, "model": model_name(res), "items": items}


def item_payload(res: Path, key: str) -> dict | None:
    pk = packets(res).get(key)
    if pk is None:
        return None
    mine = human_labels(res).get(key)
    out = {**pk, "label": mine,
           "allowed_locations": sorted(judge.ALLOWED[pk["condition"]] - (
               set() if pk["set"] == "image" else {"SCENE.figure"})),
           "allowed_flags": [f for f in sorted(judge.FLAGS)
                             if (f not in judge.FLAG_CONDITIONS or pk["condition"] in judge.FLAG_CONDITIONS[f])
                             and (f not in ("ORIGINAL_RECALLED", "CHANGE_MISSED") or pk["experiment"] == 2)
                             and (f != "CORRECT_DESPITE_ERROR" or pk["correct"])]}
    if CFG["compare"] and mine:
        out["judge_label"] = judge_labels(res).get(key)
    return out


def clean(body: dict) -> dict:
    """Form values to label values: empty strings become null, confidence a number."""
    lab = {f: body.get(f) for f in FIELDS}
    for f in ("skill_primary", "skill_secondary"):
        lab[f] = lab[f] or None
    lab["flags"] = sorted(set(lab["flags"] or []))
    lab["gold_ref"] = lab["gold_ref"] or "none"
    for f in ("evidence", "explanation", "notes"):
        lab[f] = str(lab[f] or "").strip()
    try:
        lab["confidence"] = float(lab["confidence"])
    except (TypeError, ValueError):
        pass
    if lab["location"] == "NONE":
        lab["skill_primary"] = lab["skill_secondary"] = None
    return lab


def save_label(body: dict) -> tuple[int, dict]:
    res = resolve(str(body.get("file", "")))
    if not res:
        return 404, {"error": "no such results file"}
    pk = packets(res).get(str(body.get("key", "")))
    if pk is None:
        return 404, {"error": "no such response in this file"}
    path = human_path(res)
    with _lock:
        rows = judge.read_labels(path)
        if body.get("delete"):
            write_jsonl(path, [r for r in rows if r.get("key") != pk["key"]])
            return 200, {"ok": True, "label": None}
        lab = {"key": pk["key"], "file": res.name, "condition": pk["condition"],
               "problem_id": pk["problem_id"], "correct": pk["correct"], **clean(body),
               "codebook_version": judge.codebook_version(), "annotator": CFG["annotator"],
               "labelled_at": dt.datetime.now().isoformat(timespec="seconds")}
        errs = judge.check_label(lab, pk, judge.codebook_version())
        if errs:
            return 422, {"errors": errs}
        rows = [r for r in rows if r.get("key") != pk["key"]] + [lab]
        write_jsonl(path, rows)
    out = {"ok": True, "label": lab}
    if CFG["compare"]:
        out["judge_label"] = judge_labels(res).get(pk["key"])
    return 200, out


def figure_bytes(res: Path, key: str) -> bytes | None:
    pk = packets(res).get(key)
    if not pk or not pk.get("figure"):
        return None
    path = (judge.ROOT / pk["figure"]).resolve()
    data_dir = (judge.ROOT / "data").resolve()
    if data_dir in path.parents and path.is_file():
        return path.read_bytes()
    return None


# --------------------------------------------------------------------------
# server
# --------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, code: int, body, ctype: str = "application/json; charset=utf-8"):
        if isinstance(body, (dict, list)) or body is None:
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self) -> bool:
        # refuse requests addressed to any other host name (DNS rebinding)
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if u.path == "/api/meta":
            return self._send(200, {"files": list_files(), "defs": codebook_defs(),
                                    "annotator": CFG["annotator"], "compare": CFG["compare"],
                                    "codebook_version": judge.codebook_version()})
        res = resolve(q.get("file", ""))
        if u.path in ("/api/file", "/api/item", "/api/figure") and not res:
            return self._send(404, {"error": "no such results file"})
        if u.path == "/api/file":
            return self._send(200, file_payload(res))
        if u.path == "/api/item":
            item = item_payload(res, q.get("key", ""))
            return self._send(200, item) if item else self._send(404, {"error": "no such response"})
        if u.path == "/api/figure":
            raw = figure_bytes(res, q.get("key", ""))
            if raw:
                return self._send(200, raw, sniff_mime(raw))
        self._send(404, {"error": "not found"})

    def do_POST(self):
        # JSON content type forces a CORS preflight, which this server never answers,
        # so other web pages cannot write labels.
        if (not self._host_ok() or urlparse(self.path).path != "/api/label"
                or not self.headers.get("Content-Type", "").startswith("application/json")):
            return self._send(403, {"error": "forbidden"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        except ValueError:
            return self._send(400, {"error": "bad JSON"})
        try:
            code, resp = save_label(body)
        except OSError as e:
            code, resp = 500, {"error": f"could not write the labels file: {e}"}
        self._send(code, resp)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--annotator", default="human", help="name stored in each label (default: human)")
    ap.add_argument("--compare", action="store_true",
                    help="after you save a label, show the judge's label for that response")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = ap.parse_args()
    CFG.update(annotator=args.annotator.strip() or "human", compare=args.compare)

    if not labelled_results():
        sys.exit(f"no judge labels in {judge.JUDGEMENTS}; nothing to annotate")
    print("loading responses ...")
    for res in labelled_results():
        packets(res)
    load_sample()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"annotating as '{CFG['annotator']}'{' (compare mode)' if CFG['compare'] else ''}\n"
          f"  labels -> {judge.JUDGEMENTS.relative_to(judge.ROOT)}/<results stem>.human.labels.jsonl\n"
          f"  {url}\n  Ctrl+C to stop")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


# --------------------------------------------------------------------------
# page
# --------------------------------------------------------------------------

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Error annotation</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
<style>
:root{--bg:#f6f5f2;--panel:#fff;--ink:#1c1c1e;--muted:#6e6e73;--line:#e2e0da;--soft:#efede8;
  --accent:#2f5bd3;--bad:#b4460f;--bad-bg:#fbeee6;--good:#1a7f43;--good-bg:#e8f5ec;
  --done:#2f5bd3;--done-bg:#e9eefc;--warn-bg:#fff6d8;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--panel:#1d1d20;--ink:#ebebef;--muted:#9b9ba4;
  --line:#2e2e33;--soft:#26262a;--accent:#8aa8ff;--bad:#f59e6b;--bad-bg:#3a2417;--good:#5fd38d;
  --good-bg:#16301f;--done:#8aa8ff;--done-bg:#1f2a4a;--warn-bg:#3a3215;color-scheme:dark}}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;display:grid;grid-template-columns:250px minmax(0,1fr);background:var(--bg);color:var(--ink);
  font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
button,input,select,textarea{font:inherit}
#side{border-right:1px solid var(--line);background:var(--panel);display:flex;flex-direction:column;height:100vh;min-height:0}
.side-head{padding:14px;border-bottom:1px solid var(--line);display:grid;gap:10px}
select{width:100%;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);font-size:13px}
.seg{display:flex;border:1px solid var(--line);border-radius:6px;overflow:hidden}
.seg button{flex:1;border:0;background:none;color:var(--muted);padding:5px 4px;font-size:12.5px;cursor:pointer}
.seg button+button{border-left:1px solid var(--line)}
.seg button.on{background:var(--soft);color:var(--ink);font-weight:600}
#progress{font-size:12.5px;color:var(--muted)}
#list{list-style:none;margin:0;padding:6px 0;overflow:auto;flex:1}
#list .grp{padding:9px 14px 2px;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
#list .item{padding:4px 14px 4px 22px;cursor:pointer;display:flex;align-items:center;gap:9px}
#list .item:hover{background:var(--soft)}
#list .item.sel{background:var(--done-bg);font-weight:600}
.dot{width:8px;height:8px;border-radius:50%;flex:none;background:var(--bad)}
.dot.done{background:var(--done)}.dot.ok{background:var(--good)}
.legend{padding:10px 14px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);display:flex;flex-wrap:wrap;gap:4px 12px}
.legend span{display:inline-flex;align-items:center;gap:5px}
#main{height:100vh;overflow:hidden;display:flex;flex-direction:column;min-width:0}
.head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:12px 20px;border-bottom:1px solid var(--line);background:var(--panel)}
.cond{font-size:17px;font-weight:650;margin-right:10px}
.pid{color:var(--muted);margin-right:8px}
.badge{font-size:12px;padding:2px 8px;border-radius:99px;background:var(--soft);color:var(--muted);white-space:nowrap;margin-right:4px}
.badge.bad{background:var(--bad-bg);color:var(--bad)}.badge.ok{background:var(--good-bg);color:var(--good)}.badge.done{background:var(--done-bg);color:var(--done)}
.nav{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:13px}
.btn{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:6px;padding:4px 10px;cursor:pointer}
.btn:disabled{opacity:.4;cursor:default}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}
.cols{flex:1;min-height:0;display:grid;grid-template-columns:minmax(260px,340px) minmax(0,1fr) minmax(300px,360px)}
.col{overflow:auto;padding:14px 16px 40px;min-width:0}
.col+.col{border-left:1px solid var(--line)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 13px;margin-bottom:12px}
.card h4{margin:0 0 6px;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);font-weight:600}
.nums>div{display:flex;justify-content:space-between;gap:12px}
.k{color:var(--muted);font-size:12.5px}
.v{font-variant-numeric:tabular-nums;font-weight:600}
.bad{color:var(--bad)}
.muted{color:var(--muted)}
.ptext{margin:6px 0;white-space:pre-wrap}
.card img{display:block;max-width:100%;background:#fff;border-radius:6px;padding:6px;margin-top:6px}
.gold dl{margin:0}
.gold dt{font-size:12px;color:var(--muted);margin-top:6px}
.gold dd{margin:0}
.fact{display:block;width:100%;text-align:left;border:1px solid transparent;background:none;color:inherit;border-radius:6px;padding:3px 6px;margin:1px 0;cursor:pointer;font-size:13px}
.fact:hover{border-color:var(--line);background:var(--soft)}
.fact.on{border-color:var(--accent);background:var(--done-bg)}
.fact code{font-size:11px;color:var(--muted);margin-right:4px}
.rtools{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px}
.rtools h2{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0;font-weight:600}
.raw{white-space:pre-wrap;word-break:break-word;font:12.5px/1.55 ui-monospace,Consolas,monospace;background:var(--panel);
  border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:0}
.sec{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:9px 13px;overflow-x:auto;margin-bottom:9px}
.sec h3{margin:0 0 5px;font:600 11.5px/1.4 ui-monospace,Consolas,monospace;letter-spacing:.06em;color:var(--muted)}
.sec p{margin:2px 0}
.stage1 summary{cursor:pointer;font-weight:600}
form label.f{display:block;font-weight:600;font-size:12.5px;margin:10px 0 4px}
form select,form input[type=number],form textarea{width:100%;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink)}
form textarea{resize:vertical}
form textarea:focus,form select:focus,form input:focus{outline:2px solid var(--accent);outline-offset:-1px}
.def{font-size:12px;color:var(--muted);margin-top:3px}
.flags label{display:flex;gap:7px;align-items:flex-start;font-size:12.5px;margin:3px 0;cursor:pointer}
.flags input{margin-top:3px}
.evrow{display:flex;justify-content:space-between;align-items:center;gap:6px;margin-top:4px;font-size:12px}
.conf{display:flex;gap:8px;align-items:center}
.conf input[type=range]{flex:1}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px;align-items:center}
#msg{font-size:12.5px;margin-top:8px}
#msg ul{margin:4px 0;padding-left:18px}
.okmsg{color:var(--good)}
.cmp table{width:100%;border-collapse:collapse;font-size:12.5px}
.cmp td{padding:3px 4px;border-top:1px solid var(--line);vertical-align:top}
.cmp td:first-child{color:var(--muted);white-space:nowrap}
.cmp .same{color:var(--good)}.cmp .diff{color:var(--bad)}
.banner{background:var(--warn-bg);border-radius:8px;padding:8px 12px;margin-bottom:12px;font-size:12.5px}
.empty{color:var(--muted);padding:40px 0;text-align:center}
@media (max-width:1250px){.cols{grid-template-columns:minmax(0,1fr) minmax(300px,340px)}.c1{grid-column:1;grid-row:1}
  .c2{grid-column:1;grid-row:2}.c3{grid-column:2;grid-row:1/3}.col+.col{border-left:0}.cols{overflow:auto;display:grid}
  .col{overflow:visible}.c3{position:sticky;top:0;max-height:100%;overflow:auto;border-left:1px solid var(--line)}}
@media (max-width:760px){body{grid-template-columns:1fr}#side{height:auto;max-height:40vh}#main{height:auto;overflow:visible}
  .cols{display:block}.c3{position:static;border-left:0}}
</style>
</head>
<body>
<aside id="side">
  <div class="side-head">
    <select id="file" aria-label="Results file"></select>
    <div class="seg" id="scope">
      <button data-s="sample" title="Codebook section 6 agreement sample">Sample</button>
      <button data-s="paper" title="Incorrect S, plus incorrect A where S is right">Paper set</button>
      <button data-s="all">All</button>
    </div>
    <div class="seg" id="filter">
      <button data-f="todo">To do</button><button data-f="done">Done</button><button data-f="any">Both</button>
    </div>
    <div id="progress"></div>
  </div>
  <ul id="list"></ul>
  <div class="legend">
    <span><i class="dot"></i>to label (incorrect)</span><span><i class="dot ok"></i>to label (correct)</span>
    <span><i class="dot done"></i>labelled</span>
  </div>
</aside>
<main id="main"><p class="empty">Loading…</p></main>
<script>
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c =>
  ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const fmt = x => typeof x === 'number' ? String(+x.toPrecision(6)) : String(x);
const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
const COND = {simulation: 'S (simulation)', algebraic: 'A (algebraic)', state_only: 'S1 (state only)', answer_from_state: 'S2 (answer from state)'};
const LOC_ORDER = ['NONE', 'SCENE.figure', 'SCENE.text', 'REGIME', 'EVOLUTION', 'DERIVATION', 'ANSWER', 'INCOMPLETE'];
const SKILLS = ['VP', 'SP.geom', 'SP.dir', 'AI', 'SL', 'LD', 'CR', 'PD', 'AR', 'LR', 'CA'];

let META = null, data = null, view = [], cur = -1, item = null;
let scope = 'sample', filter = 'todo', showFormatted = false, dirty = false;

function typeset(el) {
  if (!window.renderMathInElement) return;
  renderMathInElement(el, {delimiters: [{left: '$$', right: '$$', display: true}, {left: '\\[', right: '\\]', display: true},
    {left: '\\(', right: '\\)', display: false}, {left: '$', right: '$', display: false}],
    throwOnError: false, ignoredTags: ['pre', 'textarea', 'script', 'style', 'option', 'select']});
}

function renderResponse(raw) {
  if (!showFormatted) return `<pre class="raw" id="resp">${esc(raw)}</pre>`;
  const secs = []; let s = {name: null, lines: []};
  for (const line of String(raw || '').split('\n')) {
    const m = line.match(/^\s*#{2,4}\s*([A-Z][A-Z0-9_]*)\s*$/);
    if (m) { if (s.name || s.lines.some(l => l.trim())) secs.push(s); s = {name: m[1], lines: []}; } else s.lines.push(line);
  }
  if (s.name || s.lines.some(l => l.trim())) secs.push(s);
  return '<div id="resp">' + secs.map(s => `<section class="sec">${s.name ? `<h3>${esc(s.name)}</h3>` : ''}${
    s.lines.filter(l => l.trim()).map(l => `<p>${esc(l)}</p>`).join('')}</section>`).join('') + '</div>';
}

// ---------- left column: problem, answer, gold ----------
function answerCard(p) {
  let rows = `<div><span class="k">Ground truth</span><span class="v">${esc(fmt(p.ground_truth))}</span></div>`;
  if (p.condition !== 'state_only') {
    const pred = p.predicted == null ? '<span class="muted">no number parsed</span>' : esc(fmt(p.predicted));
    rows += `<div><span class="k">Predicted</span><span class="v${p.correct === false ? ' bad' : ''}">${pred}</span></div>`;
  }
  if (p.experiment === 2) rows += `<div><span class="k">Matches the original's answer</span><span class="v">${p.matches_original === true ? 'yes' : p.matches_original === false ? 'no' : '—'}</span></div>`;
  if (p.violations && p.violations.length) rows += `<div class="k" style="margin-top:6px">Format violations: ${esc(p.violations.join('; '))}</div>`;
  return `<div class="card nums"><h4>Answer</h4>${rows}</div>`;
}

function goldCard(p) {
  const g = p.gold || {};
  const list = (name, title) => (g[name] && g[name].length) ? `<dt>${title}</dt><dd>${g[name].map((x, i) =>
    `<button type="button" class="fact" data-ref="${name}[${i}]" title="Set gold reference to ${name}[${i}]"><code>${name}[${i}]</code>${esc(x)}</button>`).join('')}</dd>` : '';
  const plain = (name, title) => g[name] ? `<dt>${title}</dt><dd>${esc(Array.isArray(g[name]) ? g[name].join(' | ') : g[name])}</dd>` : '';
  return `<div class="card gold"><h4>Gold facts <span class="muted" style="text-transform:none;letter-spacing:0">(click one to cite it)</span></h4><dl>
    ${plain('target', 'Target')}${list('scene', 'Scene')}${list('evolution', 'Evolution')}
    ${list('changed_from_original', 'Changed from the original')}${plain('unchanged_from_original', 'Unchanged from the original')}${plain('notes', 'Notes')}</dl></div>`;
}

function problemCard(p) {
  return `<div class="card"><h4>Problem${p.experiment === 2 ? ' (variant)' : ''}</h4><div class="ptext">${esc(p.problem_text)}</div>
    ${p.figure ? `<img src="/api/figure?file=${encodeURIComponent(data.name)}&key=${encodeURIComponent(p.key)}" alt="Figure for problem ${esc(p.problem_id)}">` : ''}</div>`;
}

// ---------- right column: the label form ----------
function opt(v, label, sel, title) {
  return `<option value="${esc(v)}"${v === sel ? ' selected' : ''}${title ? ` title="${esc(title)}"` : ''}>${esc(label)}</option>`;
}

function formHtml(p) {
  const L = p.label || {}, D = META.defs;
  const locs = LOC_ORDER.filter(l => p.allowed_locations.includes(l));
  const loc = L.location || '';
  const facts = [];
  for (const n of ['scene', 'evolution', 'changed_from_original']) (p.gold[n] || []).forEach((_, i) => facts.push(`${n}[${i}]`));
  const conf = L.confidence ?? 0.8;
  return `<form id="form" autocomplete="off">
    <div class="card" style="margin-bottom:0">
    <h4>Your label <span class="muted" style="text-transform:none;letter-spacing:0">· codebook v${esc(META.codebook_version)} · ${esc(META.annotator)}</span></h4>
    <div class="k">Runner's grade: <b class="${p.correct ? '' : 'bad'}">${p.correct ? 'correct' : 'incorrect'}</b>${p.correct ? ' — an error here needs CORRECT_DESPITE_ERROR' : ''}</div>

    <label class="f" for="location">Location of the first error the answer depends on</label>
    <select id="location" name="location"><option value="">—</option>${locs.map(l => opt(l, l, loc, D.locations[l])).join('')}</select>
    <div class="def" id="locdef"></div>

    <label class="f" for="skill_primary">Primary skill</label>
    <select id="skill_primary" name="skill_primary"><option value="">— none —</option>${SKILLS.map(s => opt(s, s, L.skill_primary || '', D.skills[s])).join('')}</select>
    <div class="def" id="skdef"></div>

    <label class="f" for="skill_secondary">Secondary skill <span class="muted">(optional)</span></label>
    <select id="skill_secondary" name="skill_secondary"><option value="">— none —</option>${SKILLS.map(s => opt(s, s, L.skill_secondary || '', D.skills[s])).join('')}</select>

    <label class="f">Flags</label>
    <div class="flags">${p.allowed_flags.map(f => `<label title="${esc(D.flags[f] || '')}"><input type="checkbox" name="flags" value="${f}"${(L.flags || []).includes(f) ? ' checked' : ''}><span>${f}</span></label>`).join('')}</div>

    <label class="f" for="gold_ref">Gold fact violated</label>
    <select id="gold_ref" name="gold_ref">${opt('none', 'none', L.gold_ref || 'none')}${facts.map(f => opt(f, f, L.gold_ref)).join('')}</select>

    <label class="f" for="evidence">Evidence <span class="muted">(verbatim quote from the response)</span></label>
    <textarea id="evidence" name="evidence" rows="3">${esc(L.evidence || '')}</textarea>
    <div class="evrow"><button type="button" class="btn" id="usesel" title="Select text in the response, then click">Use selected text</button><span id="evstat" class="muted"></span></div>

    <label class="f" for="explanation">Explanation <span class="muted">(what went wrong, one or two sentences)</span></label>
    <textarea id="explanation" name="explanation" rows="4">${esc(L.explanation || '')}</textarea>

    <label class="f" for="confidence">Confidence</label>
    <div class="conf"><input type="range" id="confr" min="0" max="1" step="0.05" value="${conf}"><input type="number" id="confidence" name="confidence" min="0" max="1" step="0.05" value="${conf}" style="width:80px"></div>

    <label class="f" for="notes">Notes <span class="muted">(optional: misfits, doubts)</span></label>
    <textarea id="notes" name="notes" rows="2">${esc(L.notes || '')}</textarea>

    <div class="actions"><button type="submit" class="btn primary">Save</button><button type="button" class="btn" id="savenext">Save &amp; next</button>
      ${p.label ? '<button type="button" class="btn" id="del">Delete label</button>' : ''}</div>
    <div class="muted" style="font-size:12px;margin-top:6px">Ctrl+S save · Ctrl+Enter save &amp; next</div>
    <div id="msg">${p.label ? `<span class="okmsg">Saved ${esc(p.label.labelled_at || '')}</span>` : ''}</div>
    </div></form><div id="cmp">${compareCard(p.label, p.judge_label)}</div>`;
}

function compareCard(mine, theirs) {
  if (!META.compare || !mine) return '';
  if (!theirs) return '<div class="card cmp"><h4>Judge</h4><span class="muted">No judge label for this response.</span></div>';
  const row = (name, a, b) => { const same = JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
    return `<tr><td>${name}</td><td class="${same ? 'same' : 'diff'}">${esc(Array.isArray(b) ? b.join(', ') || '—' : b ?? '—')}</td></tr>`; };
  return `<div class="card cmp" style="margin-top:12px"><h4>Judge's label (green = same as yours)</h4><table>
    ${row('location', mine.location, theirs.location)}${row('primary', mine.skill_primary, theirs.skill_primary)}
    ${row('secondary', mine.skill_secondary, theirs.skill_secondary)}${row('flags', mine.flags, theirs.flags)}
    ${row('gold ref', mine.gold_ref, theirs.gold_ref)}<tr><td>evidence</td><td>${esc(theirs.evidence)}</td></tr>
    <tr><td>explanation</td><td>${esc(theirs.explanation)}</td></tr>${theirs.notes ? `<tr><td>notes</td><td>${esc(theirs.notes)}</td></tr>` : ''}</table></div>`;
}

function readForm() {
  const f = $('#form');
  return {location: f.location.value, skill_primary: f.skill_primary.value, skill_secondary: f.skill_secondary.value,
    flags: [...f.querySelectorAll('input[name=flags]:checked')].map(x => x.value), gold_ref: f.gold_ref.value,
    evidence: f.evidence.value, explanation: f.explanation.value, confidence: f.confidence.value, notes: f.notes.value};
}

function syncForm() {
  const f = $('#form'), D = META.defs, loc = f.location.value;
  $('#locdef').textContent = loc ? (D.locations[loc] || '') : 'Rule 1: the earliest error the final answer depends on. NONE if there is none.';
  const noSkill = loc === 'NONE';
  f.skill_primary.disabled = noSkill; f.skill_secondary.disabled = noSkill;
  if (noSkill) { f.skill_primary.value = ''; f.skill_secondary.value = ''; }
  $('#skdef').textContent = f.skill_primary.value ? (D.skills[f.skill_primary.value] || '') : (loc === 'INCOMPLETE' ? 'INCOMPLETE takes no skill unless an earlier error is visible (rule 8).' : '');
  const ev = f.evidence.value.trim(), st = $('#evstat');
  if (!ev) { st.textContent = (loc === 'NONE' || loc === 'INCOMPLETE') ? 'not needed' : 'needed'; st.className = 'muted'; }
  else if (norm(item.response).includes(norm(ev))) { st.textContent = '✓ found verbatim'; st.className = 'okmsg'; }
  else { st.textContent = '✗ not verbatim' + (showFormatted ? ' (select in raw view)' : ''); st.className = 'bad'; }
  document.querySelectorAll('.fact').forEach(b => b.classList.toggle('on', b.dataset.ref === f.gold_ref.value));
}

async function saveLabel(next) {
  const body = {file: data.name, key: item.key, ...readForm()};
  const msg = $('#msg');
  msg.innerHTML = '<span class="muted">Saving…</span>';
  try {
    const res = await fetch('/api/label', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    const out = await res.json();
    if (res.status === 422) { msg.innerHTML = `<span class="bad">Not saved; fix these first:</span><ul class="bad">${out.errors.map(e => `<li>${esc(e)}</li>`).join('')}</ul>`; return false; }
    if (!res.ok) throw new Error(out.error || 'HTTP ' + res.status);
    item.label = out.label; item.judge_label = out.judge_label; dirty = false;
    const it = data.items.find(x => x.key === item.key); it.done = true;
    msg.innerHTML = `<span class="okmsg">Saved ${esc(out.label.labelled_at)}</span>`;
    $('#cmp').innerHTML = compareCard(item.label, item.judge_label);
    refreshDots();
    if (next) go(cur + 1, true);
    return true;
  } catch (e) { msg.innerHTML = `<span class="bad">Not saved: ${esc(e.message)}</span>`; return false; }
}

async function deleteLabel() {
  if (!confirm('Delete your label for this response?')) return;
  const res = await fetch('/api/label', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({file: data.name, key: item.key, delete: true})});
  if (!res.ok) { $('#msg').innerHTML = '<span class="bad">Not deleted.</span>'; return; }
  data.items.find(x => x.key === item.key).done = false; dirty = false;
  refreshDots(); show(cur, true);
}

// ---------- navigation ----------
async function show(k, force) {
  if (!force && dirty && !confirm('Discard unsaved changes to this label?')) return;
  dirty = false; cur = k;
  document.querySelectorAll('#list .item').forEach(li => li.classList.toggle('sel', +li.dataset.k === k));
  const main = $('#main');
  if (k < 0 || k >= view.length) { item = null; main.innerHTML = '<p class="empty">Nothing matches this filter.</p>'; return; }
  const v = view[k];
  const res = await fetch(`/api/item?file=${encodeURIComponent(data.name)}&key=${encodeURIComponent(v.key)}`);
  item = await res.json();
  if (!res.ok) { main.innerHTML = `<p class="empty">${esc(item.error)}</p>`; return; }
  const p = item;
  const grade = p.condition === 'state_only' ? '' : `<span class="badge ${p.correct ? 'ok' : 'bad'}">${p.correct ? 'correct' : 'incorrect'}</span>`;
  main.innerHTML = `<header class="head">
      <div><span class="cond">${esc(COND[p.condition] || p.condition)}</span><span class="pid">Problem ${esc(p.problem_id)}</span>
        <span class="badge">${esc(p.set)}</span><span class="badge">Exp ${p.experiment}</span>${grade}${p.label ? '<span class="badge done">labelled</span>' : ''}</div>
      <div class="nav"><button class="btn" id="prev" ${k <= 0 ? 'disabled' : ''}>← Prev</button><span>${k + 1} / ${view.length}</span><button class="btn" id="next" ${k >= view.length - 1 ? 'disabled' : ''}>Next →</button></div>
    </header>
    <div class="cols">
      <div class="col c1">${answerCard(p)}${problemCard(p)}${goldCard(p)}</div>
      <div class="col c2"><div class="rtools"><h2>Response</h2><button class="btn" id="fmt">${showFormatted ? 'Show raw text' : 'Show formatted'}</button></div>
        ${p.stage1_state != null ? `<details class="card stage1"><summary>Stage-1 state this call was given (S1)</summary><pre class="raw" style="margin-top:8px">${esc(p.stage1_state)}</pre></details>` : ''}
        ${renderResponse(p.response)}</div>
      <div class="col c3">${formHtml(p)}</div>
    </div>`;
  if (showFormatted) typeset(main.querySelector('.c2'));
  typeset(main.querySelector('.c1'));
  $('#prev').onclick = () => go(cur - 1);
  $('#next').onclick = () => go(cur + 1);
  $('#fmt').onclick = () => { showFormatted = !showFormatted; const keep = dirty ? readForm() : null; show(cur, true).then(() => keep && restore(keep)); };
  wireForm();
  $('#list .sel')?.scrollIntoView({block: 'nearest'});
}

function restore(vals) {
  const f = $('#form');
  for (const [k, v] of Object.entries(vals)) {
    if (k === 'flags') f.querySelectorAll('input[name=flags]').forEach(x => x.checked = v.includes(x.value));
    else if (f[k]) f[k].value = v;
  }
  $('#confr').value = f.confidence.value; dirty = true; syncForm();
}

function wireForm() {
  const f = $('#form');
  f.addEventListener('input', () => { dirty = true; syncForm(); });
  f.addEventListener('change', () => { dirty = true; syncForm(); });
  f.onsubmit = e => { e.preventDefault(); saveLabel(false); };
  $('#savenext').onclick = () => saveLabel(true);
  $('#del')?.addEventListener('click', deleteLabel);
  $('#confr').oninput = () => { f.confidence.value = $('#confr').value; dirty = true; };
  f.confidence.oninput = () => { $('#confr').value = f.confidence.value; };
  $('#usesel').onclick = () => {
    const sel = window.getSelection(), resp = $('#resp');
    if (!sel || sel.isCollapsed || !resp.contains(sel.anchorNode)) { $('#evstat').textContent = 'select text in the response first'; $('#evstat').className = 'bad'; return; }
    f.evidence.value = sel.toString().trim(); dirty = true; syncForm();
  };
  document.querySelectorAll('.fact').forEach(b => b.onclick = () => { f.gold_ref.value = b.dataset.ref; dirty = true; syncForm(); });
  syncForm();
}

function go(k, force) { if (k >= 0 && k < view.length) show(k, force); else if (k >= view.length) $('#msg') && ($('#msg').innerHTML += '<div class="muted">End of the list.</div>'); }

// ---------- sidebar ----------
const inScope = it => scope === 'all' ? true : it[scope];
const FILT = {todo: it => !it.done, done: it => it.done, any: () => true};

function progress() {
  const s = data.items.filter(inScope), n = s.filter(x => x.done).length;
  $('#progress').textContent = `${n} of ${s.length} labelled (${{sample: 'agreement sample', paper: 'paper set', all: 'all responses'}[scope]})`;
}

function refreshDots() {
  document.querySelectorAll('#list .item').forEach(li => {
    const it = view[+li.dataset.k]; li.querySelector('.dot').className = 'dot ' + (it.done ? 'done' : it.correct ? 'ok' : '');
  });
  progress();
}

function renderList() {
  let html = '', pid = null;
  view.forEach((r, k) => {
    if (r.problem_id !== pid) { pid = r.problem_id; html += `<li class="grp">Problem ${esc(pid)}</li>`; }
    html += `<li class="item" data-k="${k}"><span class="dot ${r.done ? 'done' : r.correct ? 'ok' : ''}"></span>${esc(COND[r.condition] || r.condition)}</li>`;
  });
  $('#list').innerHTML = html || '<li class="grp">Nothing here</li>';
  $('#list').querySelectorAll('.item').forEach(li => li.onclick = () => show(+li.dataset.k));
  progress();
}

async function rebuild() {
  if (dirty && !confirm('Discard unsaved changes to this label?')) return false;
  dirty = false;
  document.querySelectorAll('#scope button').forEach(b => b.classList.toggle('on', b.dataset.s === scope));
  document.querySelectorAll('#filter button').forEach(b => b.classList.toggle('on', b.dataset.f === filter));
  view = data.items.filter(it => inScope(it) && FILT[filter](it));
  renderList();
  await show(view.length ? 0 : -1, true);
  return true;
}

async function loadFile(name) {
  const res = await fetch('/api/file?file=' + encodeURIComponent(name));
  const d = await res.json();
  if (!res.ok) { $('#main').innerHTML = `<p class="empty">${esc(d.error)}</p>`; return; }
  data = d;
  const order = {simulation: 0, algebraic: 1, answer_from_state: 2, state_only: 3};
  data.items.sort((a, b) => String(a.problem_id).localeCompare(String(b.problem_id), undefined, {numeric: true}) || order[a.condition] - order[b.condition]);
  history.replaceState(null, '', '?file=' + encodeURIComponent(name));
  await rebuild();
}

async function init() {
  META = await (await fetch('/api/meta')).json();
  const sel = $('#file');
  sel.innerHTML = META.files.map(f => `<option value="${esc(f.name)}">${esc(f.model)} — sample ${f.sample[1]}/${f.sample[0]}</option>`).join('');
  const want = new URLSearchParams(location.search).get('file');
  sel.value = (META.files.find(f => f.name === want) || META.files[0]).name;
  let prev = sel.value;
  sel.onchange = async () => { if (dirty && !confirm('Discard unsaved changes to this label?')) { sel.value = prev; return; } dirty = false; prev = sel.value; await loadFile(sel.value); };
  document.querySelectorAll('#scope button').forEach(b => b.onclick = async () => { const old = scope; scope = b.dataset.s; if (!await rebuild()) scope = old; });
  document.querySelectorAll('#filter button').forEach(b => b.onclick = async () => { const old = filter; filter = b.dataset.f; if (!await rebuild()) filter = old; });
  await loadFile(sel.value);
}

document.addEventListener('keydown', e => {
  if (!item) return;
  if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); saveLabel(false); return; }
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); saveLabel(true); return; }
  if (e.target.closest('textarea, select, input')) return;
  if (e.key === 'ArrowRight' || e.key === 'j') go(cur + 1);
  if (e.key === 'ArrowLeft' || e.key === 'k') go(cur - 1);
});
window.addEventListener('beforeunload', e => { if (dirty) e.preventDefault(); });
document.addEventListener('DOMContentLoaded', init);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.exit(main())
