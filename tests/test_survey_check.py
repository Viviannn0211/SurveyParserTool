import tempfile
import unittest
from pathlib import Path

from survey_check import load_config, load_survey


class SurveyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def parse(self, csv_text, prefixes="Q"):
        xml = self.folder / "config.xml"
        xml.write_text(f"""<config><survey_check>
            <id_field>問卷號</id_field><group_field>group</group_field>
            <constructs>{prefixes}</constructs></survey_check>
            <gui><title>測試</title></gui></config>""", encoding="utf-8")
        config = load_config(xml)
        self.assertEqual(config.gui_title, "測試")
        path = self.folder / "test.csv"
        path.write_text(csv_text, encoding="utf-8-sig")
        return load_survey(path, config)

    def test_only_selected_questions(self):
        records = self.parse("問卷號,group,Q1,O1,Q10,QA1\n001,A,2,忽略,3,忽略\n")
        self.assertEqual(records[0].id, "001")
        self.assertEqual(list(records[0].constructs), ["Q"])
        self.assertEqual(records[0].constructs["Q"].answers, {"Q1": "2", "Q10": "3"})
        self.assertFalse(records[0].needs_review)

    def test_independent_constructs(self):
        row, = self.parse("問卷號,group,Q1,O1,Q2,O2,Q3\n1,B,2,5,3,5,\n", "Q, O")
        q, o = row.constructs.values()
        self.assertEqual(q.original["Q3"], "")
        self.assertEqual(q.answers["Q3"], "3")
        self.assertEqual(q.missing, ["Q3"])
        self.assertFalse(q.needs_review)
        self.assertFalse(o.needs_review)
        self.assertFalse(row.needs_review)

    def test_half_and_empty(self):
        rows = self.parse("問卷號,group,TE1,TE2\n1,A,3,\n2,B,,\n", "TE")
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertTrue(row.needs_review)
            self.assertEqual(row.constructs["TE"].answers["TE2"], "")

    def test_invalid_input(self):
        for data, message in [
            ("id,group,Q1", "前兩欄"),
            ("問卷號,group,O1", "構念：Q"),
            ("問卷號,group,Q1,Q1", "重複"),
            ("問卷號,group,Q1\n1,A,x", "第 2 行.*Q1"),
            ("問卷號,group,Q1\n1,A", "欄位數"),
        ]:
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, message):
                self.parse(data)

    def test_partial_match_and_bad_config(self):
        for prefixes in ("Q,O", "Q,Q", "Q,", ""):
            with self.subTest(prefixes=prefixes), self.assertRaises(ValueError):
                self.parse("問卷號,group,Q1", prefixes)
