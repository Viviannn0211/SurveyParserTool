# 問卷檢核專案

本專案協助研究人員檢查問卷作答、選取要納入下一輪模型的問卷，並匯出分析資料。可使用瀏覽器介面或命令列。

## 啟動 GUI

請在專案根目錄執行下列指令，或在 Windows 雙擊 [GUI/start_gui.cmd](GUI/start_gui.cmd)。

```powershell
python gui.py
```

啟動後會直接開啟[瀏覽器介面](GUI/preview.png)。需要 Python 3.9 以上及瀏覽器，基本檢核無須安裝第三方套件。既有的 `python gui.py --web` 指令也可使用。

使用期間請保留終端機。服務只監聽本機 127.0.0.1。若瀏覽器沒有自動開啟，請將終端機顯示的完整網址貼到瀏覽器。建議一次使用一個分頁。關閉分頁後，回到終端機按 Ctrl+C 停止服務。

### 各組收件進度

預設副本 course_case.csv 的 42 份資料為「未分組」。選擇已有 group 的 success green CSV 會顯示實際 A、B、C、D 分組，沿用每組目標 40 份。只在有未分組資料時列出「未分組」，全數未分組時只顯示該列與總計。回收份數為該組全部問卷，有效份數為該組已勾選問卷，包含篩選隱藏的列。排除份數為回收減有效，缺額為目標減有效且最低為 0。達成率為有效除以目標的百分比，可超過 100%，目標為 0 時顯示「—」。總計列只加總目標、回收與有效份數。勾選、批次操作或直線作答檢查後即時更新。

可修改 `config.xml` 中 `group_targets` 的各個 `group` 元素（例如 `<group name="A" target="40"/>`），重新讀取後套用。未設定目標的組別仍列入回收與有效合計，未知的目標、缺額與達成率顯示「—」。

### 問卷操作

重新讀取資料或重新啟動會重設勾選。

1. 啟動時讀取 XML 中的 `gui/default_csv`。按「選擇 CSV」可切換其他檔案，請先確認 XML 欄名與構念相符。若外部檔案內容已修改，請重新選擇檔案。
2. 匯入時依已儲存的直線作答門檻檢查全檔。正常及自動補值預設勾選，直線作答超過門檻或仍有漏答者預設待人工確認。點選資料列查看明細，勾選框決定納入哪些問卷。全選、取消全選、反向選取、排除待確認問卷只作用於可見列。「還原預設勾選」作用於全檔。
3. 「檢查直線作答」更新全檔的檢核狀態，並對已勾選且超過門檻的問卷取消勾選，包含篩選隱藏列。依 CSV 原始順序跨指定構念比對補值前答案，空白中斷連續並計入總題數。至少兩題連續同分，且最長連續同分題數占比嚴格超過門檻才取消勾選。可在執行紀錄查看原因，再手動重選。預設 50%，按「儲存預設值」才寫回 XML 的 `survey_check/straightline_threshold_percent`。
4. 選擇補值後或原始作答，按「匯出勾選資料」產生 `result/Selected/Selected_時間.csv`。匯出含全部勾選列及指定構念，保留原始欄序。未補值的漏答仍為空白。
5. 選擇分析按鈕後，請看「分析與匯出」分頁。按「開啟結果」可查看輸入 CSV、批次狀態及 OpenPLS 指標。

### 輸出目錄

「開啟結果」會開啟本次啟動模式的輸出根目錄。正式使用預設為 `result/`，依用途使用以下子目錄。

| 目錄 | 內容 |
| --- | --- |
| `Selected/` | 一般勾選資料 CSV |
| `PLS4/` | 既有 SmartPLS 開發批次使用的輸入目錄 |
| `OpenPLS/` | OpenPLS 輸入 CSV 及同名指標資料夾 |
| `logs/` | 分析批次的 `.status.json`，依檔名前綴及時間對應輸入檔 |

開發驗證時執行 `python gui.py --test-output`，網頁標題會標示「測試輸出」，該模式的產出將寫入 `tests/output/`。兩個輸出根目錄都不納入 Git。更新後請重啟 GUI 服務。

## 期末案例與分析

預設讀取 `csv/course_case.csv`。換機時請另行複製這份檔案，或用舊課 success green CSV 製作副本。若已有 `id,group` 兩欄，可直接選擇檔案，保留原有分組。只有缺少組別欄的舊格式才需要把首欄空白標題改成 `id`、在第二欄插入 `group` 並填「未分組」。保留流水號與後續所有題項的原始欄序。原始資料、檢核副本、套件目錄和結果不隨 Git 同步。

**要分析完整 42 筆，請清除篩選後按「全選」，確認有效份數為 42。** 此檔無漏答。是否預設勾選依已儲存的直線作答門檻判斷。

一般匯出含 `id,group` 與 51 題。OpenPLS 分析按鈕採用點擊當下全檔已勾選的列與所選作答版本，依來源欄序輸出 51 題（SK1 至 LN15），使用無 BOM 的 UTF-8。尚有空白、非有限數字或題項不符時保留輸入並停止分析。檔名時間精確到微秒。

`config.xml` 的 `analysis` 記錄已核對的反映式模型（Mode A、路徑加權、標準化、預設起始權重）。SK 技巧發展 4 題、OP 全能的力量 3 題、CE 投入遊戲 7 題、RE 娛樂性 5 題、FA 幻想 4 題、CO 競賽 4 題、SO 社交 5 題各自指向 LV 學習價值 4 題，再由 LV 指向 LN 學習成效 15 題。變更關係圖後須同步核對 XML。

### Start Analysis-OpenPLSEngine

建議使用 Python 3.12。GUI 會優先用專案 `.venv` 執行 OpenPLS，忽略外部 Python 環境變數及使用者套件。OpenPLS 依所選 Python 的正常套件路徑載入。沒有專案環境時才使用啟動 GUI 的 Python。若相依套件無法載入，Windows 會再嘗試使用者目錄下的 `anaconda3` 和 `miniconda3`。只切換分析程序，資料錯誤不會觸發重跑。網頁完成訊息會列出 Python 版本，狀態檔的 `python` 欄記錄解譯器路徑。若各環境皆缺套件，請在專案環境安裝 [openpls-engine](https://pypi.org/project/openpls-engine/)。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe gui.py
```

先選好原始或補值後作答，確認勾選份數，再按一次「Start Analysis-OpenPLSEngine」。網頁會固定當下的問卷與版本，產生只含題項的 `result/OpenPLS/OpenPLS_時間.csv`。原始 PLS-SEM 和所有重抽樣共用這個檔案及同一份模型。分析期間變更勾選不會改變這次結果。

在 `config.xml` 的 `analysis` 起始標籤調整 `bootstrap_iterations="100"` 與 `bootstrap_seed="20261223"`。前者是重抽樣次數（整數，至少 2），後者是非負整數種子。儲存後於下次分析生效。100 次是方便試跑的預設值，正式研究請依研究設計調整。較多次數需要較久時間。

#### 結果與統計口徑

`result/OpenPLS/OpenPLS_時間/` 內的報表集中於 `OpenPLS_report.xlsx`。批次輸入 CSV 與狀態紀錄仍各自保存。三張工作表寫完並重新開啟逐格核對後，網頁才顯示完成與 Excel 完整路徑。已有環境請先用該環境執行 `python -m pip install -r requirements.txt`，確認安裝 openpyxl 3.1.5 以上、4 以下。

| 工作表 | 內容 |
| --- | --- |
| 構念信度與效度總覽 | 依構面代碼排序，列出 Cronbach’s α、rho_A、rho_C、AVE |
| HTMT 矩陣 | 行列均依構面代碼排序，只顯示左下半部，對角線和右上半部留空 |
| 路徑係數 | 依路徑名稱排序，每條設定路徑一列。O 為原始樣本直接係數，M 與 STDEV 為有效重抽樣的平均值和樣本標準差（分母為成功次數減一） |

每張工作表末列附有門檻圖例。匯出時依未四捨五入的數值設定字色，顯示位數不影響判讀。空白與「無法取得」保留原樣。直接修改 Excel 數字不會自動重新著色。

| 判讀欄位 | 綠字 | 黑字 | 紅字 |
| --- | --- | --- | --- |
| Cronbach’s α、rho_A、rho_C（各自判斷） | ≥ 0.70 | — | < 0.70 |
| AVE | ≥ 0.50 | — | < 0.50 |
| HTMT 左下半部 | ≤ 0.85 | > 0.85 且 ≤ 0.90 | > 0.90 |
| 路徑係數的 p 值 | ≤ 0.05 | — | > 0.05 |

路徑係數的 O、M、STDEV 和 T 值沿用原格式。新批次仍只產生一份 Excel。

本機 1.10.0 的 [OpenPLS Bootstrap 介面](https://openpls.app/engine/api/) 可用 `bootstrap=True`、`bootstrap_iterations`、`processes` 和 `fit.bootstrap().paths()`，未提供此介面的種子與成功次數參數。程式用 NumPy default_rng 固定種子，每次從 N 份問卷有放回抽 N 整列，以相同設定重新估計 Plspm。以 OpenPLS 的 `_create_summary` 彙整係數。T 取 |O / STDEV|，p 採雙尾標準常態近似 `2 × Φ(−T)`，未使用一般迴歸的檢定值。

若某次重抽有常數題、預測構面線性相依、模型估計失敗或任一路徑無效，該次整組不計入，所有路徑使用相同的有效重抽樣。請檢查成功比例。少於兩次有效重抽、原始路徑無效或標準差為零時會回報失敗，保留已產生的檔案，能寫入報表時以「無法取得」標出缺失統計量。原始資料或模型若在產生指標前就出錯，可能只有輸入 CSV 和錯誤紀錄。

`result/logs/OpenPLS_時間.status.json` 記下樣本數、作答版本、模型、引擎版本與 `bootstrap`，含 iterations、seed、attempted、successful、failed、failure_examples、unavailable、T 與 p 的計算方法及尾數。測試模式改存 `tests/output/`。

42 筆實測中，九個構面的 α 與 AVE 取三位小數相同，rho_A 與 rho_C 有差異。例如 SK 的 SmartPLS 為 0.843、0.878，OpenPLS 為 0.863、0.880。保留各引擎原值，報告請註明來源。尚未逐格核對兩套 HTMT。

## 開發進度

| 階段 | 預期操作 | 狀態 |
| --- | --- | --- |
| 讀取與檢核 | 用 `survey_check.py` 讀取 CSV，檢查漏答與整個構念都選相同答案的情形 | 已支援 XML 設定，回傳所有問卷，終端機只列出有檢核訊息的問卷 |
| 人工選取 | 用 `gui.py` 顯示每份問卷的編號、組別、題項與檢核結果，每列提供勾選框 | 已完成 |
| 檢查直線作答 | 可修改百分比，檢查後顯示取消勾選原因 | 已完成 |
| OpenPLS Engine | PLS-SEM 與可重現的 Bootstrap | 已驗證 41 筆、8 條路徑 |
| 結果匯出 | OpenPLS 批次資料夾下的三張工作表 | 已完成並回讀驗證 |

介面示意與分析流程詳見 [GUI 開發規劃](features_gui.md)。

## 命令列檢核

準備 Python 3.9 或更新版本，目前的檢核程式只用到標準函式庫。從專案根目錄開啟終端機，在已安裝 Python 的 Windows 環境執行下列指令。

```powershell
py -3 survey_check.py
```

若環境使用 `python` 或 `python3`，請用該指令取代 `py -3`。看到路徑提示後，輸入與設定相符的 CSV 路徑並按 Enter。也可以貼上其他問卷 CSV 的完整路徑。

若使用 `csv/survey_test.csv`，請先將編號欄設為 `response_id`、構念設為 `Q`。這份範例共有 3 份問卷。R001 的 Q5、Q6 各補 3 分，R002 的 Q4 至 Q6 保留空白並提示人工確認。其餘 1 份沒有檢核訊息，因此命令列不會列出。程式不會改寫原始 CSV。

## 設定 CSV 欄位

編輯與程式同目錄的 [config.xml](config.xml)，儲存後重新執行。若 CSV 的標題是 `流水號,group,Q1,Q2,O1,O2,O3`，可使用以下設定。

```xml
<config>
    <survey_check>
        <id_field>流水號</id_field>
        <group_field>group</group_field>
        <constructs>Q,O</constructs>
    </survey_check>
    <gui>
        <title>問卷檢核</title>
    </gui>
</config>
```

- 前兩欄須依序符合 `id_field`、`group_field`。編號保留前導零。
- `constructs` 使用半形逗號分隔。填 `Q,O` 時兩個構念分開檢核、分開補值。只填 `Q` 時忽略 O 的所有作答。原正式問卷可填 `SUE,TE,AE,VI,BE,SP,IE,PI`，並將 `id_field` 設為 `id`。
- 從第三欄起比對「指定前綴＋一個以上的數字」，區分大小寫。例如 Q 可選取 Q1、Q02、Q10，會略過 QA1、q1 和備註欄。題數依實際欄名決定，題號可不連續。若整個指定構念都找不到，程式會報錯。若只少了某一題的整欄，程式無法推斷缺欄，請先核對標題。
- `gui/title` 控制瀏覽器分頁及畫面標題。修改此值不影響命令列檢核。

CSV 採用 UTF-8 編碼（可含 BOM），以逗號分隔。首列為欄名，每列代表一份問卷。作答請填數字，漏答保留空欄。

## 如何判讀檢核結果

漏答及補值依各構念分別處理。直線作答依整份問卷的原始題序計算，最長連續同分區段占比超過門檻才提示人工確認。

| 作答狀況 | 處理方式 |
| --- | --- |
| 全部答完 | 依整份問卷的直線作答規則判斷 |
| 有漏答且已答超過一半 | 將已答題目的平均分數四捨五入至整數，填入各漏答題 |
| 已答一半或更少 | 漏答保留空白，提示人工確認 |

開發前請閱讀 [AGENTS.md](AGENTS.md) 的長期規範及 [HANDOFF.md](HANDOFF.md) 的最新交接紀錄。
