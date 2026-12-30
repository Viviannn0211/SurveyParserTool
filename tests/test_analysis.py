import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

import openpls_analysis as worker
from analysis_job import ROOT, model_spec, validate
from GUI.session import Session
from PLS4_scripts import analyze


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "config.xml").write_bytes((ROOT / "config.xml").read_bytes())
        self.settings, self.blocks, paths = model_spec(self.root / "config.xml")
        self.assertEqual(paths, [(k, "LV") for k in "SK OP CE RE FA CO SO".split()] + [("LV", "LN")])
        self.fields = [q for items in self.blocks.values() for q in items]
        self.assertEqual((len(self.fields), self.fields[0], self.fields[-1]), (51, "SK1", "LN15"))

    def test_grouped_upload_and_ungrouped_copy(self):
        session = Session(self.root)
        header = "id,group,SK1,OP1,CE1,RE1,FA1,CO1,SO1,LV1,LN1"
        def load(groups):
            rows = [f"{i},{g},1,2,3,4,5,6,7,1,2" for i,g in enumerate(groups)]
            return session.load("\n".join([header, *rows]).encode("utf8"))
        self.assertEqual(load(["未分組"])["targets"], (("未分組", 42),))
        self.assertEqual(load("AABCD")["targets"], tuple((g, 40) for g in "ABCD"))
        self.assertEqual(session.group_stats({0, 2})[-1][1:4], (160, 5, 2))
        load(["A", "E"])
        self.assertEqual(session.group_stats({1})[-2], ("E", "—", 1, 1, 0, "—", "—"))
        self.assertEqual(session.group_stats({1})[-1][1:4], ("—", 2, 1))

    def test_openpls_prefers_project_environment(self):
        import os
        local = self.root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        local.parent.mkdir(parents=True)
        local.touch()
        (self.root / "openpls_analysis.py").touch()
        session = Session(self.root)
        data = session.load(b"id,group,SK1,OP1,CE1,RE1,FA1,CO1,SO1,LV1,LN1\n1,A,1,2,3,4,5,6,7,1,2")
        with patch("GUI.session.subprocess.Popen") as spawn:
            result = session.action("/openpls", dict(indices=[0], version=data["version"], filled=False))
            self.assertEqual(spawn.call_args.args[0], [
                str(local), "-E", "-s", str(self.root / "openpls_analysis.py"), result["path"]])

    def test_both_workers_receive_exact_snapshot(self):
        path = self.root / "sample.csv"
        rows = [[str((i // 7 + j) % 7 + 1) if j else str(i % 7 + 1)
                 for j in range(51)] for i in range(42)]
        with path.open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["id", "group", *self.fields])
            for i, row in enumerate(rows):
                writer.writerow([i, "A", *row])
        session = Session(self.root)
        data = session.load(path)
        self.assertEqual(len(data["rows"]), 42)
        for route, script in [("/pls", "PLS4_scripts.py"), ("/openpls", "openpls_analysis.py")]:
            (self.root / script).touch()
            for exclude in (None, 19):
                indices = [i for i in range(42) if i != exclude]
                with patch("GUI.session.subprocess.Popen") as spawn:
                    spawn.return_value.poll.return_value = 0
                    result = session.action(route, dict(version=data["version"], indices=indices, filled=False))
                    args = spawn.call_args.args[0]
                    self.assertEqual(args[1:], [str(self.root / script), result["path"]])
                    csv_path = Path(args[2])
                    self.assertTrue(csv_path.is_absolute())
                    self.assertEqual(csv_path.parent, self.root / "result" / ("PLS4" if route == "/pls" else "OpenPLS"))
                    self.assertEqual(validate(csv_path, self.blocks), len(indices))
                    with csv_path.open(encoding="utf-8", newline="") as file:
                        self.assertEqual(list(csv.reader(file)), [self.fields] + [rows[i] for i in indices])

    def test_reject_incomplete_inputs(self):
        path = self.root / "sample.csv"
        for header, row in [(self.fields[:-1], ["1"] * 50),
                            (self.fields, ["1"] * 50 + [""]), (self.fields, ["nan"] * 51)]:
            path.write_text(",".join(header) + "\n" + ",".join(row))
            with self.assertRaises(ValueError):
                validate(path, self.blocks)

    @patch("PLS4_scripts.sys.platform", "win32")
    @patch("PLS4_scripts.compile_driver", return_value="driver")
    @patch("PLS4_scripts.subprocess.run")
    def test_report_must_match_input(self, run_driver, compile_driver):
        (self.root / ".smartpls4workspace").touch()
        project = self.root / "1220"
        project.mkdir()
        (project / "1220.splsm").touch()
        settings = dict(self.settings, workspace=str(self.root))
        path = self.root / "PLS4_test.csv"
        for code, output in [(0, ""), (0, "REPORT other"), (1, "REPORT PLS4_test")]:
            run_driver.return_value = CompletedProcess([], code, output, "")
            with self.assertRaises(RuntimeError):
                analyze(path, 42, settings, self.blocks, [])
        run_driver.return_value = CompletedProcess([], 0, "REPORT PLS4_test", "")
        self.assertEqual(analyze(path, 42, settings, self.blocks, [])[0], path)

class RuntimeTests(unittest.TestCase):
    @patch("openpls_analysis.run")
    @patch("openpls_analysis.libraries")
    def test_current_environment_has_priority(self, libraries, run):
        with patch.object(worker, "alternate_pythons") as alternatives:
            worker.main()
            alternatives.assert_not_called()
            run.assert_called_once_with(worker.analyze)

    @patch("openpls_analysis.libraries", side_effect=ModuleNotFoundError("pandas"))
    def test_candidate_cannot_call_another_candidate(self, libraries):
        with patch("sys.stderr"), patch("sys.argv", ["worker", "file.csv", "--candidate"]), \
                patch.object(worker, "alternate_pythons") as alternatives:
            self.assertEqual(worker.main(), worker.MISSING_LIBRARIES)
            alternatives.assert_not_called()

    @patch("openpls_analysis.libraries", side_effect=ModuleNotFoundError("pandas"))
    def test_retry_only_missing_packages(self, libraries):
        with patch("sys.argv", ["worker", "input file.csv"]), \
                patch.object(worker, "alternate_pythons", return_value=[ROOT / "gui.py"] * 3), \
                patch.object(worker.subprocess, "run") as child:
            child.side_effect = [CompletedProcess([], worker.MISSING_LIBRARIES), CompletedProcess([], 1)]
            self.assertEqual(worker.main(), 1)
            self.assertEqual(child.call_count, 2)
            self.assertEqual(child.call_args.args[0][-2:], ["input file.csv", "--candidate"])
