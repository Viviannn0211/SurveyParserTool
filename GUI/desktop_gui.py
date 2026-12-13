"""Native Qt interface for the survey session."""
import csv
from html import escape
import sys
from datetime import datetime
from pathlib import Path
from xml.etree.ElementTree import ParseError

try:
    from PySide6 import QtCore as C, QtWidgets as W, QtGui as G
    BINDING = "PySide6"
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    from PyQt5 import QtCore as C, QtWidgets as W, QtGui as G
    BINDING = "PyQt5"

Qt = C.Qt
Role = Qt.ItemDataRole
State = Qt.CheckState
STATES = ["正常", "自動補值", "待人工確認"]
COLORS = ["#21599e", "#067462", "#ab5b06", "#b4334b", "#6448ac"]
STYLE = """
QWidget {font: 14px "Microsoft JhengHei"; color:#183552}
QMainWindow, QWidget#page {background:#f0f4fa}
QFrame#bar {background:#123458; border-radius:9px}
QLabel#title {font-size:20px; font-weight:bold; color:white}
QLabel#source {color:#dbebff}
QPushButton,QComboBox,QLineEdit {border:1px solid #cad6e4; background:white;
 border-radius:6px; padding:7px 10px; min-height:19px}
QPushButton:hover {background:#e5f1ff}
QPushButton#primary {background:#195ec0;color:white;border:none;font-weight:bold}
QPushButton#check {background:#077768;color:white;border:none;font-weight:bold}
QPushButton:disabled,QPushButton#primary:disabled,QPushButton#check:disabled {background:#e1e7ef;color:#8593a7}
QTableView,QPlainTextEdit,QTabWidget::pane {background:white;border:1px solid #dbe4ef;
 selection-background-color:#d6eaff;selection-color:#123458}
QHeaderView::section {background:#e5edf8; padding:8px; border:none; font-weight:bold}
QTabBar::tab {background:#e6edf6; padding:8px 16px}
QTabBar::tab:selected {background:white;color:#1157b8;border-bottom:2px solid #1157b8}
QPlainTextEdit {padding:8px}
"""


class SurveyModel(C.QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.columns = ["勾選", "編號", "組別", "檢核狀態"]
        self.chosen = set()

    def replace(self, data):
        self.beginResetModel()
        self.rows = data["rows"]
        self.columns[4:] = data["fields"]
        self.chosen = self.defaults()
        self.endResetModel()

    def defaults(self):
        return {i for i, r in enumerate(self.rows) if r["status"] != STATES[2]}

    def rowCount(self, parent=C.QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=C.QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section, orientation, role=Role.DisplayRole):
        if role == Role.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.columns[section]

    def flags(self, index):
        flags = super().flags(index)
        if index.column() == 0:
            flags |= Qt.ItemFlag.ItemIsUserCheckable
        return flags

    def setData(self, index, value, role=Role.EditRole):
        if role != Role.CheckStateRole or index.column() != 0 or not index.isValid():
            return False
        if State(value) == State.Checked:
            self.chosen.add(index.row())
        else:
            self.chosen.discard(index.row())
        self.dataChanged.emit(index, index)
        return True

    def refresh_checks(self):
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows)-1, 0))

    def data(self, index, role=Role.DisplayRole):
        if not index.isValid():
            return None
        i, col = index.row(), index.column()
        row = self.rows[i]
        if role == Role.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignCenter
        if col == 0:
            if role == Role.CheckStateRole:
                return State.Checked if i in self.chosen else State.Unchecked
            if role == Role.UserRole:
                return int(i in self.chosen)
        elif col < 4:
            if role in (Role.DisplayRole, Role.UserRole):
                return row[("id", "group", "status")[col-1]]
            if col == 3 and role == Role.ForegroundRole:
                return G.QColor(COLORS[1 + STATES.index(row["status"])])
        else:
            value, kind = row["cells"][self.columns[col]]
            if role == Role.DisplayRole:
                return (value or "—") + ("*" if kind == "fill" else "")
            if role == Role.UserRole:
                return float(value) if value else float("-inf")
            if role == Role.BackgroundRole and kind:
                return G.QColor({"fill":"#ffedcf","blank":"#ffe1e4","same":"#fff6bc"}[kind])


class Filter(C.QSortFilterProxyModel):
    needle = ""
    group = status = None

    def filterAcceptsRow(self, row, parent):
        r = self.sourceModel().rows[row]
        return (self.needle in r["id"].casefold()
                and (self.group is None or r["group"] == self.group)
                and (self.status is None or r["status"] == self.status))


def button(text, callback, name=""):
    widget = W.QPushButton(text)
    widget.setObjectName(name)
    widget.clicked.connect(lambda checked=False: callback())
    return widget


def line(*widgets):
    layout = W.QHBoxLayout()
    for widget in widgets:
        if widget is None:
            layout.addStretch()
        else:
            layout.addWidget(widget)
    return layout


class Window(W.QMainWindow):
    def __init__(self, session):
        super().__init__()
        self.session = session
        self.path = None
        self.notes = {}
        self.setStyleSheet(STYLE)
        screen = W.QApplication.primaryScreen().availableGeometry()
        self.resize(min(1320, screen.width() - 30), min(820, screen.height() - 60))
        page = W.QWidget()
        page.setObjectName("page")
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(W.QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        self.setCentralWidget(scroll)
        layout = W.QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        bar = W.QFrame()
        bar.setObjectName("bar")
        self.title = W.QLabel("問卷檢核")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setObjectName("title")
        self.source = W.QLabel()
        self.source.setTextFormat(Qt.TextFormat.PlainText)
        self.source.setObjectName("source")
        self.source.setMinimumWidth(60)
        self.source.setSizePolicy(W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Preferred)
        header = line(self.title, self.source, button("選擇 CSV", self.browse),
                      button("重新讀取", lambda: self.reload(self.path)),
                      button("預設檔案", lambda: self.reload(None)))
        header.setStretch(1, 1)
        bar.setLayout(header)
        layout.addWidget(bar)
        self.cards = []
        for color in COLORS:
            card = W.QLabel()
            card.setStyleSheet(f"background:white;color:{color};border-radius:8px;padding:10px")
            self.cards.append(card)
        self.quota = W.QLabel()
        self.quota.setStyleSheet("background:white;color:#183552;border-radius:8px;padding:4px")
        self.quota.setSizePolicy(W.QSizePolicy.Policy.Fixed, W.QSizePolicy.Policy.Preferred)
        layout.addLayout(line(*self.cards, self.quota))
        self.search = W.QLineEdit()
        self.search.setPlaceholderText("搜尋問卷編號")
        self.group, self.status = W.QComboBox(), W.QComboBox()
        self.status.addItem("全部狀態")
        for name in STATES:
            self.status.addItem(name, name)
        self.limit = W.QLineEdit()
        self.limit.setFixedWidth(68)
        self.check = button("檢查直線作答", self.check_rows, "check")
        self.save = button("儲存預設值", self.save_limit)
        layout.addLayout(line(self.search, self.group, self.status, button("清除篩選", self.clear),
                              None, W.QLabel("直線作答門檻"), self.limit, W.QLabel("%"),
                              self.save, self.check))
        self.summary = W.QLabel()
        actions = ["全選","取消全選","反向選取","排除待確認問卷","還原預設勾選"]
        layout.addLayout(line(*(button(text, lambda n=i: self.bulk(n))
                                for i, text in enumerate(actions)), None, self.summary))
        self.model = SurveyModel()
        self.proxy = Filter(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Role.UserRole)
        self.table = W.QTableView()
        self.table.setModel(self.proxy)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(W.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.horizontalHeader().setDefaultSectionSize(80)
        self.table.sortByColumn(-1, Qt.SortOrder.AscendingOrder)
        self.table.setSortingEnabled(True)
        self.tabs = W.QTabWidget()
        self.details, self.log, self.results = [W.QPlainTextEdit() for _ in range(3)]
        for panel, label in zip((self.details,self.log,self.results),
                                ("檢核詳細資訊","執行紀錄","分析與匯出")):
            panel.setReadOnly(True)
            self.tabs.addTab(panel, label)
        split = W.QSplitter(Qt.Orientation.Vertical)
        split.addWidget(self.table)
        split.addWidget(self.tabs)
        split.setSizes([340,170])
        layout.addWidget(split, 1)
        self.mode = W.QComboBox()
        self.mode.addItems(["補值後作答","原始作答"])
        self.export = button("匯出勾選資料", lambda: self.write(False))
        self.pls = button("Start Analysis-PLS 4", lambda: self.write(True), "primary")
        engine = W.QPushButton("Start Analysis-OpenPLSEngine")
        engine.setEnabled(False)
        engine.setToolTip("信度與效度指標功能規劃中")
        layout.addLayout(line(W.QLabel("* 補值　— 漏答　黃底同分"), None, self.mode,
                              self.export, button("開啟結果", lambda: self.action("/folder")),
                              self.pls, engine))
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.table.selectionModel().currentChanged.connect(self.detail)
        self.table.clicked.connect(lambda _: self.tabs.setCurrentIndex(0))
        self.model.dataChanged.connect(self.update_stats)
        self.search.textChanged.connect(self.apply_filter)
        self.group.currentIndexChanged.connect(self.apply_filter)
        self.status.currentIndexChanged.connect(self.apply_filter)
        self.update_stats()
        self.load(None)

    def report(self, text, result=False):
        message = datetime.now().strftime("%H:%M:%S  ") + text
        self.log.appendPlainText(message)
        self.statusBar().showMessage(text)
        if result:
            self.results.appendPlainText(message)
            self.tabs.setCurrentIndex(2)

    def browse(self):
        path, _ = W.QFileDialog.getOpenFileName(self, "選擇問卷", str(self.session.root), "CSV (*.csv)")
        if path:
            self.reload(Path(path))

    def reload(self, path):
        if self.model.rows and W.QMessageBox.question(
                self, "重新讀取", "將重設所有勾選和門檻，是否繼續？") != W.QMessageBox.StandardButton.Yes:
            return
        self.load(path)

    def load(self, path):
        try:
            data = self.session.load(path)
        except (ValueError, OSError, csv.Error) as exc:
            self.report(str(exc))
            self.tabs.setCurrentIndex(1)
            return
        self.path = path
        self.notes.clear()
        self.setWindowTitle(data["title"] + "  ·  " + BINDING)
        self.title.setText(data["title"])
        self.source.setText("  /  " + Path(path or data["name"]).name +
                            "     " + "、".join(data["constructs"]))
        self.limit.setText(data["threshold"])
        self.model.replace(data)
        self.group.clear()
        self.group.addItem("全部組別")
        for group in sorted({r["group"] for r in self.model.rows}):
            self.group.addItem(group or "未分組", group)
        self.clear()
        self.table.sortByColumn(-1, Qt.SortOrder.AscendingOrder)
        for col, width in enumerate([68,135,100,140]):
            self.table.setColumnWidth(col, width)
        self.table.setCurrentIndex(self.proxy.index(0, 1))
        self.tabs.setCurrentIndex(0)
        self.report(f"已讀取 {len(self.model.rows)} 份問卷。直線檢查及匯出包含所有已勾選列。")

    def clear(self):
        self.search.clear()
        self.group.setCurrentIndex(0)
        self.status.setCurrentIndex(0)
        self.apply_filter()

    def apply_filter(self):
        self.proxy.needle = self.search.text().strip().casefold()
        self.proxy.group = self.group.currentData()
        self.proxy.status = self.status.currentData()
        self.proxy.invalidateFilter()
        self.update_stats()
        if not self.table.currentIndex().isValid():
            self.table.setCurrentIndex(self.proxy.index(0, 1))
        self.detail()

    def detail(self):
        index = self.proxy.mapToSource(self.table.currentIndex())
        if not index.isValid():
            self.details.clear()
            return
        i = index.row()
        r = self.model.rows[i]
        self.details.setPlainText("\n".join(filter(None, [
            f"{r['id']}　｜　組別 {r['group']}　｜　{r['status']}", self.notes.get(i), r["details"]])))

    def update_stats(self):
        quota_rows = self.session.group_stats(self.model.chosen)
        lines = []
        for i, values in enumerate(quota_rows):
            cells = []
            for j, value in enumerate(values):
                text = escape(str(value))
                if i in (0, len(quota_rows)-1):
                    text = f"<b>{text}</b>"
                width = 48 if j in (0, 5) else 76
                cells.append(f'<td align="center" width="{width}">{text}</td>')
            lines.append("<tr>" + "".join(cells) + "</tr>")
        self.quota.setText('<table cellspacing="0" cellpadding="1">' + "".join(lines) + "</table>")
        rows = self.model.rows
        count = len(self.model.chosen)
        values = [len(rows), *(sum(r["status"] == s for r in rows) for s in STATES), count]
        for card, title, n in zip(self.cards, ["問卷總數", *STATES, "目前勾選"], values):
            card.setText(f"{title}<br><span style='font-size:24px;font-weight:bold'>{n}</span>")
        self.summary.setText(f"顯示 {self.proxy.rowCount()} 份　全檔已勾選 {count} / {len(rows)} 份")
        self.check.setEnabled(bool(count))
        self.save.setEnabled(bool(rows))
        self.export.setEnabled(bool(count))
        self.pls.setEnabled(bool(count) and not self.timer.isActive())

    def bulk(self, op):
        visible = {self.proxy.mapToSource(self.proxy.index(i,0)).row()
                   for i in range(self.proxy.rowCount())}
        selected = self.model.chosen
        if op == 0:
            selected.update(visible)
        elif op == 1:
            selected.difference_update(visible)
        elif op == 2:
            selected.symmetric_difference_update(visible)
        elif op == 3:
            selected.difference_update(visible - self.model.defaults())
        else:
            self.model.chosen = self.model.defaults()
        self.model.refresh_checks()
        self.report(self.summary.text())

    def action(self, route):
        try:
            return self.session.action(route, dict(version=self.session.version,
                indices=list(self.model.chosen), threshold=self.limit.text().strip(),
                filled=self.mode.currentIndex() == 0))
        except (ValueError, OSError, csv.Error, ParseError) as exc:
            self.report(str(exc))
            self.tabs.setCurrentIndex(1)

    def save_limit(self):
        if self.action("/save") is not None:
            self.report("已將直線作答門檻儲存至 config.xml")

    def check_rows(self):
        result = self.action("/check")
        if result is None:
            return
        hits = result["hits"]
        count = len(self.model.chosen)
        for i, note in hits.items():
            self.notes[i] = "直線作答紀錄　" + note
            self.report(self.model.rows[i]["id"] + "　" + self.notes[i])
        self.model.chosen.difference_update(hits)
        self.model.refresh_checks()
        self.detail()
        self.report(f"檢查 {count} 份，取消勾選 {len(hits)} 份，剩餘 {len(self.model.chosen)} 份")
        self.tabs.setCurrentIndex(1)

    def write(self, pls):
        result = self.action("/pls" if pls else "/export")
        if not result:
            return
        self.report(f"{len(self.model.chosen)} 份{self.mode.currentText()}已匯出至 {result['path']}", True)
        if result.get("warning"):
            self.report(result["warning"], True)
        if result["running"]:
            self.timer.start(800)
            self.report("PLS4_scripts.py 執行中", True)
            self.update_stats()

    def poll(self):
        code = self.session.process.poll()
        if code is not None:
            self.timer.stop()
            self.report("腳本已結束，請確認 SmartPLS 4 結果" if code == 0 else f"腳本失敗，結束碼 {code}", True)
            self.update_stats()


def run(session):
    app = W.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    window = Window(session)
    window.show()
    return app.exec()
