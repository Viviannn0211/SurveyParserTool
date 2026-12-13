import csv
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import webbrowser
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

from collections import Counter

from survey_check import DEFAULT_TARGETS, load_config, load_survey

ROOT = Path(__file__).resolve().parent.parent


def percent(value):
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError("請輸入 0 至 100 的百分比") from None
    if not number.is_finite() or not 0 <= number <= 100:
        raise ValueError("請輸入 0 至 100 的百分比")
    return number


def straightline(record, threshold):
    original = {k: v.strip() for c in record.constructs.values() for k, v in c.original.items()}
    fields = record.question_order
    previous = None
    length = longest = end = 0
    for i, key in enumerate(fields):
        score = Decimal(original[key]) if original[key] else None
        length = 0 if score is None else length + 1 if previous == score else 1
        previous = score
        if length > longest:
            longest, end = length, i
    if longest >= 2 and longest * 100 > threshold * len(fields):
        return (f"{fields[end-longest+1]}–{fields[end]}，{longest}/{len(fields)} 題"
                f"（{longest/len(fields):.2%}），門檻 {threshold}%")


def export_csv(folder, config, records, pls, filled):
    if not records:
        raise ValueError("請先勾選問卷")
    folder.mkdir(exist_ok=True, parents=True)
    prefix = "PLS4" if pls else "Selected"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = folder / f"{prefix}_{timestamp}.csv"
    fields = records[0].question_order
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([config.id_field, config.group_field, *fields])
        for record in records:
            values = {}
            for result in record.constructs.values():
                values.update(result.answers if filled else result.original)
            writer.writerow([record.id, record.group, *(values[k] for k in fields)])
    return path


def display_row(record):
    cells = {}
    details = []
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
            elif result.needs_review and not result.missing:
                kind = "same"
            cells[key] = [value, kind]
    return dict(id=record.id, group=record.group, cells=cells, details="\n".join(details),
                status="待人工確認" if record.needs_review else status)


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
    def __init__(self, root=ROOT):
        self.root = root
        self.records = []
        self.targets = DEFAULT_TARGETS
        self.version = None
        self.process = None
        self.lock = threading.Lock()
        self.token = secrets.token_urlsafe()

    def group_stats(self, chosen):
        """Count selected source rows, including rows hidden by filters."""
        counts = Counter(self.records[i].group.strip() for i in chosen)
        received = Counter(r.group.strip() for r in self.records)
        rows = [("組別", "目標份數", "回收份數", "有效份數", "排除份數", "缺額", "達成率")]
        target_sum = received_sum = valid_sum = 0
        for name, target in self.targets:
            valid = counts[name]
            rate = f"{100 * valid / target:.1f}".removesuffix(".0") + "%" if target else "—"
            rows.append((name, target, received[name], valid, received[name] - valid,
                         max(0, target - valid), rate))
            target_sum += target
            received_sum += received[name]
            valid_sum += valid
        rows.append(("總計", target_sum, received_sum, valid_sum, "", "", ""))
        return rows

    def load(self, upload):
        config = load_config(self.root / "config.xml")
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
        self.targets = config.group_targets
        self.version = secrets.token_hex(12)
        return dict(title=config.gui_title, threshold=config.threshold, name=config.default_csv,
                    constructs=config.constructs, version=self.version, targets=self.targets,
                    fields=[q for c in records[0].constructs.values() for q in c.answers],
                    rows=[display_row(r) for r in records])

    def action(self, route, data):
        if route == "/poll" and self.process:
            return dict(code=self.process.poll())
        if not self.version or data.get("version") != self.version:
            raise ValueError("資料已變更，請重新讀取 CSV")
        if route == "/save":
            save_threshold(self.root / "config.xml", data["threshold"])
            return {}
        if route == "/folder":
            folder = self.root / "result"
            folder.mkdir(exist_ok=True)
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
            return dict(hits={i: note for i in indices
                              if (note := straightline(self.records[i], limit))})
        if route not in ("/export", "/pls"):
            raise ValueError("未知操作")
        pls = route == "/pls"
        if pls and self.process and self.process.poll() is None:
            raise ValueError("腳本執行中")
        path = export_csv(self.root / "result", self.config,
                          [self.records[i] for i in indices], pls, data["filled"])
        outcome = dict(path=str(path), running=False)
        if pls:
            script = self.root / "PLS4_scripts.py"
            if not script.is_file():
                outcome["warning"] = "找不到 PLS4_scripts.py，僅完成 CSV 匯出"
            else:
                try:
                    self.process = subprocess.Popen([sys.executable, str(script), str(path)],
                                                    cwd=self.root)
                    outcome["running"] = True
                except OSError as error:
                    outcome["warning"] = str(error)
        return outcome
