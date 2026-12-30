import csv
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name("config.xml")
DEFAULT_TARGETS = tuple((group, 40) for group in "ABCD")


@dataclass(frozen=True)
class Config:
    id_field: str
    group_field: str
    constructs: tuple[str, ...]
    gui_title: str
    threshold: str = "50"
    default_csv: str = "csv/survey_test.csv"
    group_targets: tuple[tuple[str, int], ...] = DEFAULT_TARGETS


def load_config(path=CONFIG_PATH):
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise ValueError(f"{path} XML 格式錯誤：{error}") from error

    def required(name):
        value = root.findtext(f"survey_check/{name}", "").strip()
        if not value:
            raise ValueError(f"{path} 缺少設定或內容空白：{name}")
        return value

    prefixes = tuple(item.strip() for item in required("constructs").split(","))
    if not all(prefixes) or len(set(prefixes)) != len(prefixes):
        raise ValueError("constructs 不可含空白項目或重複名稱")
    targets = {}
    for item in root.findall("group_targets/group"):
        name = item.get("name", "").strip()
        target = item.get("target", "").strip()
        if not name or name in targets or not target.isdecimal():
            raise ValueError("group_targets 需提供不重複的組別名稱及非負整數目標")
        targets[name] = int(target)
    return Config(required("id_field"), required("group_field"), prefixes,
                  root.findtext("gui/title", "問卷檢核").strip(),
                  root.findtext("survey_check/straightline_threshold_percent", "50").strip(),
                  root.findtext("gui/default_csv", "csv/survey_test.csv").strip(),
                  tuple(targets.items()) or DEFAULT_TARGETS)


def select_questions(fields, config):
    expected = [config.id_field, config.group_field]
    if fields[:2] != expected:
        raise ValueError(f"CSV 前兩欄應依序為 {expected}，實際為 {fields[:2]}")
    if len(fields) != len(set(fields)):
        raise ValueError("CSV 欄名不可重複")

    questions = {name: [] for name in config.constructs}
    for field in fields[2:]:
        matches = [name for name in questions
                   if re.fullmatch(re.escape(name) + r"[0-9]+", field)]
        if len(matches) > 1:
            raise ValueError(f"題項 {field} 同時符合多個構念：{matches}")
        if matches:
            questions[matches[0]].append(field)
    missing = [name for name, items in questions.items() if not items]
    if missing:
        raise ValueError("CSV 找不到對應題項的構念：" + "、".join(missing))
    return questions


@dataclass
class ConstructResult:
    original: dict[str, str]
    answers: dict[str, str]
    missing: list[str]
    lines: list[str]
    needs_review: bool


@dataclass
class SurveyRecord:
    id: str
    group: str
    constructs: dict[str, ConstructResult]
    question_order: tuple[str, ...] = ()

    @property
    def needs_review(self):
        return any(result.needs_review for result in self.constructs.values())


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
        run = fields[end - longest + 1:end + 1]
        note = (f"{run[0]}–{run[-1]}，{longest}/{len(fields)} 題"
                f"（{longest/len(fields):.2%}），門檻 {threshold}%")
        return run, note
    return (), ""


def check_construct(row, name, questions):
    original = {key: row[key] for key in questions}
    answers = {key: value.strip() for key, value in original.items()}
    missing = [key for key, value in answers.items() if not value]
    answered = []
    for key, value in answers.items():
        if not value:
            continue
        try:
            score = Decimal(value)
        except InvalidOperation:
            raise ValueError(f"{key} 的作答不是數字") from None
        if not score.is_finite():
            raise ValueError(f"{key} 的作答必須是有限數字")
        answered.append(score)

    count = len(answered)
    total = len(questions)
    lines = []
    result = ConstructResult(original, answers, missing, lines, False)
    heading = f"  {name}｜已答 {count}/{total} 題"
    if not missing:
        return result

    names = "、".join(missing)
    lines.append(f"{heading}，漏填題項：{names}")
    if count * 2 <= total:
        lines.append("    漏填題項保留空白，待人工確認")
        result.needs_review = True
    else:
        average = sum(answered) / count
        fill = average.to_integral_value(rounding=ROUND_HALF_UP)
        for key in missing:
            answers[key] = str(fill)
        lines.append(f"    平均 {average:.2f}，{names} 各補 {fill} 分")
        lines.append("    補值後：" + "、".join(answers.values()))
    return result


def load_survey(csv_path, config=None):
    """依 CSV 原始順序回傳所有問卷，只檢核設定指定的構念。"""
    if config is None:
        config = load_config()
    records = []
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        questions = select_questions(reader.fieldnames or [], config)
        selected = {q for items in questions.values() for q in items}
        order = tuple(q for q in reader.fieldnames if q in selected)
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"CSV 第 {reader.line_num} 行欄位數與標題不符")
            try:
                results = {name: check_construct(row, name, items)
                           for name, items in questions.items()}
            except ValueError as error:
                raise ValueError(f"CSV 第 {reader.line_num} 行：{error}") from error
            records.append(SurveyRecord(row[config.id_field], row[config.group_field], results, order))
    return records


def main():
    csv_path = input("請貼上問卷 CSV 的路徑：").strip().strip('"')
    try:
        config = load_config()
        threshold = percent(config.threshold)
        records = load_survey(csv_path, config)
    except (OSError, ValueError, csv.Error) as error:
        raise SystemExit(f"讀取失敗：{error}") from error

    found = False
    for record in records:
        details = [line for result in record.constructs.values() for line in result.lines]
        _, note = straightline(record, threshold)
        if note:
            details.append("  直線作答，待人工確認：" + note)
        if details:
            found = True
            print(f"\n作答編號 {record.id}｜組別 {record.group}")
            print("\n".join(details))
    if not found:
        print("檢核完成，未發現漏填或超過門檻的直線作答。")


if __name__ == "__main__":
    main()
