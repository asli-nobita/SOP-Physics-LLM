#!/usr/bin/env python3
"""
Local viewer for pilot results: read responses with LaTeX rendered, next to the
problem's text and figure, and annotate why each incorrect one is wrong.

  python eval/review.py                                        # pick a file in the browser
  python eval/review.py pilot_ollama_gemma4_20260913_163314.json
  python eval/review.py --port 9000 --no-browser

Serves http://127.0.0.1:8765 (loopback only; Ctrl+C to stop). The note typed for
a record is saved into that record's "error_reason" key in the results file
itself, so annotations live with the data and survive re-opening the viewer.
LaTeX is typeset with KaTeX from a CDN; offline, responses show as plain text.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_pilot import PROBLEMS, RESULTS, load_problem, sniff_mime  # noqa: E402

NOTE_KEY = "error_reason"
_write_lock = threading.Lock()
_problem_cache: dict = {}


# --------------------------------------------------------------------------
# results files
# --------------------------------------------------------------------------

def read_records(path: Path) -> tuple[list, bool, dict]:
    """Tolerant JSON-lines reader. Returns (records, pretty, info).

    Hand edits can split a record across lines; such a record is rejoined with
    the stray line break removed and reported in info["rejoined"]. Files of
    pretty-printed objects (one after another) are read too, and pretty=True
    tells write_records() to keep that layout. A record that still will not
    parse is reported in info["skipped"] -- saving is refused while any exist,
    since writing the file back would drop them.
    """
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    pretty = next((ln.strip() == "{" for ln in lines if ln.strip()), False)
    records, skipped, rejoined = [], [], []
    buf, start = "", 0
    for n, line in enumerate(lines, 1):
        if not buf:
            if not line.strip():
                continue
            start = n
        elif line.startswith('{"'):
            # a fresh JSON-lines record while the previous one is still open:
            # the previous one is broken beyond rejoining
            skipped.append(f"lines {start}-{n - 1}")
            buf, start = "", n
        buf += line
        try:
            records.append(json.loads(buf))
        except json.JSONDecodeError:
            continue
        if n > start and not pretty:
            rejoined.append(start)
        buf = ""
    if buf:
        skipped.append(f"lines {start}-{len(lines)}")
    return records, pretty, {"skipped": skipped, "rejoined": rejoined}


def write_records(path: Path, records: list, pretty: bool) -> None:
    text = "\n".join(json.dumps(r, ensure_ascii=False, indent=4 if pretty else None)
                     for r in records) + "\n"
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".review_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def result_files() -> list:
    files = [p for p in RESULTS.iterdir()
             if p.is_file() and p.suffix in (".json", ".jsonl")]
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)


def resolve(name: str) -> Path | None:
    """Only files directly inside eval/results/ are reachable."""
    return next((p for p in result_files() if p.name == name), None)


def problem_info(pid: str) -> dict:
    if pid not in _problem_cache:
        try:
            p = load_problem(pid)
            _problem_cache[pid] = {"text": p.text, "unit": p.unit, "has_image": bool(p.image)}
        except Exception as e:  # missing folder, bad data.json, ...
            _problem_cache[pid] = {"error": f"could not load: {e}"}
    return _problem_cache[pid]


def list_files() -> list:
    out = []
    for p in result_files():
        recs, _, _ = read_records(p)
        wrong = [r for r in recs if r.get("correct") is False]
        out.append({"name": p.name, "records": len(recs), "wrong": len(wrong),
                    "noted": sum(1 for r in wrong if r.get(NOTE_KEY))})
    return out


def file_payload(path: Path) -> dict:
    recs, _, info = read_records(path)
    pids = sorted({str(r["problem_id"]) for r in recs if r.get("problem_id") is not None})
    return {"name": path.name, "records": recs,
            "problems": {pid: problem_info(pid) for pid in pids}, **info}


def save_note(body: dict) -> tuple[int, dict]:
    path = resolve(str(body.get("file", "")))
    if not path:
        return 404, {"error": "no such results file"}
    with _write_lock:
        records, pretty, info = read_records(path)
        if info["skipped"]:
            return 409, {"error": f"{', '.join(info['skipped'])} of the file could not be "
                                  "parsed; fix them first, or saving would drop them"}
        i = body.get("i")
        if not isinstance(i, int) or not 0 <= i < len(records):
            return 409, {"error": "the file changed on disk; reload the page"}
        rec = records[i]
        if (rec.get("condition") != body.get("condition")
                or str(rec.get("problem_id")) != str(body.get("problem_id"))):
            return 409, {"error": "the file changed on disk; reload the page"}
        note = str(body.get("note") or "").strip()
        if note:
            rec[NOTE_KEY] = note
        else:
            rec.pop(NOTE_KEY, None)
        write_records(path, records, pretty)
    return 200, {"ok": True}


# --------------------------------------------------------------------------
# server
# --------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, code: int, body, ctype: str = "application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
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
        if u.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if u.path == "/api/files":
            return self._send(200, list_files())
        if u.path == "/api/file":
            path = resolve(parse_qs(u.query).get("name", [""])[0])
            if not path:
                return self._send(404, {"error": "no such results file"})
            return self._send(200, file_payload(path))
        if u.path.startswith("/img/"):
            pid = u.path[len("/img/"):]
            img = PROBLEMS / pid / "img_question.png"
            if pid.isdigit() and img.is_file():
                raw = img.read_bytes()
                return self._send(200, raw, sniff_mime(raw))
        self._send(404, {"error": "not found"})

    def do_POST(self):
        # JSON content type forces a CORS preflight, which this server never
        # answers, so other web pages cannot write notes into your files.
        if (not self._host_ok() or urlparse(self.path).path != "/api/note"
                or not self.headers.get("Content-Type", "").startswith("application/json")):
            return self._send(403, {"error": "forbidden"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        except ValueError:
            return self._send(400, {"error": "bad JSON"})
        try:
            code, resp = save_note(body)
        except OSError as e:
            code, resp = 500, {"error": f"could not write the file: {e}"}
        self._send(code, resp)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="results file to open first (a name in eval/results/)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = ap.parse_args()

    name = Path(args.file).name if args.file else ""
    if name and not resolve(name):
        sys.exit(f"not a results file in {RESULTS}: {args.file}")

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/" + (f"?file={quote(name)}" if name else "")
    print(f"reviewing {RESULTS}\n  {url}\n  Ctrl+C to stop")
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
<title>Pilot review</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
<style>
:root{--bg:#f6f5f2;--panel:#fff;--ink:#1c1c1e;--muted:#6e6e73;--line:#e2e0da;--soft:#efede8;
  --accent:#2f5bd3;--bad:#b4460f;--bad-bg:#fbeee6;--good:#1a7f43;--good-bg:#e8f5ec;
  --noted:#2f5bd3;--noted-bg:#e9eefc;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--panel:#1d1d20;--ink:#ebebef;--muted:#9b9ba4;
  --line:#2e2e33;--soft:#26262a;--accent:#8aa8ff;--bad:#f59e6b;--bad-bg:#3a2417;--good:#5fd38d;
  --good-bg:#16301f;--noted:#8aa8ff;--noted-bg:#1f2a4a;color-scheme:dark}}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;display:grid;grid-template-columns:270px minmax(0,1fr);background:var(--bg);color:var(--ink);
  font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
button{font:inherit}
#side{border-right:1px solid var(--line);background:var(--panel);display:flex;flex-direction:column;height:100vh;min-height:0}
.side-head{padding:14px;border-bottom:1px solid var(--line);display:grid;gap:10px}
select{width:100%;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);font:inherit;font-size:12.5px}
.seg{display:flex;border:1px solid var(--line);border-radius:6px;overflow:hidden}
.seg button{flex:1;border:0;background:none;color:var(--muted);padding:5px 4px;font-size:12.5px;cursor:pointer}
.seg button+button{border-left:1px solid var(--line)}
.seg button.on{background:var(--soft);color:var(--ink);font-weight:600}
#progress{font-size:12.5px;color:var(--muted)}
#list{list-style:none;margin:0;padding:6px 0;overflow:auto;flex:1}
#list .grp{padding:10px 14px 3px;font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
#list .item{padding:5px 14px 5px 22px;cursor:pointer;display:flex;align-items:center;gap:9px}
#list .item:hover{background:var(--soft)}
#list .item.sel{background:var(--noted-bg);font-weight:600}
.dot{width:8px;height:8px;border-radius:50%;flex:none;background:var(--line)}
.dot.wrong,.dot.err{background:var(--bad)}.dot.noted{background:var(--noted)}.dot.ok{background:var(--good)}
.legend{padding:10px 14px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);display:flex;flex-wrap:wrap;gap:4px 12px}
.legend span{display:inline-flex;align-items:center;gap:5px}
#main{height:100vh;overflow:auto;padding:18px 24px 40px}
.head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}
.cond{font-size:18px;font-weight:650;margin-right:10px}
.pid{color:var(--muted);margin-right:10px}
.badge{font-size:12px;padding:2px 8px;border-radius:99px;background:var(--soft);color:var(--muted);white-space:nowrap}
.badge.wrong,.badge.noted,.badge.err{background:var(--bad-bg);color:var(--bad)}.badge.ok{background:var(--good-bg);color:var(--good)}
.nav{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:13px}
.nav button,.rtools button{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:6px;padding:4px 10px;cursor:pointer}
.nav button:disabled{opacity:.4;cursor:default}
.cols{display:grid;grid-template-columns:minmax(280px,400px) minmax(0,1fr);gap:20px;align-items:start}
.left{position:sticky;top:0;display:grid;gap:12px;max-height:calc(100vh - 90px);overflow:auto}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.nums{display:grid;gap:6px}
.nums>div{display:flex;justify-content:space-between;gap:12px}
.k{color:var(--muted);font-size:12.5px}
.v{font-variant-numeric:tabular-nums;font-weight:600}
.v.bad,.bad{color:var(--bad)}
.hint{margin:4px 0 0;font-size:12.5px;color:var(--muted)}
.note label{display:block;font-weight:600;margin-bottom:6px}
textarea{width:100%;resize:vertical;border:1px solid var(--line);border-radius:6px;padding:8px;background:var(--bg);color:var(--ink);font:inherit}
textarea:focus{outline:2px solid var(--accent);outline-offset:-1px}
.notefoot{display:flex;justify-content:space-between;gap:8px;margin-top:6px;font-size:12px}
.muted{color:var(--muted)}
.problem summary,.stage1 summary{cursor:pointer;font-weight:600}
.ptext{margin:8px 0}
.problem img{display:block;max-width:100%;background:#fff;border-radius:6px;padding:6px;margin-top:6px}
.rtools{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.rtools h2{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0;font-weight:600}
.stage1{margin-bottom:12px}
.stage1 .resp{margin-top:10px}
.resp{display:grid;gap:10px}
.sec{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 14px;overflow-x:auto}
.stage1 .sec{background:var(--bg)}
.sec h3{margin:0 0 6px;font:600 11.5px/1.4 ui-monospace,Consolas,monospace;letter-spacing:.06em;color:var(--muted)}
.sec-answer{border-color:var(--accent)}
.sec p{margin:3px 0}
.sec ul{margin:3px 0;padding-left:18px}
.sec dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:2px 14px;margin:3px 0}
.sec dt{font:12.5px/1.7 ui-monospace,Consolas,monospace;color:var(--muted)}
.sec dd{margin:0}
.raw{white-space:pre-wrap;word-break:break-word;font:12.5px/1.5 ui-monospace,Consolas,monospace;background:var(--panel);
  border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:0}
.viol{margin:6px 0 0;padding-left:18px;font-size:13px}
.banner{background:var(--noted-bg);border-radius:8px;padding:8px 12px;margin-bottom:12px;font-size:13px}
.banner.err{background:var(--bad-bg);color:var(--bad)}
.errbox{color:var(--bad);white-space:pre-wrap}
.empty{color:var(--muted);padding:40px 0;text-align:center}
@media (max-width:1000px){.cols{grid-template-columns:1fr}.left{position:static;max-height:none}}
@media (max-width:640px){body{grid-template-columns:1fr}#side{height:auto;max-height:45vh}#main{height:auto;overflow:visible}}
</style>
</head>
<body>
<aside id="side">
  <div class="side-head">
    <select id="file" aria-label="Results file"></select>
    <div class="seg" id="filter">
      <button data-f="needs" title="Incorrect and not yet annotated">To annotate</button>
      <button data-f="wrong">Incorrect</button>
      <button data-f="all">All</button>
    </div>
    <div id="progress"></div>
  </div>
  <ul id="list"></ul>
  <div class="legend">
    <span><i class="dot wrong"></i>incorrect</span><span><i class="dot noted"></i>annotated</span>
    <span><i class="dot ok"></i>correct</span><span><i class="dot"></i>not graded</span>
  </div>
</aside>
<main id="main"><p class="empty">Loading…</p></main>
<script>
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c =>
  ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const fmt = x => typeof x === 'number' ? String(+x.toPrecision(6)) : String(x);

let data = null, view = [], cur = -1, filter = 'needs', showRaw = false;
let editing = null, saveTimer = null, saving = Promise.resolve();

const state = r => r.error ? 'err' : r.correct === true ? 'ok'
  : r.correct === false ? (r.error_reason ? 'noted' : 'wrong') : 'na';
const LABEL = {ok: 'correct', wrong: 'incorrect', noted: 'incorrect · annotated', na: 'not graded', err: 'call failed'};
const FILTERS = {needs: r => state(r) === 'wrong', wrong: r => r.correct === false, all: () => true};

function typeset(el) {
  if (!window.renderMathInElement) return;
  renderMathInElement(el, {
    delimiters: [
      {left: '$$', right: '$$', display: true}, {left: '\\[', right: '\\]', display: true},
      {left: '\\(', right: '\\)', display: false}, {left: '$', right: '$', display: false}],
    throwOnError: false, ignoredTags: ['pre', 'textarea', 'script', 'style', 'option']});
}

// Same section / key-value grammar as parse_response() in run_pilot.py.
const SEC = /^\s*#{2,4}\s*([A-Z][A-Z0-9_]*)\s*$/, KV = /^\s*([A-Za-z_][A-Za-z0-9_.]*)\s*:\s*(.*)$/;

function renderResponse(raw) {
  const secs = [];
  let s = {name: null, lines: []};
  const push = () => { if (s.name || s.lines.some(l => l.trim())) secs.push(s); };
  for (const line of String(raw || '').split('\n')) {
    const m = line.match(SEC);
    if (m) { push(); s = {name: m[1], lines: []}; } else s.lines.push(line);
  }
  push();
  if (!secs.length) return '<p class="empty">Empty response.</p>';
  return secs.map(s => `<section class="sec${s.name === 'ANSWER' ? ' sec-answer' : ''}">` +
    (s.name ? `<h3>${esc(s.name)}</h3>` : '') + renderLines(s.lines) + '</section>').join('');
}

function renderLines(lines) {
  let html = '', mode = null;
  const close = () => { if (mode) html += mode === 'kv' ? '</dl>' : '</ul>'; mode = null; };
  const open = m => { if (mode !== m) { close(); html += m === 'kv' ? '<dl>' : '<ul>'; mode = m; } };
  for (const line of lines) {
    if (!line.trim()) { close(); continue; }
    const li = line.match(/^\s*[-*]\s+(.*)$/), kv = !li && line.match(KV);
    if (li) { open('ul'); html += `<li>${esc(li[1])}</li>`; }
    else if (kv) { open('kv'); html += `<dt>${esc(kv[1])}</dt><dd>${esc(kv[2])}</dd>`; }
    else { close(); html += `<p>${esc(line)}</p>`; }
  }
  close();
  return html;
}

function hint(p, t) {
  if (typeof p !== 'number' || typeof t !== 'number' || !t) return '';
  const r = p / t;
  if (Math.abs(r + 1) < 0.05) return 'Right magnitude, wrong sign.';
  const k = Math.round(Math.log10(Math.abs(r)));
  if (k && isFinite(k) && Math.abs(Math.abs(r) / 10 ** k - 1) < 0.05)
    return `Off by a factor of 10^${k}${r < 0 ? ', sign flipped too' : ''}: likely a unit or prefix slip.`;
  return `Predicted / truth = ${+r.toPrecision(3)}${r < 0 ? ' (opposite sign)' : ''}.`;
}

function answerCard(r, p) {
  if (r.ground_truth === undefined) return '';
  const unit = p.unit ? ' ' + esc(p.unit) : '';
  let rows = `<div><span class="k">Ground truth</span><span class="v">${esc(fmt(r.ground_truth))}${unit}</span></div>`;
  if (r.condition !== 'state_only' && !r.error && !r.dry_run) {
    const pred = r.predicted == null ? '<span class="muted">no number parsed</span>' : esc(fmt(r.predicted)) + unit;
    rows += `<div><span class="k">Predicted</span><span class="v${r.correct === false ? ' bad' : ''}">${pred}</span></div>`;
    const h = hint(r.predicted, r.ground_truth);
    if (h) rows += `<p class="hint">${esc(h)}</p>`;
  }
  return `<div class="card nums">${rows}</div>`;
}

function noteCard(r) {
  if (r.correct !== false) return '';
  return `<div class="card note"><label for="note">Why is it wrong?</label>
    <textarea id="note" rows="5" placeholder="e.g. read |E| off the graph correctly but ignored the field's direction, so the ratio's sign is wrong">${esc(r.error_reason || '')}</textarea>
    <div class="notefoot"><span id="nstat" class="muted">${r.error_reason ? 'Saved' : 'Saves as you type'}</span>
    <span class="muted">Ctrl+Enter: next</span></div></div>`;
}

function violationsCard(r) {
  const v = r.violations || [];
  return v.length ? `<div class="card"><div class="k">Format violations</div><ul class="viol">${
    v.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>` : '';
}

function problemCard(r, p) {
  if (p.error) return `<div class="card muted">Problem ${esc(r.problem_id)}: ${esc(p.error)}</div>`;
  return `<details class="card problem" open><summary>Problem statement</summary>
    <p class="ptext">${esc(p.text)}</p>${p.has_image === false ? '' : `
    <img src="/img/${encodeURIComponent(r.problem_id)}" alt="Figure for problem ${esc(r.problem_id)}">`}</details>`;
}

const body = raw => showRaw ? `<pre class="raw">${esc(raw)}</pre>` : renderResponse(raw);

function responseBlock(r) {
  if (r.error) return `<div class="card errbox">${esc(r.error)}</div>`;
  if (r.dry_run) return '<p class="empty">Dry-run record: no request was sent.</p>';
  if (r.skipped) return `<p class="empty">Skipped: ${esc(r.skipped)}</p>`;
  return `<div class="resp">${body(r.raw_response)}</div>`;
}

function banner() {
  const out = [];
  if (data.skipped.length) out.push(`<div class="banner err">Couldn't parse ${esc(data.skipped.join(', '))} of this file, so those records are missing here. Saving is off until that's fixed, because writing the file back would drop them.</div>`);
  if (data.rejoined.length) out.push(`<div class="banner">${data.rejoined.length} record(s) were split across lines by an edit (starting at line ${esc(data.rejoined.join(', '))}). They are shown rejoined, and the next save writes them back as single lines.</div>`);
  return out.join('');
}

function status(msg, err) {
  const s = $('#nstat');
  if (s) { s.textContent = msg; s.className = err ? 'bad' : 'muted'; }
}

// Saves are chained so they reach the server in the order they were made.
function save() {
  clearTimeout(saveTimer); saveTimer = null;
  const ta = $('#note'), ed = editing;
  if (!ta || !ed) return saving;
  const note = ta.value.trim();
  saving = saving.then(async () => {
    if (note === (ed.rec.error_reason || '')) return;
    status('Saving…');
    try {
      const res = await fetch('/api/note', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({file: ed.file, i: ed.rec._i, condition: ed.rec.condition,
                              problem_id: ed.rec.problem_id, note})});
      const out = await res.json();
      if (!res.ok) throw new Error(out.error || 'HTTP ' + res.status);
      if (note) ed.rec.error_reason = note; else delete ed.rec.error_reason;
      if (data && data.name === ed.file) data.rejoined = [];
      status('Saved to file');
      refreshItem(ed.rec);
    } catch (e) { status('Not saved: ' + e.message, true); }
  });
  return saving;
}

async function show(k) {
  await save();
  cur = k;
  document.querySelectorAll('#list .item').forEach(li => li.classList.toggle('sel', +li.dataset.k === k));
  const main = $('#main');
  if (k < 0) { editing = null; main.innerHTML = banner() + '<p class="empty">Nothing matches this filter.</p>'; return; }
  const r = view[k], p = data.problems[r.problem_id] || {}, st = state(r);
  editing = {rec: r, file: data.name};
  const stage1 = r.condition === 'answer_from_state' ? data.records.slice(0, r._i).reverse()
    .find(x => x.condition === 'state_only' && x.problem_id === r.problem_id) : null;
  main.innerHTML = `${banner()}
    <header class="head">
      <div><span class="cond">${esc(r.condition)}</span><span class="pid">Problem ${esc(r.problem_id)}</span><span class="badge ${st}">${LABEL[st]}</span></div>
      <div class="nav"><button id="prev" ${k <= 0 ? 'disabled' : ''}>← Prev</button><span>${k + 1} / ${view.length}</span><button id="next" ${k >= view.length - 1 ? 'disabled' : ''}>Next →</button></div>
    </header>
    <div class="cols">
      <div class="left">${answerCard(r, p)}${noteCard(r)}${violationsCard(r)}${problemCard(r, p)}</div>
      <div class="right">
        <div class="rtools"><h2>Response</h2><button id="raw">${showRaw ? 'Show formatted' : 'Show raw text'}</button></div>
        ${stage1 ? `<details class="card stage1"><summary>Stage-1 state this call was given <span class="muted">(state_only)</span></summary><div class="resp">${body(stage1.raw_response)}</div></details>` : ''}
        ${responseBlock(r)}
      </div>
    </div>`;
  main.scrollTop = 0;
  typeset(main);
  $('#prev').onclick = () => show(cur - 1);
  $('#next').onclick = () => show(cur + 1);
  $('#raw').onclick = () => { showRaw = !showRaw; show(cur); };
  const ta = $('#note');
  if (ta) {
    ta.oninput = () => { status('Unsaved…'); clearTimeout(saveTimer); saveTimer = setTimeout(save, 700); };
    ta.onblur = save;
    ta.onkeydown = e => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (cur < view.length - 1) show(cur + 1); else save(); }
    };
  }
  $('#list .sel')?.scrollIntoView({block: 'nearest'});
}

function progress() {
  const w = data.records.filter(r => r.correct === false), n = w.filter(r => r.error_reason).length;
  $('#progress').textContent = w.length ? `${n} of ${w.length} incorrect responses annotated` : 'No incorrect responses in this file';
}

function refreshItem(r) {
  const dot = $(`#list .item[data-k="${view.indexOf(r)}"] .dot`);
  if (dot) dot.className = 'dot ' + state(r);
  progress();
}

function renderList() {
  let html = '', pid = null;
  view.forEach((r, k) => {
    if (r.problem_id !== pid) { pid = r.problem_id; html += `<li class="grp">Problem ${esc(pid)}</li>`; }
    html += `<li class="item" data-k="${k}"><span class="dot ${state(r)}"></span>${esc(r.condition)}</li>`;
  });
  $('#list').innerHTML = html || '<li class="grp">Nothing here</li>';
  $('#list').querySelectorAll('.item').forEach(li => li.onclick = () => show(+li.dataset.k));
  progress();
}

async function setFilter(f) {
  await save();
  filter = f;
  document.querySelectorAll('#filter button').forEach(b => b.classList.toggle('on', b.dataset.f === f));
  view = data.records.filter(FILTERS[f]);
  renderList();
  await show(view.length ? 0 : -1);
}

async function loadFile(name) {
  await save();
  const res = await fetch('/api/file?name=' + encodeURIComponent(name));
  const d = await res.json();
  if (!res.ok) { $('#main').innerHTML = `<p class="empty">${esc(d.error)}</p>`; return; }
  data = d;
  data.records.forEach((r, i) => { r._i = i; });
  history.replaceState(null, '', '?file=' + encodeURIComponent(name));
  if (!data.records.some(FILTERS[filter])) filter = data.records.some(FILTERS.wrong) ? 'wrong' : 'all';
  await setFilter(filter);
}

async function init() {
  const files = await (await fetch('/api/files')).json();
  const sel = $('#file');
  sel.innerHTML = files.map(f => `<option value="${esc(f.name)}">${esc(f.name)}${f.records ? '' : ' (empty)'}</option>`).join('');
  const want = new URLSearchParams(location.search).get('file');
  const first = files.find(f => f.name === want) || files.find(f => f.wrong) || files[0];
  if (!first) { $('#main').innerHTML = '<p class="empty">No results files in eval/results/.</p>'; return; }
  sel.value = first.name;
  sel.onchange = () => loadFile(sel.value);
  document.querySelectorAll('#filter button').forEach(b => b.onclick = () => setFilter(b.dataset.f));
  await loadFile(first.name);
}

document.addEventListener('keydown', e => {
  if (e.target.closest('textarea, select, input') || !view.length) return;
  if ((e.key === 'ArrowRight' || e.key === 'j') && cur < view.length - 1) show(cur + 1);
  if ((e.key === 'ArrowLeft' || e.key === 'k') && cur > 0) show(cur - 1);
});
window.addEventListener('beforeunload', e => { if (saveTimer) { save(); e.preventDefault(); } });
document.addEventListener('DOMContentLoaded', init);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.exit(main())
