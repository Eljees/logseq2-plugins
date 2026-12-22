import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

from l2p import collect, site
from l2p.rules import scan


def plugin(i="a", verdict="unknown", code="", **kw):
    return {"id": i, "title": i, "description": "", "repo": "o/" + i, "tag": "v1", "date": "2026-01-01", "downloads": 1,
            "theme": False, "db_only": False, "verdict": verdict, "found": scan(code), "problem": None, **kw}


class Site(unittest.TestCase):
    def test_release_filter_uses_calendar_months_from_the_snapshot(self):
        for generated, since in [("2026-12-19", "2025-12-19"), ("2024-02-29", "2023-02-28"),
                                 ("2025-02-28", "2024-02-28")]:
            with self.subTest(generated=generated):
                html = site.page({"generated": generated, "plugins": [plugin(date=since)]})
                self.assertIn('type="checkbox"', html)
                self.assertIn(f'data-since="{since}"', html)
                self.assertIn(f'data-until="{generated}"', html)
                self.assertIn(f'data-d="{since}"', html)

    def test_release_date_can_be_missing(self):
        self.assertIn('data-d=""', site.row(plugin(tag=None, date=None)))
        self.assertIn('data-d=""', site.row(plugin(date="")))

    def test_escapes_third_party_text(self):
        html = site.page({"generated": "2026-12-19", "plugins": [plugin('x"><script>1', title="<img src=x>", tag="<b>")]})
        self.assertNotIn("<img", html)
        self.assertNotIn("<script>1", html)
        self.assertNotIn("<b>", html)

    def test_explains_a_removed_feature(self):
        html = site.row(plugin(verdict="removed", code="datascriptQuery('[?b :block/marker ?m]')"))
        self.assertIn(":block/marker</code> (now :logseq.property/status)", html)

    def test_csv_has_no_formulas(self):
        self.assertEqual(site.cell("=1+1"), "'=1+1")
        self.assertEqual(site.cell("logseq-x"), "logseq-x")

    def test_feed_is_xml(self):
        x = [{"id": "a&b", "title": "<A>", "date": "2026-12-19", "from": "unknown", "to": "supported"}]
        self.assertEqual(len(ElementTree.fromstring(site.feed(x).encode()).findall(".//item")), 1)

    def test_published_data(self):
        data = Path(__file__).parent.parent / "data"
        with tempfile.TemporaryDirectory() as tmp:
            d = site.build(data, tmp)
            self.assertGreater(len(d["plugins"]), 400)
            self.assertLessEqual({p["verdict"] for p in d["plugins"]}, site.LABEL.keys())


class Collect(unittest.TestCase):
    def test_reads_code_only(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("d/index.js", "one")
            z.writestr("d/node_modules/x/index.js", "two")
            z.writestr("d/README.md", "three")
        self.assertEqual(collect.code_of(b.getvalue()), "one")

    def test_network_error_keeps_the_old_row(self):
        old = plugin(code="datascriptQuery('[?b :block/marker ?m]')")
        with mock.patch.object(collect, "release", side_effect=OSError):
            self.assertEqual(collect.entry({"id": "a", "repo": "o/a"}, {}, old)["verdict"], "removed")
            self.assertEqual(collect.entry({"id": "a", "repo": "o/a"}, {}, None)["verdict"], "unread")

    def test_changes(self):
        new = [plugin("a", "supported"), plugin("b", "unknown"), plugin("new", "unknown")]
        got = collect.changes([plugin("a", "removed"), plugin("b", "unknown")], new, "2026-12-19")
        self.assertEqual([(x["id"], x["from"], x["to"]) for x in got], [("a", "removed", "supported")])
