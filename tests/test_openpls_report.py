import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from openpls_report import NA, PATH_HEADER, bootstrap_settings, path_table, write_report


class BootstrapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import openpls_analysis
        cls.pd, cls.np, *_ = openpls_analysis.libraries()

    def model(self, value):
        fit = Mock()
        fit.scores.return_value = self.pd.DataFrame({"X": [1., 2., 3.]})
        fit.path_coefficients.return_value = self.pd.DataFrame({"X": [value]}, index=["Y"])
        return fit

    def test_draws_and_statistics(self):
        data = self.pd.DataFrame({"x": range(20)})
        calls = []

        def estimate(sample):
            calls.append(sample.x.tolist())
            if len(calls) == 2:
                raise ValueError("fit failed")
            return self.model(len(calls) * 0.1)

        stats = bootstrap_settings(dict(bootstrap_iterations="3", bootstrap_seed="10"))
        rows, issues = path_table(data, self.model(-0.4), estimate, [("X", "Y")], stats)
        rng = self.np.random.default_rng(10)
        self.assertEqual(calls, [rng.integers(0, 20, size=20).tolist() for _ in range(3)])
        self.assertEqual(stats["successful"], 2)
        self.assertEqual(stats["failed"], 1)
        self.assertFalse(issues)
        label, original, mean, sd, t, p = rows[0]
        self.assertEqual(label, "X → Y")
        self.assertEqual(original, -0.4)
        self.assertAlmostEqual(mean, 0.2)
        self.assertAlmostEqual(sd, math.sqrt(0.02))
        self.assertAlmostEqual(t, 0.4 / math.sqrt(0.02))
        self.assertAlmostEqual(p, math.erfc(2))

    def test_missing_and_zero_variance(self):
        data = self.pd.DataFrame({"x": range(20)})
        for value in (float("nan"), 0.5):
            stats = bootstrap_settings(dict(bootstrap_iterations=3))
            rows, issues = path_table(data, self.model(.4), lambda _: self.model(value),
                                      [("X", "Y")], stats)
            self.assertTrue(issues)
            self.assertEqual(rows[0][-2:], [NA, NA])
            self.assertIn("X → Y", stats["unavailable"])
            self.assertEqual(stats["successful"], 3 if value == .5 else 0)

    def test_invalid_config(self):
        for inputs in [dict(bootstrap_iterations="1"), dict(bootstrap_seed="-1"),
                       dict(bootstrap_seed="1.2")]:
            with self.assertRaises(ValueError):
                bootstrap_settings(inputs)

    def test_threshold_colors_after_reopen(self):
        from openpyxl import load_workbook
        green, red, black = "FF008000", "FFFF0000", "FF000000"
        names = list("ABCD")
        delta = 1e-7  # All three values display identically at four decimals.
        metrics = self.pd.DataFrame([
            [.70-delta, .70, .70+delta, .50-delta],
            [.70, .70+delta, .70-delta, .50],
            [.70+delta, .70-delta, .70, .50+delta],
            [float("nan")] * 4,
        ], index=names)
        matrix = self.np.ones((4, 4))
        matrix[self.np.tril_indices(4, -1)] = [
            .85-delta, .85, .85+delta, .90-delta, .90, .90+delta]
        htmt = self.pd.DataFrame(matrix, index=names, columns=names)
        paths = [[label, .1, .1, .2, .5, value] for label, value in
                 zip(names, [.05-delta, .05, .05+delta, NA])]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.xlsx"
            write_report(path, metrics, htmt, paths, bootstrap_settings({}))
            book = load_workbook(path)
            reliability, matrix, coefficients = book.worksheets
            for sheet in book:
                self.assertEqual(sheet.max_row, 6)
                self.assertIn("綠字", sheet["A6"].value)
                self.assertIn("紅字", sheet["A6"].value)
            self.assertIn("黑字", matrix["A6"].value)
            self.assertEqual([[c.font.color.rgb for c in row[1:]] for row in
                              list(reliability.rows)[1:4]], [
                                  [red, green, green, red],
                                  [green, green, red, green],
                                  [green, red, green, green]])
            self.assertIsNone(reliability["B5"].value)
            self.assertEqual(reliability["B5"].font.color.rgb[-6:], "183957")
            lower = []
            for row in matrix.iter_rows(min_row=2, max_row=5, min_col=2):
                for cell in row:
                    if cell.column < cell.row:
                        lower.append(cell.font.color.rgb)
                    else:
                        self.assertIsNone(cell.value)
            self.assertEqual(lower, [green, green, black, black, black, red])
            self.assertEqual([coefficients[f"F{i}"].font.color.rgb for i in range(2, 5)],
                             [green, green, red])
            self.assertEqual(coefficients["F5"].font.color.rgb[-6:], "9F3318")
            self.assertEqual(coefficients["F5"].value, NA)
            for c in coefficients[2][1:5]:
                self.assertEqual(c.font.color.rgb[-6:], "183957")
                self.assertEqual(c.number_format, "0.0000")
            book.close()

    def test_partial_workbook(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.xlsx"
            metrics = self.pd.DataFrame([[.8, .7, .9, .6]], index=["X"])
            htmt = self.pd.DataFrame([[float("nan")]], index=["X"], columns=["X"])
            rows = [["X → Y", -.3, NA, NA, NA, NA]]
            write_report(path, metrics, htmt, rows, bootstrap_settings({}))
            book = load_workbook(path)
            self.assertEqual(book.sheetnames, ["構念信度與效度總覽", "HTMT 矩陣", "路徑係數"])
            self.assertEqual(list(book.worksheets[-1].values)[:-1], [tuple(PATH_HEADER), tuple(rows[0])])
            book.close()

    def test_engine_and_partial_report(self):
        from unittest.mock import patch
        import openpls_analysis as engine
        from openpyxl import load_workbook
        from analysis_job import ROOT, model_spec

        settings, blocks, paths = model_spec(ROOT / "config.xml")
        settings.update(bootstrap_iterations="3", bootstrap_seed="456")
        rng = self.np.random.default_rng(91)
        columns = {}
        for items in blocks.values():
            latent = rng.normal(size=50)
            for item in items:
                columns[item] = latent + rng.normal(scale=.4, size=50)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "example.csv"
            self.pd.DataFrame(columns).to_csv(path, index=False)
            record = {}
            with patch("openpls.bootstrap._create_summary", side_effect=ValueError("summary failed")):
                with self.assertRaisesRegex(RuntimeError, "summary failed"):
                    engine.analyze(path, 50, settings, blocks, paths, record=record)
            self.assertEqual(record["bootstrap"]["successful"], 3)
            saved = Path(record["partial_report"])
            self.assertEqual(list(saved.parent.iterdir()), [saved])
            book = load_workbook(saved)
            names = sorted(blocks)
            self.assertEqual(list(book["構念信度與效度總覽"].values)[1][0], names[0])
            matrix = list(book["HTMT 矩陣"].values)
            self.assertEqual(matrix[0], ("構面", *names))
            for i, (name, *values) in enumerate(matrix[1:-1]):
                self.assertEqual(name, names[i])
                self.assertTrue(all(isinstance(value, float) for value in values[:i]))
                self.assertEqual(values[i:], [None] * (len(names) - i))
            rows = list(book["路徑係數"].values)[:-1]
            self.assertEqual([row[0] for row in rows[1:]], sorted(f"{a} → {b}" for a, b in paths))
            self.assertEqual(len(rows), len(paths) + 1)
            self.assertTrue(all(isinstance(row[1], float) and row[2:] == (NA,) * 4 for row in rows[1:]))
            book.close()
