import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

CONSTRUCT_SIZES = {
    "SUE": 8, "TE": 6, "AE": 5, "VI": 5,
    "BE": 5, "SP": 5, "IE": 5, "PI": 8,
}
QUESTIONNAIRE_CONSTRUCTS = {
    name: [f"{name}{number}" for number in range(1, count + 1)]
    for name, count in CONSTRUCT_SIZES.items()
}
TEST_CONSTRUCTS = {"構念 A": [f"Q{number}" for number in range(1, 7)]}


def check_construct(row, name, questions):
    answers = {question: row[question].strip() for question in questions}
    answered = [Decimal(answer) for answer in answers.values() if answer]
    missing = [question for question, answer in answers.items() if not answer]
    if not missing:
        if len(set(answered)) == 1:
            lines = [
                f"  {name}｜已答 {len(answered)}/{len(questions)} 題",
                f"    原因：同一構念全選相同答案（均為 {answered[0]} 分）---->待人工確認",
            ]
            return lines, True
        return [], False

    answered_count = len(answered)
    total_questions = len(questions)
    missing_questions = "、".join(missing)
    lines = [
        f"  {name}｜已答 {answered_count}/{total_questions} 題，"
        f"漏填題項:{missing_questions}"
    ]
    if answered_count * 2 <= total_questions:
        lines.append("    漏填題項保留空白---->待人工確認")
        return lines, True

    average = sum(answered) / answered_count
    fill_value = average.to_integral_value(rounding=ROUND_HALF_UP)
    for question in missing:
        answers[question] = str(fill_value)

    lines.append(f"    平均 {average:.2f}，{missing_questions} 各補 {fill_value} 分")
    lines.append("    補值後：" + "、".join(answers.values()))
    return lines, False


def main():
    csv_path = Path(input("請貼上問卷 CSV 的完整路徑：").strip().strip('"'))
    if not csv_path.is_file():
        print(f"找不到 CSV 檔案：{csv_path}")
        return

    with csv_path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []

        if "response_id" in fields:
            id_field, constructs = "response_id", TEST_CONSTRUCTS
        else:
            id_field, constructs = "id", QUESTIONNAIRE_CONSTRUCTS

        required = [id_field, "group"]
        for questions in constructs.values():
            required.extend(questions)
        missing_columns = [column for column in required if column not in fields]
        if missing_columns:
            print("CSV 缺少欄位：" + "、".join(missing_columns))
            return

        found_findings = False
        for row in reader:
            details = []
            for name, questions in constructs.items():
                lines, _ = check_construct(row, name, questions)
                details.extend(lines)

            if details:
                found_findings = True
                print(f"\n作答編號 {row[id_field]}｜組別 {row['group']}")
                print("\n".join(details))

        if not found_findings:
            print("檢核完成，未發現漏填或同一構念全選相同答案。")


if __name__ == "__main__":
    main()

