# 開發交接

更新日期為 2026-12-13。已加入 Tkinter 版與介面選單。原始問卷未修改。

## 各組收件進度

Tkinter 與 Qt 共用 `Session.group_stats(chosen)`，瀏覽器由 `stats()` 即時計算。表格採每組一列，欄序為組別、目標份數、回收份數、有效份數、排除份數、缺額、達成率。總計列只填目標、回收與有效份數，其餘為空字串。16 項測試通過，另以 Edge 驗證篩選後只取消 A 組，並檢查 PyQt5 畫面及 Tkinter 窄視窗。

## 換機前注意

- 本次檢查時，Git 仍追蹤根目錄的 `survey_test.csv`，工作區顯示該檔已刪除，新的 `csv/survey_test.csv` 尚未追蹤。已比對兩者的 Git 物件雜湊，內容一致。換機前請將這次搬移與程式、設定、測試及三份文件一併納入同步，否則新位置可能缺檔。
- 現有空目錄名稱為 `results/`。需求指定 `result/`，本次保留原目錄。程式匯出至單數名稱的目錄。

## 已實作的介面

```python
from survey_check import load_config, load_survey

config = load_config()
records = load_survey("csv/survey_test.csv", config)
for record in records:
    print(record.id, record.group, record.needs_review)
    for name, result in record.constructs.items():
        print(name, result.original, result.answers, result.missing)
```

- `load_config(path)` 預設讀取程式旁的 config.xml，回傳 Config，包含 id_field、group_field、constructs 和 gui_title。
- `load_survey(csv_path, config=None)` 可自行載入預設設定，依 CSV 順序回傳全部 SurveyRecord。每筆的 constructs 僅含設定指定的構念。needs_review 代表任一構念需人工確認。
- `check_construct(row, name, questions)` 已改回傳 ConstructResult。original 為原始字串字典，answers 為去除首尾空白及補值後的字串字典，missing 保留原漏答欄名，lines 和 needs_review 分別為訊息清單及人工確認旗標。舊版二元組解包方式已停用。
- 匯入時應處理 OSError、ValueError 與 csv.Error。題數依實際欄位計算，未設定預期題數，無法偵測單一題號缺欄。

## 啟動器與 GUI 分工

- 根目錄 gui.py 僅負責模式選擇與啟動。選單使用 Tkinter。Windows 亦可雙擊 GUI/start_gui.cmd。根目錄保留 survey_check.py、config.xml、csv/ 及 result/，資料路徑不受目前工作目錄影響。
- GUI/tk_gui.py 使用 ttk.Treeview，依原始資料列索引管理勾選。橘色或粉紅色標記整列，題項另以文字符號區分。關閉從選單建立的 Toplevel 後回到選單。
- GUI/desktop_gui.py 在獨立程序執行 Qt，使用目前 Python 的 PySide6 或 PyQt5。關閉後返回啟動器。選單不會在同一程序混用 Qt 與 Tk 事件迴圈。
- GUI/web_gui.py 讀取同目錄的 gui.html 和 gui.js。從選單開啟時由啟動器管理本機 HTTP 服務，直接執行 --web 時由終端機管理。
- GUI/session.py 的 Session.load() 讀取預設檔案、Path 或上傳內容。Session.action() 共用門檻儲存、直線檢查、匯出及外部腳本呼叫。三種模式各自建立 Session。
- PLS4_scripts.py 預計置於專案根目錄，以 sys.argv[1] 接收 CSV 絕對路徑。腳本結束碼僅代表程序狀態。目前未附 SmartPLS 4 操作腳本。

## 驗證與後續

Anaconda Python 3.12、Tkinter 8.6 與 PyQt5 執行 python -B -m unittest -v，15 項通過。包含啟動選單開啟與返回、排序與篩選、勾選匯出、門檻讀寫、瀏覽器資源與 CSV 上傳。PySide6 6.12.1 未在此環境直接驗證。

換機時同步整個 GUI/、tests/、gui.py、survey_check.py、config.xml、測試 CSV 及文件。待開發項目包含桌面表格固定左欄、設定視窗、跨次保存勾選、SmartPLS 4 自動點擊、OpenPLS Engine 與 Excel。
