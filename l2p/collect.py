"""Download the latest release of every marketplace plugin and scan it. Nothing is executed or unpacked to disk.

    python -m l2p.collect data
"""
import io
import json
import os
import sys
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import rules

RAW = "https://raw.githubusercontent.com/logseq/marketplace/master/"
MAX_ZIP, MAX_FILE, MAX_TEXT = 40_000_000, 20_000_000, 60_000_000
CODE = (".js", ".cjs", ".mjs", ".html")


def get(url, limit=MAX_ZIP):
    headers = {"User-Agent": "logseq2-plugins"}
    if url.startswith("https://api.github.com/") and os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        body = r.read(limit + 1)
    if len(body) > limit:
        raise ValueError("too big")
    return body


def code_of(blob):
    """The JavaScript and HTML of a release zip as one text."""
    parts, size = [], 0
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for f in z.infolist():
            if not f.filename.endswith(CODE) or "node_modules/" in f.filename:
                continue
            size += f.file_size
            if f.file_size > MAX_FILE or size > MAX_TEXT:
                raise ValueError("too big")
            parts.append(z.read(f).decode("utf-8", "replace"))
    return "\n".join(parts)


def release(plugin):
    """(tag, date, found, problem) of the latest release."""
    try:
        r = json.loads(get(f"https://api.github.com/repos/{plugin['repo']}/releases/latest"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, None, None, "no release"
        raise
    tag, date = r["tag_name"], (r["published_at"] or "")[:10]
    zips = [a for a in r["assets"] if a["name"].endswith(".zip")]
    if not zips:
        return tag, date, None, "its release has no zip"
    try:
        text = code_of(get(min(zips, key=lambda a: a["size"])["browser_download_url"]))
    except (ValueError, zipfile.BadZipFile, NotImplementedError, RuntimeError) as e:
        return tag, date, None, "too big to scan" if str(e) == "too big" else "its zip does not open"
    return tag, date, rules.scan(text), None


def entry(plugin, stats, old):
    i = plugin["id"]
    try:
        tag, date, found, problem = release(plugin)
    except (OSError, KeyError, json.JSONDecodeError) as e:
        if old:  # a network error must not change a row
            tag, date, found, problem = old["tag"], old["date"], old["found"], old["problem"]
        else:
            tag, date, found, problem = None, None, None, f"download failed ({type(e).__name__})"
    return {
        "id": i,
        "title": plugin.get("title") or plugin.get("name") or i,
        "description": plugin.get("description") or "",
        "repo": plugin["repo"],
        "tag": tag,
        "date": date,
        "downloads": sum(x[2] for x in (stats.get(i) or {}).get("releases", []) if isinstance(x[2], int)),
        "theme": bool(plugin.get("theme")),
        "db_only": plugin.get("supportsDBOnly") is True,
        "verdict": rules.verdict(plugin, found),
        "found": found,
        "problem": problem,
    }


def changes(old, new, date):
    before = {p["id"]: p["verdict"] for p in old}
    return [{"id": p["id"], "title": p["title"], "date": date, "from": before[p["id"]], "to": p["verdict"]}
            for p in new if before.get(p["id"], p["verdict"]) != p["verdict"]]


def main(data):
    data = Path(data)
    out, log = data / "plugins.json", data / "events.json"
    old = json.loads(out.read_text())["plugins"] if out.exists() else []
    by_id = {p["id"]: p for p in old}
    packages = json.loads(get(RAW + "plugins.json"))["packages"]
    stats = json.loads(get(RAW + "stats.json"))
    with ThreadPoolExecutor(8) as ex:
        new = list(ex.map(lambda p: entry(p, stats, by_id.get(p["id"])), packages))
    failed = sum((p["problem"] or "").startswith("download failed") for p in new)
    if len(new) < 400 or failed > len(new) // 20:
        sys.exit(f"suspicious run: {len(new)} plugins, {failed} failed downloads; data left as it was")
    new.sort(key=lambda p: (-p["downloads"], p["id"]))
    today = datetime.now(timezone.utc).date().isoformat()
    events = json.loads(log.read_text()) if log.exists() else []
    log.write_text(json.dumps((changes(old, new, today) + events)[:300], indent=1, ensure_ascii=False) + "\n")
    out.write_text(json.dumps({"generated": today, "plugins": new}, indent=1, ensure_ascii=False) + "\n")
    count = {}
    for p in new:
        count[p["verdict"]] = count.get(p["verdict"], 0) + 1
    print(len(new), count)


if __name__ == "__main__":
    main(sys.argv[1])
