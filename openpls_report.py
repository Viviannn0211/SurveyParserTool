"""Seeded case bootstrap and the batch's three-sheet Excel report."""
from collections import Counter
import math

PATH_HEADER = ["路徑", "原始係數（O）", "平均數（M）", "標準差（STDEV）", "T 值", "p 值"]
NA = "無法取得"


def bootstrap_settings(settings):
    try:
        iterations = int(settings.get("bootstrap_iterations", 100))
        seed = int(settings.get("bootstrap_seed", 20261223))
        if iterations < 2 or seed < 0:
            raise ValueError
    except ValueError as exc:
        raise ValueError("bootstrap_iterations 須為至少 2 的整數，bootstrap_seed 須為非負整數") from exc
    return dict(iterations=iterations, seed=seed, successful=0, attempted=0,
                sampling="NumPy default_rng, N rows with replacement, refit Plspm",
                summary="OpenPLS _create_summary, sample SD (ddof=1)",
                t_method="abs(O / STDEV)", p_method="2 * normal.sf(T)", tails=2)


def coefficients(fit, paths):
    import numpy as np

    matrix = fit.path_coefficients()
    scores = fit.scores()
    invalid = {}
    for target in dict.fromkeys(t for _, t in paths):
        predictors = [s for s, t in paths if t == target]
        design = scores[predictors].to_numpy()
        if not np.isfinite(design).all() or np.linalg.matrix_rank(design) < len(predictors):
            invalid[target] = "預測構面分數無效或線性相依"
    values, errors = {}, []
    for source, target in paths:
        label = f"{source} → {target}"
        try:
            value = float(matrix.at[target, source])
            if target in invalid or not math.isfinite(value):
                raise ValueError(invalid.get(target, "係數非有限值"))
            values[label] = value
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"{label} 無法估計（{exc}）")
    return values, errors


def path_table(data, fit, estimate, paths, stats):
    import numpy as np
    import pandas as pd

    labels = [f"{s} → {t}" for s, t in paths]
    originals, errors = coefficients(fit, paths)
    rng = np.random.default_rng(stats["seed"])
    draws, failures = [], Counter()
    if not errors:
        for _ in range(stats["iterations"]):
            stats["attempted"] += 1
            sample = data.iloc[rng.integers(0, len(data), size=len(data))].reset_index(drop=True)
            try:
                constants = sample.columns[sample.nunique() < 2]
                if len(constants):
                    raise ValueError("題項無變異 " + "、".join(constants))
                values, issues = coefficients(estimate(sample), paths)
                if issues:
                    raise ValueError("、".join(issues))
            except Exception as exc:
                # Discard the entire draw so every path has the same denominator.
                failures[f"{type(exc).__name__} {exc}"] += 1
                continue
            draws.append(values)
    stats.update(successful=len(draws), failed=sum(failures.values()),
                 failure_examples=failures.most_common(3))
    summary = None
    if len(draws) >= 2:
        try:
            from openpls.bootstrap import _create_summary
            summary = _create_summary(pd.DataFrame(draws, columns=labels), pd.Series(originals))
        except Exception as exc:
            errors.append(f"Bootstrap 摘要失敗（{type(exc).__name__} {exc}）")
    elif not errors:
        reason = failures.most_common(1)[0][0] if failures else "無有效估計"
        errors.append(f"Bootstrap 僅成功 {len(draws)} 次，至少需要 2 次。{reason}")

    rows = []
    for label in labels:
        row = [label, originals.get(label, NA), NA, NA, NA, NA]
        if summary is not None:
            mean, sd, t = (float(summary.at[label, col]) for col in ("mean", "std.error", "t stat."))
            if math.isfinite(mean) and math.isfinite(sd):
                row[2:4] = [mean, sd]
            if math.isfinite(mean) and math.isfinite(sd) and sd > 0 and math.isfinite(t):
                row[4:] = [abs(t), math.erfc(abs(t) / math.sqrt(2))]
            else:
                errors.append(f"{label} Bootstrap 標準差為零或統計量非有限值")
        rows.append(row)
    stats["unavailable"] = {r[0]: [k for k, v in zip(PATH_HEADER, r) if v == NA]
                            for r in rows if NA in r}
    return rows, errors


GREEN = "FF008000"
RED = "FFFF0000"
BLACK = "FF000000"
LEGENDS = {
    "構念信度與效度總覽": "α、rho_A、rho_C ≥ 0.70，AVE ≥ 0.50 顯示綠字，低於門檻顯示紅字",
    "HTMT 矩陣": "綠字 ≤ 0.85　｜　黑字 > 0.85 且 ≤ 0.90　｜　紅字 > 0.90",
    "路徑係數": "p 值　綠字 ≤ 0.05　｜　紅字 > 0.05",
}


def threshold_color(title, column, value):
    """Compare the stored number directly, independently of the display format."""
    if type(value) not in (float, int) or not math.isfinite(value):
        return None
    if title == "構念信度與效度總覽" and 2 <= column <= 5:
        return GREEN if value >= (0.50 if column == 5 else 0.70) else RED
    if title == "HTMT 矩陣" and column >= 2:
        return GREEN if value <= 0.85 else BLACK if value <= 0.90 else RED
    if title == "路徑係數" and column == 6:
        return GREEN if value <= 0.05 else RED
    return None


def apply_thresholds(sheet):
    """Style one populated sheet, leaving headers and unavailable values intact."""
    from copy import copy
    from openpyxl.styles import Alignment, Font, PatternFill

    for row in sheet.iter_rows(min_row=2, min_col=2):
        for cell in row:
            if sheet.title == "HTMT 矩陣" and cell.column >= cell.row:
                cell.value = None
                continue
            color = threshold_color(sheet.title, cell.column, cell.value)
            if color:
                font = copy(cell.font)
                font.color = color
                cell.font = font

    last = sheet.max_row + 1
    sheet.merge_cells(start_row=last, start_column=1, end_row=last, end_column=sheet.max_column)
    legend = sheet.cell(last, 1, LEGENDS[sheet.title])
    legend.font = Font(name="Microsoft JhengHei", size=10, color="FF183957")
    legend.alignment = Alignment(vertical="center", horizontal="left", indent=1, wrap_text=True)
    legend.fill = PatternFill("solid", fgColor="FFDDEBF5")
    sheet.row_dimensions[last].height = 32


def write_report(path, metrics, htmt, paths, stats):
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    def values(frame):
        return [[name, *(float(x) if math.isfinite(x) else None for x in row)]
                for name, row in zip(frame.index, frame.to_numpy())]

    construct_names = sorted(metrics.index)
    matrix_rows = values(htmt.loc[construct_names, construct_names])
    # HTMT is symmetric, so display each pair once, below the diagonal.
    lower_triangle = [[name, *row[:i], *([None] * (len(construct_names) - i))]
                      for i, (name, *row) in enumerate(matrix_rows)]
    tables = {
        "構念信度與效度總覽": [
            ["構面", "Cronbach’s α", "rho_A", "rho_C", "AVE"], *values(metrics.loc[construct_names])
        ],
        "HTMT 矩陣": [["構面", *construct_names], *lower_triangle],
        "路徑係數": [PATH_HEADER, *sorted(paths, key=lambda row: row[0])],
    }
    book = Workbook()
    book.remove(book.active)
    book.properties.title = path.parent.name
    book.properties.description = (f"Bootstrap {stats['successful']}/{stats['iterations']}, "
                                   f"seed {stats['seed']}, T = |O/STDEV|, two-sided normal p")
    for title, rows in tables.items():
        sheet = book.create_sheet(title)
        sheet.freeze_panes = "B2"
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 1
        sheet.sheet_properties.tabColor = "157A78" if title == "路徑係數" else "234B70"
        for j, header in enumerate(rows[0], 1):
            sheet.column_dimensions[get_column_letter(j)].width = max(13, len(header) * 2 + 4, 17 if j == 1 else 0)
        for i, row in enumerate(rows, 1):
            sheet.append(row)
            sheet.row_dimensions[i].height = 29 if i == 1 else 22
            for cell in sheet[i]:
                heading = i == 1
                missing = cell.value == NA
                color = "FFFFFF" if heading else "9F3318" if missing else "183957"
                bg = "173F62" if heading else "FFEAD9" if missing else "EAF3F8" if i % 2 == 0 else "FFFFFF"
                cell.font = Font(name="Microsoft JhengHei", size=10, color=color,
                                 bold=heading or cell.column == 1)
                cell.fill = PatternFill("solid", fgColor=bg)
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if isinstance(cell.value, float):
                    cell.number_format = "0.0000E+00" if 0 < abs(cell.value) < 0.0001 else "0.0000"
        apply_thresholds(sheet)
    with path.open("xb") as stream:
        book.save(stream)
    saved = load_workbook(path, read_only=True, data_only=True)
    try:
        if saved.sheetnames != list(tables):
            raise ValueError("Excel 工作表名稱或順序不符")
        for title, rows in tables.items():
            cells = list(saved[title].rows)
            if len(cells) != len(rows) + 1 or cells[-1][0].value != LEGENDS[title]:
                raise ValueError(f"{title} 圖例或列數不符")
            for row, expected in zip(cells[1:-1], rows[1:]):
                for j, (cell, raw) in enumerate(zip(row, expected), 1):
                    color = threshold_color(title, j, raw)
                    if color and (cell.font.color is None or cell.font.color.rgb != color):
                        raise ValueError(f"{title} 第 {j} 欄字色不符")
            actual = [[cell.value for cell in row] for row in cells[:-1]]
            for i, (row, check) in enumerate(zip(rows, actual), 1):
                if len(row) != len(check) or any(
                    not (a == b or (isinstance(a, float) and isinstance(b, (float, int))
                                    and math.isclose(a, b, rel_tol=1e-12)))
                    for a, b in zip(row, check)
                ):
                    raise ValueError(f"{title} 第 {i} 列回讀不符")
    finally:
        saved.close()
