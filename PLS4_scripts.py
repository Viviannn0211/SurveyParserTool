"""Run the existing SmartPLS model on the CSV supplied by Session."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from analysis_job import ROOT, run


def compile_driver(folder):
    dotnet = Path(os.environ["WINDIR"]) / "Microsoft.NET"
    for arch in ("Framework64", "Framework"):
        base = dotnet / arch / "v4.0.30319"
        if (base / "csc.exe").is_file():
            break
    else:
        raise RuntimeError("需要 Windows .NET Framework 4 的 C# 編譯器")
    exe = folder / "SmartPlsDriver.exe"
    refs = ["UIAutomationClient", "UIAutomationTypes", "WindowsBase"]
    command = [base / "csc.exe", "/nologo", "/utf8output", f"/out:{exe}",
               *(f"/reference:{base / 'WPF' / (name + '.dll')}" for name in refs),
               ROOT / "GUI" / "SmartPlsDriver.cs"]
    build = subprocess.run(command, capture_output=True, timeout=30)
    if build.returncode:
        raise RuntimeError((build.stdout + build.stderr).decode("utf-8", "replace"))
    return exe


def analyze(path, count, settings, blocks, paths, *, record=None):
    if sys.platform != "win32":
        raise RuntimeError("SmartPLS 自動操作需要 Windows 互動桌面")
    workspace = (ROOT / settings["workspace"]).resolve()
    project, model = settings["project"], settings["model"]
    directory = workspace / project
    if not (workspace / ".smartpls4workspace").exists():
        raise FileNotFoundError(f"請確認 SmartPLS 工作區 {workspace}")
    if not (directory / f"{model}.splsm").is_file():
        raise FileNotFoundError(f"找不到專案 {project} 的模型 {model}")
    if (directory / f"{path.stem}.txt").exists():
        raise FileExistsError("SmartPLS 已有同名資料集，請重新匯出")
    with tempfile.TemporaryDirectory() as folder:
        exe = compile_driver(Path(folder))
        try:
            result = subprocess.run([exe, workspace, project, model, path, str(count)],
                                    capture_output=True, encoding="utf-8", errors="replace", timeout=180)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("等待 SmartPLS 視窗或報告逾時，請檢查前景視窗") from exc
        if result.returncode or result.stdout.strip() != "REPORT " + path.stem:
            raise RuntimeError(result.stderr.strip() or "未確認本次 SmartPLS 報告")
    return path, f"SmartPLS 已顯示 PLS-SEM 報告，模型 {model}，{count} 筆。輸入檔"


if __name__ == "__main__":
    sys.exit(run(analyze))
