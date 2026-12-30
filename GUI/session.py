import csv
import os
import json
import secrets
import subprocess
import sys
import tempfile
import threading
import webbrowser
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from collections import Counter

from analysis_job import status_path
from survey_check import DEFAULT_TARGETS, load_config, load_survey, percent, straightline

ROOT = Path(__file__).resolve().parent.parent


def export_csv(folder, config, records, prefix, filled):
    if not records:
        raise ValueError("請先勾選問卷")
    folder = folder / prefix
    folder.mkdir(exist_ok=True, parents=True)
    analysis = prefix != "Selected"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = folder / f"{prefix}_{timestamp}.csv"
    fields = records[0].question_order
    with path.open("x", encoding="utf-8" if analysis else "utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(fields if analysis else [config.id_field, config.group_field, *fields])
        for record in records:
            values = {}
            for result in record.constructs.values():
                values.update(result.answers if filled else result.original)
            answers = [values[k] for k in fields]
            writer.writerow(answers if analysis else [record.id, record.group, *answers])
    return path


def display_row(record, straightline_result):
    run, note = straightline_result
    flagged = set(run)
    cells = {}
    details = ["直線作答，待人工確認：" + note] if note else []
    status = "正常"
    for name, result in record.constructs.items():
        details.extend(result.lines or [f"{name}｜全部作答，無異常"])
        details.append("原始作答　" + "、".join(v.strip() or "空白" for v in result.original.values()))
        for key, value in result.answers.items():
            kind = ""
            if key in result.missing:
                kind = "fill" if value else "blank"
                if value:
                    status = "自動補值"
            elif key in flagged:
                kind = "same"
            cells[key] = [value, kind]
    return dict(id=record.id, group=record.group.strip() or "未分組", cells=cells, details="\n".join(details),
                status="待人工確認" if note or record.needs_review else status)


def save_threshold(path, value):
    percent(value)
    tree = ET.parse(path, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    parent = tree.find("survey_check")
    item = parent.find("straightline_threshold_percent")
    if item is None:
        item = ET.SubElement(parent, "straightline_threshold_percent")
    item.text = value
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        target = Path(temp.name)
    try:
        tree.write(target, encoding="utf-8", xml_declaration=True)
        os.replace(target, path)
    finally:
        target.unlink(missing_ok=True)


class Session:
    def __init__(self, root=ROOT, *, test_output=False):
        self.test_output = test_output
        self.root = root
        self.records = []
        self.targets = DEFAULT_TARGETS
        self.version = None
        self.process = None
        self.lock = threading.Lock()
        self.token = secrets.token_urlsafe()

    @property
    def output_dir(self):
        return self.root / ("tests/output" if self.test_output else "result")

    def group_stats(self, chosen):
        """Count selected source rows, including rows hidden by filters."""
        counts = Counter(self.records[i].group.strip() or "未分組" for i in chosen)
        received = Counter(r.group.strip() or "未分組" for r in self.records)
        rows = [("組別", "目標份數", "回收份數", "有效份數", "排除份數", "缺額", "達成率")]
        target_sum = received_sum = valid_sum = 0
        for name, target in self.targets:
            valid = counts[name]
            rate = f"{100 * valid / target:.1f}".removesuffix(".0") + "%" if target else "—"
            rows.append((name, target if target is not None else "—", received[name], valid, received[name] - valid,
                         max(0, target - valid) if target is not None else "—", rate))
            target_sum += target or 0
            received_sum += received[name]
            valid_sum += valid
        rows.append(("總計", target_sum if all(t is not None for _, t in self.targets) else "—", received_sum, valid_sum, "", "", ""))
        return rows

    def load(self, upload):
        config = load_config(self.root / "config.xml")
        limit = percent(config.threshold)
        if upload is None:
            records = load_survey(self.root / config.default_csv, config)
        elif isinstance(upload, Path):
            records = load_survey(upload, config)
        else:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "input.csv"
                path.write_bytes(upload)
                records = load_survey(path, config)
        if not records:
            raise ValueError("CSV 沒有問卷資料")
        self.config, self.records = config, records
        # Ungrouped and grouped surveys can share a config without mixing quotas.
        observed = dict.fromkeys(r.group.strip() or "未分組" for r in records)
        targets = dict(config.group_targets)
        if "未分組" not in observed:
            targets.pop("未分組", None)
        elif len(observed) == 1:
            targets = {"未分組": targets.get("未分組")}
        for name in observed:
            targets.setdefault(name, None)
        self.targets = tuple(targets.items())
        self.version = secrets.token_hex(12)
        return dict(title=("【測試輸出】" if self.test_output else "") + config.gui_title, threshold=config.threshold, name=config.default_csv,
                    constructs=config.constructs, version=self.version, targets=self.targets,
                    fields=[q for c in records[0].constructs.values() for q in c.answers],
                    rows=[display_row(r, straightline(r, limit)) for r in records])

    def action(self, route, data):
        if route == "/poll":
            if not self.process or data.get("job") != self.analysis_path.stem:
                raise ValueError("分析批次已變更，請開啟結果目錄")
            code = self.process.poll()
            if code is None:
                return dict(code=None)
            try:
                result = json.loads(status_path(self.analysis_path).read_text(encoding="utf-8"))
                if result["input"] != str(self.analysis_path):
                    raise ValueError("批次不符")
                if code == 0 and result.get("success"):
                    return dict(code=0, message=result["message"], path=result["path"])
                return dict(code=code or 1, message=result["message"])
            except (OSError, ValueError, KeyError, TypeError):
                return dict(code=code or 1, message=f"未取得本次分析完成證明（程序結束碼 {code}）")
        if not self.version or data.get("version") != self.version:
            raise ValueError("資料已變更，請重新讀取 CSV")
        if route == "/save":
            save_threshold(self.root / "config.xml", data["threshold"])
            return {}
        if route == "/folder":
            folder = self.output_dir
            folder.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                webbrowser.open(folder.as_uri())
            return {}
        indices = sorted(set(data["indices"]))
        if not indices or indices[0] < 0 or indices[-1] >= len(self.records):
            raise ValueError("請勾選有效的問卷")
        if route == "/check":
            limit = percent(data["threshold"])
            reviews = [straightline(record, limit) for record in self.records]
            return dict(hits={i: reviews[i][1] for i in indices if reviews[i][1]},
                        rows=[display_row(record, review) for record, review in zip(self.records, reviews)])
        jobs = {"/export": ("Selected", None), "/pls": ("PLS4", "PLS4_scripts.py"),
                "/openpls": ("OpenPLS", "openpls_analysis.py")}
        if route not in jobs:
            raise ValueError("未知操作")
        prefix, worker = jobs[route]
        if worker and self.process and self.process.poll() is None:
            raise ValueError("腳本執行中")
        path = export_csv(self.output_dir, self.config,
                          [self.records[i] for i in indices], prefix, data["filled"]).resolve()
        outcome = dict(path=str(path), running=False)
        if worker:
            script = self.root / worker
            if not script.is_file():
                outcome["warning"] = f"找不到 {worker}，僅完成 CSV 匯出"
            else:
                try:
                    command = [sys.executable]
                    if route == "/openpls":
                        local = self.root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
                        if local.is_file():
                            command = [str(local), "-E", "-s"]
                    env = os.environ.copy()
                    if route == "/openpls":
                        env["SURVEY_ANSWERS"] = "filled" if data["filled"] else "original"
                    self.process = subprocess.Popen([*command, str(script), str(path)], cwd=self.root, env=env)
                    self.analysis_path = path
                    outcome.update(running=True, job=path.stem)
                except OSError as error:
                    outcome["warning"] = str(error)
        return outcome
