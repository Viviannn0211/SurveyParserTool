"""OpenPLS Engine worker. Accepts the exact exported item-only CSV."""
import os
from pathlib import Path
import subprocess
import sys

from analysis_job import ROOT, run


MISSING_LIBRARIES = 78

# A venv backed by Conda needs the base interpreter's native libraries.
if os.name == "nt":
    dll_dir = Path(sys.base_prefix) / "Library" / "bin"
    if dll_dir.is_dir():
        os.environ["PATH"] = str(dll_dir) + os.pathsep + os.environ.get("PATH", "")
        _dll_handle = os.add_dll_directory(str(dll_dir))


def libraries():
    import pandas as pd
    import numpy as np
    import openpls.config as c
    from openpls import Plspm
    from openpls.mode import Mode
    from openpls.scheme import Scheme
    return pd, np, c, Plspm, Mode, Scheme


def alternate_pythons():
    home = Path.home()
    if os.name == "nt":
        yield ROOT / ".venv" / "Scripts" / "python.exe"
        for name in ("anaconda3", "miniconda3"):
            yield home / name / "python.exe"
    else:
        yield ROOT / ".venv" / "bin" / "python"


def main():
    # Only the worker that actually runs the job writes the status file.
    try:
        libraries()
    except (ImportError, OSError) as exc:
        if "--candidate" in sys.argv[2:]:
            print(exc, file=sys.stderr)
            return MISSING_LIBRARIES
        failures = [f"{sys.executable}：{exc}"]
        for exe in alternate_pythons():
            if exe == Path(sys.executable) or not exe.is_file():
                continue
            env = os.environ.copy()
            env.pop("PYTHONHOME", None)
            env.pop("PYTHONPATH", None)
            if os.name == "nt":
                env["PATH"] = str(exe.parent / "Library" / "bin") + os.pathsep + env.get("PATH", "")
            try:
                job = subprocess.run([exe, "-E", "-s", "-X", "utf8", Path(__file__).resolve(),
                                      sys.argv[1], "--candidate"], env=env,
                                     stderr=subprocess.PIPE, encoding="utf8", errors="replace")
            except OSError as error:
                failures.append(f"{exe}：{error}")
                continue
            if job.returncode != MISSING_LIBRARIES:
                return job.returncode
            failures.append(f"{exe}：{(job.stderr or '').strip()[-600:]}")

        def unavailable(*args, **kwargs):
            raise RuntimeError("OpenPLS 套件載入失敗，請核對以下環境並安裝 requirements.txt。"
                               + " ｜ ".join(failures))
        return run(unavailable)
    return run(analyze)


def analyze(path, count, settings, blocks, paths, *, record=None):
    from importlib.metadata import version
    from openpls_report import bootstrap_settings, path_table, write_report

    if record is None:
        record = {}
    record.update(engine=version("openpls-engine"), paths=paths, blocks=blocks,
                  answer_version=os.environ.get("SURVEY_ANSWERS", "unknown"))
    stats = record["bootstrap"] = bootstrap_settings(settings)
    try:
        pd, np, c, Plspm, Mode, Scheme = libraries()
    except (ImportError, OSError) as exc:
        raise RuntimeError(
            f'找不到可用的 OpenPLS 環境。請在專案目錄以 PowerShell 執行 & "{sys.executable}" '
            f'-m pip install -r requirements.txt。{exc}'
        ) from exc
    data = pd.read_csv(path, encoding="utf-8-sig", dtype=float)
    if len(data) != count or data.isna().any().any():
        raise ValueError("讀取後樣本數不同或有遺漏值")
    constants = data.columns[data.nunique() < 2]
    if len(constants):
        raise ValueError("樣本不足或題項無變異：" + "、".join(constants))
    structure = c.Structure()
    for source, target in paths:
        structure.add_path([source], [target])
    model = c.Config(structure.path(), scaled=True)
    for name, items in blocks.items():
        model.add_lv(name, Mode.A, *(c.MV(q) for q in items))
    def estimate(sample):
        return Plspm(sample, model, Scheme.PATH, iterations=3000, tolerance=1e-7)

    try:
        fit = estimate(data)
    except Exception as exc:
        stats["unavailable"] = {f"{a} → {b}": ["O", "M", "STDEV", "T", "p"] for a, b in paths}
        raise RuntimeError(f"原始 PLS-SEM 無法估計，所有路徑統計量均無法取得。{exc}") from exc
    names = list(blocks)
    metrics = fit.report().reliability().loc[names, ["cronbach_alpha", "rho_a", "rho_c", "ave"]]
    metrics.columns = ["Cronbach's α", "rho_A", "rho_C", "AVE"]
    htmt = fit.htmt().matrix().loc[names, names]
    off_diag = ~np.eye(len(names), dtype=bool)
    if not (np.isfinite(metrics.to_numpy(dtype=float)).all() and
            np.isfinite(htmt.to_numpy(dtype=float)[off_diag]).all()):
        raise ValueError("信效度或 HTMT 指標未完整產生")
    folder = path.with_suffix("")
    folder.mkdir()
    rows, errors = path_table(data, fit, estimate, paths, stats)
    report = folder / "OpenPLS_report.xlsx"
    write_report(report, metrics, htmt, rows, stats)
    if errors:
        record["partial_report"] = str(report)
        raise RuntimeError("、".join(errors) + "。無法取得的統計量已標示於 " + str(report))
    done, requested = stats["successful"], stats["iterations"]
    return report, (f"OpenPLS 分析完成（Python {sys.version.split()[0]}），{count} 筆，"
                    f"{len(names)} 構面，Bootstrap 成功 {done}/{requested} 次。")


if __name__ == "__main__":
    sys.exit(main())
