"""Tkinter questionnaire review window."""

import csv
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from xml.etree.ElementTree import ParseError

NAVY = "#123459"
BG = "#eef3f9"
INK = "#183957"
BLUE = "#175fb9"
TEAL = "#07776a"
STATES = ("正常", "自動補值", "待人工確認")
FONT = ("Microsoft JhengHei", 10)


def button(frame, text, command, color=None):
    item = tk.Button(
        frame,
        text=text,
        command=command,
        relief="flat",
        bd=0,
        font=FONT,
        padx=10,
        pady=6,
        bg=color or "white",
        fg="white" if color else INK,
        activebackground="#d8eaff",
        disabledforeground="#8b9cb0",
        cursor="hand2",
    )
    item.pack(side="left", padx=(0, 6))
    return item


class Window:
    def __init__(self, root, session):
        self.root = root
        self.session = session
        self.rows = []
        self.fields = []
        self.chosen = set()
        self.notes = {}
        self.path = self.sort_col = None
        self.desc = False
        self.running = False
        root.title("問卷檢核 · Tkinter")
        root.configure(bg=BG)
        width = min(1340, root.winfo_screenwidth() - 40)
        height = min(850, root.winfo_screenheight() - 85)
        root.geometry(f"{width}x{height}")
        root.minsize(920, 590)
        root.option_add("*Font", "{Microsoft JhengHei} 10")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            "Treeview",
            font=FONT,
            rowheight=33,
            background="white",
            fieldbackground="white",
            foreground=INK,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            font=(*FONT, "bold"),
            background="#e1ebf7",
            foreground=INK,
            padding=7,
            relief="flat",
        )
        style.map("Treeview", background=[("selected", "#cde4ff")], foreground=[("selected", INK)])
        style.configure("TNotebook.Tab", padding=(12, 5), font=FONT)
        style.map(
            "TNotebook.Tab", background=[("selected", "white")], foreground=[("selected", BLUE)]
        )
        top = tk.Frame(root, bg=NAVY, padx=16, pady=11)
        top.pack(fill="x")
        self.title = tk.Label(top, fg="white", bg=NAVY, font=(*FONT[:1], 15, "bold"))
        self.title.pack(side="left")
        files = tk.Frame(top, bg=NAVY)
        files.pack(side="right")
        button(files, "選擇 CSV", self.browse)
        button(files, "重新讀取", lambda: self.reload(self.path))
        button(files, "預設檔案", lambda: self.reload(None))
        self.source = tk.Label(top, fg="#d1e7ff", bg=NAVY, anchor="w", padx=15)
        self.source.pack(side="left", fill="x", expand=True)
        self.cards = []
        bar = self.line()
        for i, color in enumerate((BLUE, TEAL, "#a35c09", "#b3334e", "#6744a6")):
            card = tk.Label(
                bar,
                bg="white",
                fg=color,
                font=("Microsoft JhengHei", 11, "bold"),
                padx=4,
                pady=4,
            )
            card.grid(row=0, column=i, sticky="nsew", padx=4)
            bar.columnconfigure(i, weight=1, uniform="counts")
            self.cards.append(card)
        self.quota = tk.Frame(bar, bg="white", padx=6, pady=3)
        self.quota.grid(row=0, column=len(self.cards), sticky="nsew", padx=4)
        self.quota_cells = []

        filters = self.line()
        self.search = tk.StringVar(root)
        tk.Label(filters, text="編號", bg=BG, fg=INK).pack(side="left")
        ttk.Entry(filters, textvariable=self.search, width=15).pack(side="left", padx=5, ipady=4)
        self.group = self.combo(filters, ["全部組別"])
        self.state = self.combo(filters, ["全部狀態", *STATES])
        button(filters, "清除篩選", self.clear)
        self.summary = tk.Label(filters, bg=BG, fg=INK)
        self.summary.pack(side="right")
        bulk = self.line()
        for i, text in enumerate(
            ("全選", "取消全選", "反向選取", "排除待確認問卷", "還原預設勾選")
        ):
            button(bulk, text, lambda n=i: self.bulk(n))
        limit = self.line()
        self.threshold = tk.StringVar(root)
        tk.Label(limit, text="直線作答門檻", bg=BG, fg=INK).pack(side="left")
        ttk.Entry(limit, width=7, textvariable=self.threshold).pack(side="left", padx=5, ipady=4)
        tk.Label(limit, text="%", bg=BG, fg=INK).pack(side="left", padx=(0, 8))
        self.save_button = button(limit, "儲存預設值", self.save)
        self.check_button = button(limit, "檢查直線作答", self.check, TEAL)
        tk.Label(limit, text="檢查與匯出包含所有已勾選問卷", bg=BG, fg="#4b6682").pack(side="left")

        self.notice = tk.Label(root, bg=BG, fg=INK, anchor="w", padx=16, pady=5)
        self.notice.pack(side="bottom", fill="x")
        footer = self.line(side="bottom")
        self.mode = self.combo(footer, ["補值後作答", "原始作答"])
        self.export_button = button(footer, "匯出勾選資料", lambda: self.export(False))
        button(footer, "開啟結果", lambda: self.action("/folder"))
        self.pls_button = button(footer, "Start Analysis-PLS 4", lambda: self.export(True), BLUE)
        button(footer, "Start Analysis-OpenPLSEngine", None).configure(state="disabled")

        split = ttk.Panedwindow(root, orient="vertical")
        split.pack(fill="both", expand=True, padx=15, pady=10)
        grid = tk.Frame(split, bg="white", height=310)
        split.add(grid, weight=3)
        grid.rowconfigure(0, weight=1)
        grid.columnconfigure(0, weight=1)
        self.table = ttk.Treeview(grid, show="headings", selectmode="browse", height=7)
        self.table.grid(row=0, column=0, sticky="nsew")
        for direction in ("x", "y"):
            horizontal = direction == "x"
            scroll = ttk.Scrollbar(
                grid,
                orient="horizontal" if horizontal else "vertical",
                command=getattr(self.table, direction + "view"),
            )
            scroll.grid(
                row=int(horizontal), column=int(not horizontal), sticky="ew" if horizontal else "ns"
            )
            self.table.configure(**{direction + "scrollcommand": scroll.set})
        self.table.tag_configure(STATES[1], background="#fff6e4")
        self.table.tag_configure(STATES[2], background="#ffedf0")
        self.table.bind("<Button-1>", self.click)
        self.table.bind("<space>", self.toggle_current)
        self.table.bind("<<TreeviewSelect>>", self.detail)
        self.tabs = ttk.Notebook(split)
        split.add(self.tabs, weight=1)
        self.panels = []
        for caption in ("檢核詳細資訊", "執行紀錄", "分析與匯出"):
            frame = ttk.Frame(self.tabs)
            panel = tk.Text(
                frame,
                wrap="word",
                font=FONT,
                height=5,
                relief="flat",
                fg=INK,
                padx=12,
                pady=6,
                state="disabled",
                spacing3=3,
            )
            scrollbar = ttk.Scrollbar(frame, command=panel.yview)
            panel.configure(yscrollcommand=scrollbar.set)
            scrollbar.pack(side="right", fill="y")
            panel.pack(fill="both", expand=True)
            self.tabs.add(frame, text=caption)
            self.panels.append(panel)
        self.search.trace_add("write", lambda *_: self.render())
        for combo in (self.group, self.state):
            combo.bind("<<ComboboxSelected>>", lambda _: self.render())
        self.stats()
        self.load(None)

    def line(self, side="top"):
        frame = tk.Frame(self.root, bg=BG)
        frame.pack(side=side, fill="x", padx=14, pady=(8, 0))
        return frame

    @staticmethod
    def combo(frame, values):
        box = ttk.Combobox(frame, state="readonly", values=values, width=12, font=FONT)
        box.current(0)
        box.pack(side="left", padx=(0, 6), ipady=4)
        return box

    def output(self, index, text):
        panel = self.panels[index]
        panel.configure(state="normal")
        if index == 0:
            panel.delete("1.0", "end")
        panel.insert("end", text + "\n")
        panel.see("end" if index else "1.0")
        panel.configure(state="disabled")

    def report(self, text, result=False):
        self.notice.configure(text=text)
        entry = datetime.now().strftime("%H:%M:%S  ") + text
        self.output(1, entry)
        if result:
            self.output(2, entry)
            self.tabs.select(2)

    def browse(self):
        path = filedialog.askopenfilename(
            parent=self.root,
            initialdir=self.session.root,
            filetypes=[("CSV", "*.csv"), ("所有檔案", "*.*")],
        )
        if path:
            self.reload(Path(path))

    def reload(self, path):
        if not self.rows or messagebox.askyesno(
            "重新讀取", "將重設勾選與門檻，是否繼續？", parent=self.root
        ):
            self.load(path)

    def load(self, path):
        try:
            data = self.session.load(path)
        except (OSError, ValueError, csv.Error) as error:
            self.report(str(error))
            self.tabs.select(1)
            return
        self.path = path
        self.title.configure(text=data["title"])
        self.root.title(data["title"] + " · Tkinter")
        self.source.configure(
            text=Path(path or data["name"]).name + "　 /　" + "、".join(data["constructs"])
        )
        self.rows = data["rows"]
        self.fields = data["fields"]
        self.notes = {}
        self.sort_col = None
        self.table.delete(*self.table.get_children())
        self.chosen = self.defaults()
        self.threshold.set(data["threshold"])
        self.groups = sorted({r["group"] for r in self.rows})
        self.group.configure(values=["全部組別", *(g or "未分組" for g in self.groups)])
        self.headers = ["勾選", "編號", "組別", "檢核狀態", *self.fields]
        cols = [f"c{i}" for i in range(len(self.headers))]
        self.table.configure(columns=cols)
        for i, col in enumerate(cols):
            width = [68, 135, 100, 138][i] if i < 4 else max(72, len(self.headers[i]) * 11 + 32)
            self.table.column(col, width=width, minwidth=width, anchor="center", stretch=i >= 4)
            self.table.heading(col, text=self.headers[i], command=lambda j=i: self.sort(j))
        self.clear()
        self.tabs.select(0)
        self.report(
            f"已載入 {len(self.rows)} 份問卷　｜　點擊勾選欄或按空白鍵切換　｜　* 補值　— 漏答　! 同分"
        )

    def defaults(self):
        return {i for i, r in enumerate(self.rows) if r["status"] != STATES[2]}

    def clear(self):
        self.group.current(0)
        self.state.current(0)
        self.search.set("")

    def sort(self, col):
        self.desc = not self.desc if self.sort_col == col else False
        self.sort_col = col
        self.render()

    def key(self, i):
        col = self.sort_col
        r = self.rows[i]
        if col < 4:
            return (i in self.chosen, r["id"], r["group"], r["status"])[col]
        value = r["cells"][self.fields[col - 4]][0]
        return float(value) if value else float("-inf")

    def render(self):
        if not self.rows:
            return
        needle = self.search.get().strip().casefold()
        g = self.group.current()
        s = self.state.current()
        visible = [
            i
            for i, r in enumerate(self.rows)
            if needle in r["id"].casefold()
            and (not g or r["group"] == self.groups[g - 1])
            and (not s or r["status"] == STATES[s - 1])
        ]
        if self.sort_col is not None:
            visible.sort(key=self.key, reverse=self.desc)
        for j, label in enumerate(self.headers):
            arrow = (" ↓" if self.desc else " ↑") if self.sort_col == j else ""
            self.table.heading(f"c{j}", text=label + arrow)
        current = self.table.focus()
        self.table.delete(*self.table.get_children())
        for i in visible:
            row = self.rows[i]
            values = ["☑" if i in self.chosen else "☐", row["id"], row["group"], row["status"]]
            for key in self.fields:
                value, kind = row["cells"][key]
                values.append((value or "—") + {"fill": "*", "same": "!"}.get(kind, ""))
            self.table.insert("", "end", iid=str(i), values=values, tags=(row["status"],))
        if visible:
            target = current if current and self.table.exists(current) else str(visible[0])
            self.table.focus(target)
            self.table.selection_set(target)
        self.stats()
        self.detail()

    def update_quota(self):
        rows = self.session.group_stats(self.chosen)
        if len(self.quota_cells) != len(rows):
            for widget in self.quota.winfo_children():
                widget.destroy()
            self.quota_cells.clear()
            for row, values in enumerate(rows):
                labels = []
                for col in range(len(values)):
                    bold = row in (0, len(rows)-1)
                    label = tk.Label(
                        self.quota, bg="#eaf1fa" if row == 0 else "white", fg=INK,
                        font=(*FONT, "bold") if bold else FONT, padx=6, pady=0
                    )
                    label.grid(row=row, column=col, sticky="ew")
                    labels.append(label)
                self.quota_cells.append(labels)
        for labels, values in zip(self.quota_cells, rows):
            for label, value in zip(labels, values):
                label.configure(text=value)

    def stats(self):
        self.update_quota()
        counts = [
            len(self.rows),
            *(sum(r["status"] == s for r in self.rows) for s in STATES),
            len(self.chosen),
        ]
        for card, title, count in zip(self.cards, ("問卷總數", *STATES, "目前勾選"), counts):
            card.configure(text=f"{title}\n{count}")
        self.summary.configure(
            text=f"顯示 {len(self.table.get_children())} 份　全檔已勾選 {len(self.chosen)} / {len(self.rows)} 份"
        )
        self.save_button.configure(state="normal" if self.rows else "disabled")
        for btn in (self.export_button, self.check_button, self.pls_button):
            enabled = bool(self.chosen) and not (btn is self.pls_button and self.running)
            btn.configure(state="normal" if enabled else "disabled")

    def detail(self, event=None):
        selected = self.table.selection()
        if not selected:
            self.output(0, "沒有符合條件的問卷")
            return
        i = int(selected[0])
        row = self.rows[i]
        self.output(
            0,
            "\n".join(
                filter(
                    None,
                    [
                        f"{row['id']}　｜　組別 {row['group']}　｜　{row['status']}",
                        self.notes.get(i),
                        row["details"],
                    ],
                )
            ),
        )

    def click(self, event):
        item = self.table.identify_row(event.y)
        if item and self.table.identify_region(event.x, event.y) == "cell":
            self.tabs.select(0)
            if self.table.identify_column(event.x) == "#1":
                self.toggle(int(item))

    def toggle_current(self, event):
        if self.table.focus():
            self.toggle(int(self.table.focus()))
        return "break"

    def toggle(self, i):
        self.chosen.symmetric_difference_update({i})
        self.table.set(str(i), "c0", "☑" if i in self.chosen else "☐")
        self.stats()
        self.report(("勾選 " if i in self.chosen else "取消勾選 ") + self.rows[i]["id"])

    def bulk(self, n):
        visible = set(map(int, self.table.get_children()))
        if n == 0:
            self.chosen.update(visible)
        elif n == 1:
            self.chosen.difference_update(visible)
        elif n == 2:
            self.chosen.symmetric_difference_update(visible)
        elif n == 3:
            self.chosen.difference_update(visible - self.defaults())
        else:
            self.chosen = self.defaults()
        self.render()
        self.report(self.summary.cget("text"))

    def action(self, route):
        try:
            return self.session.action(
                route,
                dict(
                    version=self.session.version,
                    indices=list(self.chosen),
                    threshold=self.threshold.get().strip(),
                    filled=self.mode.current() == 0,
                ),
            )
        except (ValueError, OSError, csv.Error, ParseError) as error:
            self.report(str(error))
            self.tabs.select(1)

    def save(self):
        if self.action("/save") is not None:
            self.report("門檻已儲存至 config.xml")

    def check(self):
        result = self.action("/check")
        if result is None:
            return
        count = len(self.chosen)
        hits = result["hits"]
        for i, note in hits.items():
            self.notes[i] = "直線作答紀錄　" + note
            self.report(self.rows[i]["id"] + "　" + self.notes[i])
        self.chosen.difference_update(hits)
        self.render()
        self.report(f"檢查 {count} 份，取消勾選 {len(hits)} 份，剩餘 {len(self.chosen)} 份")
        self.tabs.select(1)

    def export(self, pls):
        result = self.action("/pls" if pls else "/export")
        if not result:
            return
        self.report(f"{len(self.chosen)} 份{self.mode.get()}已匯出至 {result['path']}", True)
        if result.get("warning"):
            self.report(result["warning"], True)
        if result["running"]:
            self.running = True
            self.report("PLS4_scripts.py 執行中", True)
            self.stats()
            self.root.after(800, self.poll)

    def poll(self):
        code = self.session.process.poll()
        if code is None:
            self.root.after(800, self.poll)
        else:
            self.running = False
            self.report(
                "腳本已結束，請確認 SmartPLS 4 結果" if code == 0 else f"腳本失敗，結束碼 {code}",
                True,
            )
            self.stats()
