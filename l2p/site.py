"""Build the web page, the feed and a copy of the data.

    python -m l2p.site data site

Names and descriptions come from third parties: everything is escaped here.
"""
import csv
import json
import shutil
import sys
from calendar import monthrange
from datetime import date, datetime, timezone
from email.utils import format_datetime
from html import escape
from pathlib import Path
from urllib.parse import quote

from .rules import ATTRS, uses_removed

REPO = "https://github.com/jesusborobia3/logseq2-plugins"
WEB = "https://jesusborobia3.github.io/logseq2-plugins/"
LABEL = {
    "supported": "Author says yes",
    "unsupported": "Author says no",
    "removed": "Uses removed features",
    "aware": "Not declared, but checks for DB graphs",
    "unknown": "Not declared, nothing found",
    "theme": "Theme, not declared",
    "unread": "Could not be read",
}
CSV_COLUMNS = ("id", "title", "repo", "tag", "date", "downloads", "verdict", "conditions", "fields", "methods")


def e(x):
    return escape(str(x if x is not None else ""), quote=True)


def anchor(i):
    return quote(i.lower(), safe="-_.")


def names(attrs):
    return ", ".join(f"<code>:block/{e(a)}</code>" + (f" (now {e(ATTRS[a])})" if ATTRS.get(a) else "") for a in attrs)


def details(p):
    f, out = p["found"], []
    if p["db_only"]:
        out.append("Only for DB graphs.")
    if p["problem"]:
        out.append(e(p["problem"][:1].upper() + p["problem"][1:]) + ".")
    if uses_removed(f):
        if f["aware"]:
            out.append("It uses some things DB graphs do not have, but also has code for DB graphs.")
        else:
            if f["conditions"]:
                out.append(f"Its queries filter by {names(f['conditions'])}, which DB graphs do not store.")
            if f["fields"]:
                out.append(f"It mentions {names(f['fields'])}, which DB graphs do not store.")
            if f["methods"]:
                out.append("It calls " + ", ".join(f"<code>{e(m)}</code>" for m in f["methods"])
                           + ", which Logseq 2 no longer offers to plugins.")
            if p["verdict"] == "supported":
                out.append("The rest may work: the author declares support.")
    if f and f.get("refuses") and p["verdict"] == "aware":
        out.append("It has a message saying that DB graphs are not supported, for the plugin or for part of it.")
    return "".join(f"<p>{x}</p>" for x in out)


def row(p):
    a = anchor(p["id"])
    released = e(p.get("date"))
    latest = ", ".join(filter(None, (e(p["tag"]), released)))
    return (f'<tr id="{e(a)}" data-v="{p["verdict"]}" data-d="{released}" '
            f'data-n="{e((p["id"] + "|" + p["title"]).lower())}">'
            f'<td><a href="https://github.com/{e(p["repo"])}" rel="nofollow">{e(p["title"])}</a>'
            f'<br><small><a href="#{e(a)}">{e(p["id"])}</a> {latest}</small></td>'
            f'<td class="num">{p["downloads"]:,}</td>'
            f'<td><span class="v {p["verdict"]}">{LABEL[p["verdict"]]}</span>{details(p)}</td></tr>')


CSS = """
:root{color-scheme:light dark;--line:#8884;--bad:#b3261e;--warn:#8a5a00;--ok:#1c6b35}
@media(prefers-color-scheme:dark){:root{--bad:#ff9d94;--warn:#f0bf62;--ok:#86d79c}}
body{font:16px/1.5 system-ui,sans-serif;max-width:62rem;margin:0 auto;padding:1rem}
table{border-collapse:collapse;width:100%}td,th{padding:.5rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.num{text-align:right;font-variant-numeric:tabular-nums}td p{margin:.3rem 0}td{overflow-wrap:anywhere}
.v{font-weight:600}.unsupported{color:var(--bad)}.removed{color:var(--warn)}.supported{color:var(--ok)}
input,select,textarea{font:inherit;padding:.4rem;max-width:100%;box-sizing:border-box}textarea{width:100%}
form{display:flex;gap:.5rem;flex-wrap:wrap;margin:1rem 0}#q{flex:1;min-width:12rem}tr:target{outline:2px solid currentColor}
"""
JS = r"""
const rows=[...document.querySelectorAll('tbody tr')],q=document.getElementById('q'),v=document.getElementById('v'),
list=document.getElementById('list'),count=document.getElementById('count'),missing=document.getElementById('missing');
const recent=document.getElementById('recent');
const key=s=>s.toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
function show(){
  const names=list.value.split(/[\n,;]+/).map(s=>s.trim()).filter(key),found=new Set();
  let n=0;
  for(const r of rows){
    const own=r.dataset.n.split('|').map(key),hit=names.filter(x=>own.includes(key(x)));
    hit.forEach(x=>found.add(x));
    const inRange=!recent.checked||(r.dataset.d>=recent.dataset.since&&r.dataset.d<=recent.dataset.until);
    const ok=inRange&&(!names.length||hit.length)&&(!v.value||r.dataset.v===v.value)&&r.dataset.n.includes(q.value.trim().toLowerCase());
    r.hidden=!ok;n+=ok;
  }
  count.textContent=n+' of '+rows.length+' plugins';
  const no=names.filter(x=>!found.has(x));
  missing.textContent=no.length?'Not found in the marketplace: '+no.join(', '):'';
}
for(const x of [q,v,list,recent])x.addEventListener('input',show);
document.querySelector('form').addEventListener('submit',x=>x.preventDefault());
show();
"""


def page(d):
    ps = d["plugins"]
    snapshot = date.fromisoformat(d["generated"])
    year = snapshot.year - 1
    since = snapshot.replace(year=year, day=min(snapshot.day, monthrange(year, snapshot.month)[1]))
    n = {k: sum(p["verdict"] == k for p in ps) for k in LABEL}
    silent = len(ps) - n["supported"] - n["unsupported"]
    options = "".join(f'<option value="{k}">{LABEL[k]} ({n[k]})</option>' for k in LABEL)
    rows = "\n".join(row(p) for p in ps)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Which Logseq plugins work with Logseq 2 (DB graphs)?</title>
<meta name="description" content="{len(ps)} marketplace plugins: what the author declares, and what the published code uses that DB graphs do not have.">
<link rel="alternate" type="application/rss+xml" title="Changes" href="feed.xml">
<style>{CSS}</style></head><body>
<h1>Which Logseq plugins work with Logseq 2 (DB graphs)?</h1>
<p>Of the {len(ps)} plugins in the <a href="https://github.com/logseq/marketplace">Logseq marketplace</a>,
{n['supported']} declare support for DB graphs, {n['unsupported']} say they do not support them and {silent} say nothing.
This page adds what can be read in the published code of each one. Updated {e(d['generated'])}.</p>
<p><strong>{n['removed']} of the plugins that say nothing use features that DB graphs do not have</strong>, such as queries on
<code>:block/marker</code> or templates. At least that part will not work. Another {n['aware']} have code for DB graphs that the marketplace does not mention.</p>
<p>The plugins are not run, only their code is read, so “{LABEL['unknown']}” does not mean that a plugin works.
<a href="{REPO}#how-it-works">How it works and what it misses</a>. Unofficial, not affiliated with Logseq.</p>
<form><input id="q" type="search" placeholder="Search a plugin" aria-label="Search a plugin">
<select id="v" aria-label="Result"><option value="">All results</option>{options}</select>
<label><input id="recent" type="checkbox" data-since="{since}" data-until="{snapshot}"> Released in the last 12 months</label></form>
<details><summary>Check all your plugins at once</summary>
<p><label for="list">Paste the names or identifiers, one per line. Nothing leaves your browser.</label></p>
<textarea id="list" rows="5"></textarea><p id="missing" role="status"></p></details>
<p id="count" role="status">{len(ps)} plugins</p>
<table><thead><tr><th>Plugin</th><th class="num">Downloads</th><th>On DB graphs</th></tr></thead>
<tbody>
{rows}
</tbody></table>
<p>“Downloads” adds up the release downloads in the marketplace statistics. Updates count too, so it is not a number of users.</p>
<p><a href="plugins.json">Data (JSON)</a> · <a href="plugins.csv">Data (CSV)</a> · <a href="feed.xml">RSS of changes</a> · <a href="{REPO}">Code</a> ·
<a href="{REPO}/issues">Report a wrong row</a>. The code was written by an AI agent.</p>
<script>{JS}</script></body></html>
"""


def feed(events):
    items = []
    for x in events[:50]:
        when = format_datetime(datetime.fromisoformat(x["date"]).replace(tzinfo=timezone.utc))
        items.append(f"<item><title>{e(x['title'])}: {LABEL[x['from']]} → {LABEL[x['to']]}</title>"
                     f"<link>{e(WEB + '#' + anchor(x['id']))}</link>"
                     f'<guid isPermaLink="false">{e(x["id"])}-{e(x["date"])}-{x["to"]}</guid><pubDate>{when}</pubDate></item>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Logseq plugins on DB graphs</title>'
            f"<link>{WEB}</link><description>Plugins whose row changed</description>{''.join(items)}</channel></rss>\n")


def cell(x):
    """Spreadsheets run cells that start with these characters as formulas."""
    x = str(x if x is not None else "")
    return "'" + x if x.lstrip()[:1] in tuple("=+-@") or x[:1] in ("\t", "\r", "\n") else x


def write_csv(path, plugins):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS)
        for p in plugins:
            flat = {**p, **{k: " ".join((p["found"] or {}).get(k, [])) for k in ("conditions", "fields", "methods")}}
            w.writerow(cell(flat[k]) for k in CSV_COLUMNS)


def build(data, out):
    data, out = Path(data), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    d = json.loads((data / "plugins.json").read_text())
    (out / "index.html").write_text(page(d))
    (out / "feed.xml").write_text(feed(json.loads((data / "events.json").read_text())))
    shutil.copy(data / "plugins.json", out / "plugins.json")
    write_csv(out / "plugins.csv", d["plugins"])
    return d


if __name__ == "__main__":
    print(len(build(*sys.argv[1:3])["plugins"]), "plugins")
