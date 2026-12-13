"""Questionnaire interface launcher. Run python gui.py to choose a mode."""

import argparse
import subprocess
import sys
import threading
import webbrowser
from importlib.util import find_spec
from pathlib import Path

from GUI.session import Session


def launcher():
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.title("問卷檢核｜啟動器")
    root.configure(bg="#edf3fa")
    root.resizable(False, False)
    root.option_add("*Font", "{Microsoft JhengHei} 11")
    header = tk.Frame(root, bg="#112f53", padx=26, pady=20)
    header.pack(fill="x")
    tk.Label(
        header, text="問卷檢核", font=("Microsoft JhengHei", 20, "bold"), fg="white", bg="#112f53"
    ).pack(anchor="w")
    tk.Label(header, text="選擇開啟模式", fg="#c1dcfa", bg="#112f53").pack(anchor="w")
    box = tk.Frame(root, bg="#edf3fa", padx=22, pady=14)
    box.pack(fill="both")
    server = None
    process = None
    status = tk.StringVar(value="三種模式共用 config.xml，勾選狀態各自獨立。")

    def open_tk():
        from GUI.tk_gui import Window

        child = tk.Toplevel(root)
        try:
            child.app = Window(child, Session())
        except Exception:
            child.destroy()
            raise
        root.withdraw()

        def close():
            child.destroy()
            root.deiconify()

        child.protocol("WM_DELETE_WINDOW", close)

    def watch():
        code = process.poll()
        if code is None:
            root.after(350, watch)
        else:
            root.deiconify()
            status.set("Qt 已關閉" if code == 0 else "Qt 啟動失敗，請檢查終端機訊息。")

    def open_qt():
        nonlocal process
        try:
            process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--desktop"])
        except OSError as exc:
            messagebox.showerror("無法啟動 Qt", str(exc))
            return
        root.withdraw()
        watch()

    def open_web():
        nonlocal server
        from GUI.web_gui import create_server

        if server is None:
            server = create_server()
            threading.Thread(target=server.serve_forever, daemon=True).start()
        if not webbrowser.open(server.url):
            root.clipboard_clear()
            root.clipboard_append(server.url)
            status.set("網址已複製，請貼至瀏覽器。")
        else:
            status.set("本機服務已啟動。關閉啟動器會停止瀏覽器服務。")

    def close_launcher():
        if server:
            server.shutdown()
            server.server_close()
        root.destroy()

    qt = next((name for name in ("PySide6", "PyQt5") if find_spec(name)), None)
    for name, description, command in [
        ("Tkinter", "Python 內建桌面介面", open_tk),
        ("Qt", qt or "此環境未安裝 PySide6 或 PyQt5", open_qt if qt else None),
        ("瀏覽器", "使用本機預設瀏覽器", open_web),
    ]:
        tk.Button(
            box,
            text=f"{name:<12}  {description}",
            command=command,
            state="normal" if command else "disabled",
            anchor="w",
            width=44,
            padx=18,
            pady=14,
            relief="flat",
            bd=0,
            fg="#163d69",
            bg="white",
            activebackground="#d6e9ff",
            cursor="hand2" if command else "",
        ).pack(fill="x", pady=5)
    tk.Label(box, textvariable=status, bg="#edf3fa", fg="#47617d", pady=8).pack(anchor="w")
    root.protocol("WM_DELETE_WINDOW", close_launcher)
    root.update_idletasks()
    root.geometry(
        f"+{(root.winfo_screenwidth()-root.winfo_width())//2}+"
        f"{(root.winfo_screenheight()-root.winfo_height())//2}"
    )
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="問卷檢核介面選擇")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--tk", "--tkinter", action="store_true", help="Tkinter 桌面版")
    modes.add_argument("--desktop", "--qt", action="store_true", help="Qt 桌面版")
    modes.add_argument("--web", action="store_true", help="本機瀏覽器")
    args = parser.parse_args()
    if args.web:
        from GUI.web_gui import run_web

        return run_web()
    if args.desktop:
        if not (find_spec("PySide6") or find_spec("PyQt5")):
            parser.error("目前 Python 沒有 PySide6 或 PyQt5")
        from GUI.desktop_gui import run

        return run(Session())
    try:
        import tkinter as tk
    except ImportError:
        parser.error("請使用含 Tkinter 的 Python，或用 --web 開啟瀏覽器版")
    try:
        if args.tk:
            from GUI.tk_gui import Window

            root = tk.Tk()
            root.app = Window(root, Session())
            root.mainloop()
        else:
            launcher()
    except tk.TclError as error:
        parser.error(f"Tkinter 錯誤：{error}。可使用 --web 開啟瀏覽器版。")


if __name__ == "__main__":
    sys.exit(main())
