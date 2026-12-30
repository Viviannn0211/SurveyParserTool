"""Launch the local survey review page."""

import argparse

from GUI.web_gui import run_web


def main():
    parser = argparse.ArgumentParser(description="在預設瀏覽器開啟問卷檢核")
    parser.add_argument("--web", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--test-output", action="store_true", help="將測試輸出存到 tests/output/")
    args = parser.parse_args()
    run_web(test_output=args.test_output)


if __name__ == "__main__":
    main()
