import csv
import tempfile
import unittest
from pathlib import Path

from GUI.session import Session
from survey_check import load_config


class GuiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.xml = self.root / "config.xml"
        self.xml.write_text("""<config><survey_check>
            <id_field>id</id_field><group_field>group</group_field>
            <constructs>Q,O</constructs>
            <straightline_threshold_percent>50</straightline_threshold_percent>
            </survey_check></config>""", encoding="utf-8")
        self.session = Session(self.root)
        self.data = self.session.load(
            b"id,group,Q1,O1,Q2,O2,Q3,O3\n"
            b"001,A,1,2,2.0,2,2,3\n001,B,2,2,2,3,4,5\n003,A,2,2,,2,2,4\n")
        self.args = dict(version=self.data["version"], indices=[0, 1, 2], filled=True)

    def test_group_targets(self):
        rows = self.session.group_stats({0, 1})
        self.assertEqual(rows[0], ("組別", "目標份數", "回收份數", "有效份數", "排除份數", "缺額", "達成率"))
        self.assertEqual(rows[1], ("A", 40, 2, 1, 1, 39, "2.5%"))
        self.assertEqual(rows[-1], ("總計", 160, 3, 2, "", "", ""))
        self.assertEqual(self.session.group_stats(set())[-1], ("總計", 160, 3, 0, "", "", ""))
        self.assertEqual(self.session.group_stats(set())[4], ("D", 40, 0, 0, 0, 40, "0%"))
        self.xml.write_text(self.xml.read_text(encoding="utf-8").replace(
            "</config>", '<group_targets><group name="A" target="1"/>'
            '<group name="B" target="2"/></group_targets></config>'), encoding="utf-8")
        data = self.session.load(b"id,group,Q1,O1\n1,A,1,2\n2,A,1,2\n3,B,1,2\n")
        self.assertEqual(data["targets"], (("A", 1), ("B", 2)))
        stats = self.session.group_stats({0, 1, 2})
        self.assertEqual(stats[1], ("A", 1, 2, 2, 0, 0, "200%"))
        self.assertEqual(stats[-1], ("總計", 3, 3, 3, "", "", ""))

    def test_threshold(self):
        self.assertEqual(self.data["threshold"], "50")
        first, boundary, interrupted = self.data["rows"]
        self.assertEqual(first["status"], "待人工確認")
        self.assertIn("O1–Q3", first["details"])
        self.assertEqual([key for key, (_, kind) in first["cells"].items() if kind == "same"],
                         ["Q2", "Q3", "O1", "O2"])
        self.assertEqual(boundary["status"], "正常")
        self.assertEqual(interrupted["status"], "自動補值")
        hits = self.session.action("/check", dict(self.args, threshold="50"))["hits"]
        self.assertEqual(list(hits), [0])
        self.assertIn("O1–Q3", hits[0])
        relaxed = self.session.action("/check", dict(self.args, threshold="70"))
        self.assertEqual(relaxed["hits"], {})
        self.assertEqual(relaxed["rows"][0]["status"], "正常")
        for value in ("", "NaN", "-1", "101"):
            with self.assertRaises(ValueError):
                self.session.action("/save", dict(self.args, threshold=value))
        self.session.action("/save", dict(self.args, threshold="67.5"))
        self.assertEqual(load_config(self.xml).threshold, "67.5")

    def test_export_and_script(self):
        script = self.root / "PLS4_scripts.py"
        script.write_text("import sys, pathlib\np=pathlib.Path(sys.argv[1])\n"
                          "p.with_suffix('.snapshot').write_bytes(p.read_bytes())\n")
        result = self.session.action("/pls", dict(self.args, indices=[2, 1]))
        self.assertEqual(self.session.process.wait(timeout=10), 0)
        path = Path(result["path"])
        self.assertTrue(path.name.startswith("PLS4_"))
        self.assertEqual(path.read_bytes(), path.with_suffix(".snapshot").read_bytes())
        with path.open(encoding="utf-8-sig", newline="") as file:
            header, first, second = list(csv.reader(file))
        self.assertEqual(header, "Q1 O1 Q2 O2 Q3 O3".split())
        self.assertEqual(first, "2 2 2 3 4 5".split())
        self.assertEqual(second[2], "2")
        self.assertNotEqual(self.session.action("/poll", result)["code"], 0)
        with self.assertRaises(ValueError):
            self.session.action("/poll", {"job": "other"})

    def test_exports_capture_selection_and_answer_version(self):
        for filled in (False, True):
            args = dict(self.args, indices=[2, 1], filled=filled)
            selected = self.session.action("/export", args)
            with Path(selected["path"]).open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.reader(file))
            self.assertEqual(rows[0], "id group Q1 O1 Q2 O2 Q3 O3".split())
            self.assertEqual([r[:2] for r in rows[1:]], [["001", "B"], ["003", "A"]])
            self.assertEqual(rows[2][4], "2" if filled else "")
            for route in ("/pls", "/openpls"):
                result = self.session.action(route, args)
                with Path(result["path"]).open(encoding="utf-8", newline="") as file:
                    self.assertEqual(list(csv.reader(file)), [r[2:] for r in rows])

    def test_output_tree_and_poll(self):
        for testing, folder in [(True, "tests/output"), (False, "result")]:
            session = Session(self.root, test_output=testing)
            data = session.load(b"id,group,Q1,O1\n001,A,2,3\n")
            args = dict(version=data["version"], indices=[0], filled=False)
            base = self.root / folder
            selected = session.action("/export", args)
            self.assertEqual(Path(selected["path"]).parent, base / "Selected")
            for route, prefix, script in [("/pls", "PLS4", "PLS4_scripts.py"),
                                          ("/openpls", "OpenPLS", "openpls_analysis.py")]:
                (self.root / script).write_text(
                    "import json, pathlib, sys\n"
                    "p = pathlib.Path(sys.argv[1])\n"
                    "logs = p.parent.parent / 'logs'\n"
                    "logs.mkdir(exist_ok=True)\n"
                    "result = dict(input=str(p), success=True, message='OK', path=str(p))\n"
                    "(logs / (p.stem + '.status.json')).write_text(json.dumps(result))\n")
                result = session.action(route, args)
                self.assertEqual(session.process.wait(timeout=10), 0)
                self.assertEqual(Path(result["path"]).parent, base / prefix)
                self.assertEqual(session.action("/poll", result)["code"], 0)
            if testing:
                self.assertFalse((self.root / "result").exists())

    def test_missing_script(self):
        result = self.session.action("/pls", dict(self.args, indices=[2], filled=False))
        self.assertIn("warning", result)
        self.assertIn("2,2,,2,2,4", Path(result["path"]).read_text(encoding="utf-8-sig"))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            self.session.load(b"wrong,group,Q1\n1,A,2")
        self.assertEqual(self.session.version, self.args["version"])
        for args in (dict(self.args, indices=[]), dict(self.args, version="old")):
            with self.assertRaises(ValueError):
                self.session.action("/pls", args)
        self.assertFalse((self.root / "result").exists())
