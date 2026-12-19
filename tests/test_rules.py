import unittest

from l2p.rules import scan, verdict
from l2p.upstream import exported, schema_attrs


class Scan(unittest.TestCase):
    def test_conditions_and_fields(self):
        f = scan("logseq.DB.datascriptQuery(`[:find (pull ?b [:block/original-name]) :where [?b :block/marker ?m] [_ :block/journal? true]]`)")
        self.assertEqual((f["conditions"], f["fields"]), (["journal?", "marker"], ["original-name"]))

    def test_names_that_only_look_alike(self):
        f = scan("datascriptQuery('[?b :block/journal-day ?d] [?b :block/file-name ?x] [?b :block/leftover ?x] [?b :block/title ?t]')")
        self.assertEqual((f["conditions"], f["fields"]), ([], []))

    def test_content_works_in_custom_query(self):
        q = "[:find ?b :where [?b :block/content ?c]]"
        self.assertEqual(scan(f"logseq.DB.customQuery('{q}')")["conditions"], [])
        self.assertEqual(scan(f"logseq.DB.datascriptQuery('{q}')")["conditions"], ["content"])

    def test_methods_need_the_namespace(self):
        self.assertEqual(scan("await logseq.App.existTemplate(x);e.Git.execCommand(['log'])")["methods"], ["execCommand", "existTemplate"])
        self.assertEqual(scan("this._insertTemplate(x);document.execCommand('copy');a.Editor.execCommand('b')")["methods"], [])

    def test_aware(self):
        old = "datascriptQuery('[?b :block/marker ?m]')"
        self.assertFalse(scan(old)["aware"])
        self.assertTrue(scan(old + ";logseq.App.checkCurrentIsDbGraph()")["aware"])
        self.assertTrue(scan("datascriptQuery('(or [?b :block/content ?c] [?b :block/title ?c])')")["aware"])
        self.assertFalse(scan(old + "[?b :block/title ?c]")["aware"])

    def test_refuses(self):
        self.assertTrue(scan("checkCurrentIsDbGraph();showMsg('This plugin does not support DB graphs.')")["refuses"])
        self.assertFalse(scan("checkCurrentIsDbGraph();showMsg('Not supported')")["refuses"])


class Verdict(unittest.TestCase):
    def test_order(self):
        old, clean = scan("datascriptQuery('[?b :block/marker ?m]')"), scan("")
        self.assertEqual(verdict({"supportsDB": True}, old), "supported")
        self.assertEqual(verdict({"supportsDBOnly": True}, None), "supported")
        self.assertEqual(verdict({"supportsDB": False}, clean), "unsupported")
        self.assertEqual(verdict({}, None), "unread")
        self.assertEqual(verdict({"theme": True}, None), "theme")
        self.assertEqual(verdict({}, old), "removed")
        self.assertEqual(verdict({}, scan("checkCurrentIsDbGraph")), "aware")
        self.assertEqual(verdict({"theme": True}, clean), "theme")
        self.assertEqual(verdict({}, clean), "unknown")


class Upstream(unittest.TestCase):
    def test_parsers(self):
        self.assertEqual(schema_attrs("schema\n  {:db/ident {}\n   :block/uuid {:db/unique 1}\n   :block/collapsed? {}})\n retract-attributes :block/marker {}"),
                         {"uuid", "collapsed?"})
        self.assertEqual(exported("(def ^:export get_block x)\n(defn ^:export search\n"), {"get_block", "search"})
