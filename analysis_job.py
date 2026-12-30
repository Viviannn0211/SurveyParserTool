"""Common input contract and per-run completion record for both engines."""
import csv
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from survey_check import load_config

ROOT = Path(__file__).resolve().parent


def model_spec(config_path):
    spec = ET.parse(config_path).getroot().find("analysis")
    if spec is None:
        raise ValueError("缺少 analysis 模型設定")
    settings = spec.attrib
    if [settings.get(k) for k in ("mode", "weighting", "standardized", "initial")] != [
        "A", "PATH", "true", "default"
    ]:
        raise ValueError("模型設定與已核對的 1220 版本不同，請重新確認")
    blocks = {}
    paths = []
    for item in spec.findall("block"):
        name = item.attrib["name"]
        blocks[name] = [f"{name}{i+1}" for i in range(int(item.attrib["count"]))]
        if item.get("to"):
            paths.append((name, item.get("to")))
    if tuple(blocks) != load_config(config_path).constructs:
        raise ValueError("構面與 analysis 設定不同")
    return settings, blocks, paths


def validate(path, blocks):
    expected = {q for items in blocks.values() for q in items}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        header = next(reader, [])
        if len(header) != len(expected) or set(header) != expected:
            raise ValueError(f"分析需要完整 {len(expected)} 題，請核對題項欄名")
        count = 0
        for count, row in enumerate(reader, 1):
            if len(row) != len(header) or not all(v.strip() and math.isfinite(float(v)) for v in row):
                raise ValueError(f"第 {count} 份仍有空白或無效作答，請確認作答版本")
        if not count:
            raise ValueError("沒有樣本")
        return count


def status_path(path):
    """Both the worker and the GUI resolve the same per-run log."""
    if path.parent.name in ("PLS4", "OpenPLS"):
        return path.parent.parent / "logs" / (path.stem + ".status.json")
    return path.with_suffix(".status.json")


def run(analyze):
    path = Path(sys.argv[1]).resolve(strict=True)
    result = {"input": str(path), "success": False, "python": sys.executable}
    try:
        settings, blocks, paths = model_spec(ROOT / "config.xml")
        count = validate(path, blocks)
        result["sample_count"] = count
        output, message = analyze(path, count, settings, blocks, paths, record=result)
        result.update(success=True, path=str(output), message=message)
    except Exception as exc:
        result["message"] = f"{type(exc).__name__}：{exc}"
    log = status_path(path)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return 0 if result["success"] else 1
