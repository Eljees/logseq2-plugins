"""Check the rules against the source of the latest Logseq release.

    python -m l2p.upstream

Fails if Logseq got back an attribute or a method that the rules call removed.
"""
import json
import re
import sys

from .collect import get
from .rules import ATTRS, METHODS

RAW = "https://raw.githubusercontent.com/logseq/logseq/"
SCHEMA = "/deps/db/src/logseq/db/frontend/schema.cljs"
API = "/src/main/logseq/api.cljs"


def schema_attrs(text):
    body = text[text.index("schema\n"):text.index("retract-attributes")]
    return set(re.findall(r"^\s*\{?:block/([a-z?-]+)\s+\{", body, re.M))


def exported(text):
    return set(re.findall(r"\^:export\s+([\w?!-]+)", text))


def main():
    tag = json.loads(get("https://api.github.com/repos/logseq/logseq/releases/latest"))["tag_name"]
    attrs = schema_attrs(get(RAW + tag + SCHEMA).decode())
    api = exported(get(RAW + tag + API).decode())
    if not {"title", "uuid", "page"} <= attrs or not {"get_block", "datascript_query"} <= api:
        sys.exit(f"{tag}: the source no longer looks as expected, check l2p/upstream.py")
    back = sorted(attrs & ATTRS.keys()) + sorted(api & set(METHODS.values()))
    if back:
        sys.exit(f"{tag} has these again, remove them from the rules: {', '.join(back)}")
    print(f"{tag}: {len(ATTRS)} attributes and {len(METHODS)} methods still missing")


if __name__ == "__main__":
    main()
