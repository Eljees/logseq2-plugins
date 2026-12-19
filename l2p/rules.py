"""What Logseq 0.10 gave plugins and Logseq 2 no longer has.

Both lists are checked against the Logseq source by `python -m l2p.upstream`.
"""
import re

# :block/* attributes of file graphs that the schema of DB graphs does not have -> what to use now
ATTRS = {
    "marker": ":logseq.property/status",
    "priority": ":logseq.property/priority",
    "scheduled": ":logseq.property/scheduled",
    "deadline": ":logseq.property/deadline",
    "content": ":block/title",
    "original-name": ":block/title",
    "journal?": ":block/journal-day",
    "left": ":block/order",
    "namespace": ":block/parent",
    "properties": "one attribute per property",
    "properties-order": None,
    "properties-text-values": None,
    "invalid-properties": None,
    "path-refs": None,
    "pre-block?": None,
    "repeated?": None,
    "macros": None,
    "file": None,
    "format": None,
    "level": None,
}

# SDK methods whose host function is gone -> name of that host function
METHODS = {
    "getTemplate": "get_template",
    "existTemplate": "exist_template",
    "createTemplate": "create_template",
    "removeTemplate": "remove_template",
    "insertTemplate": "insert_template",
    "getCurrentGraphTemplates": "get_current_graph_templates",
    "getPagesFromNamespace": "get_pages_from_namespace",
    "getPagesTreeFromNamespace": "get_pages_tree_from_namespace",
    "execGitCommand": "exec_git_command",
    "execCommand": "exec_git_command",
}

_names = "|".join(re.escape(a) for a in sorted(ATTRS, key=len, reverse=True))
ATTR = re.compile(rf"(?P<clause>\[\s*(?:\?[\w-]+|_)\s+)?:block/(?P<name>{_names})(?![\w?*!-])")
# The namespace is required: the bundled SDK and other libraries have methods with the same names.
METHOD = re.compile(r"\.(?P<ns>App|Editor|Git)\??\.(?P<name>" + "|".join(METHODS) + r")\s*(?:\?\.)?\(")
AWARE = re.compile(r"checkCurrentIsDbGraph|check_current_is_db_graph|:logseq\.property")

REFUSES = re.compile(r"(?:not|n['’]t)\s+(?:yet\s+|currently\s+)?(?:support(?:ed)?|work|compatible|available)\b[^\"`\n]{0,40}\b(?:db|database)[ -](?:graph|version|based)", re.I)


def scan(text):
    """What the code of a plugin uses that Logseq 2 lacks, and whether it seems to know about DB graphs."""
    attrs = {}
    for m in ATTR.finditer(text):
        attrs[m["name"]] = attrs.get(m["name"], False) or bool(m["clause"])
    # Logseq rewrites :block/content to :block/title for customQuery, not for datascriptQuery.
    if "content" in attrs and "datascriptQuery" not in text:
        del attrs["content"]
    methods = {m["name"] for m in METHOD.finditer(text) if (m["name"] == "execCommand") == (m["ns"] == "Git")}
    aware = bool(AWARE.search(text))
    if attrs and not aware and not methods and set(attrs) <= {"content", "original-name"} and ":block/title" in text:
        aware = True
    return {
        "conditions": sorted(a for a, clause in attrs.items() if clause),
        "fields": sorted(a for a, clause in attrs.items() if not clause),
        "methods": sorted(methods),
        "aware": aware,
        "refuses": aware and bool(REFUSES.search(text)),
    }


def uses_removed(found):
    return bool(found and (found["conditions"] or found["fields"] or found["methods"]))


def verdict(plugin, found):
    """One word per plugin. What the author declares in the marketplace goes before what the code suggests."""
    if plugin.get("supportsDB") is True or plugin.get("supportsDBOnly") is True:
        return "supported"
    if plugin.get("supportsDB") is False:
        return "unsupported"
    if found is None:
        return "theme" if plugin.get("theme") else "unread"
    if uses_removed(found) and not found["aware"]:
        return "removed"
    if found["aware"]:
        return "aware"
    return "theme" if plugin.get("theme") else "unknown"
