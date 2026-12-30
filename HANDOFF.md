# 開發交接

更新日期為 2026-12-30。瀏覽器版以 OpenPLS Engine 為使用者的模型分析入口，已完成實算及 Excel 匯出。SmartPLS 腳本與後端路由保留供開發使用。

## 2026-12-30 調整網頁分析入口

- 移除 `GUI/gui.html` 的 SmartPLS 4 按鈕及 `GUI/gui.js` 對應的事件。網頁的模型分析使用 `/openpls`，沿用 `/poll` 查看結果。
- 更新 README 與 GUI 操作流程。既有 SmartPLS 腳本與分析紀錄可供開發查閱，其中 `/pls` 為既有內部入口。重啟 GUI 後使用新版頁面。
- 31 項測試通過，包括以 HTTP 驗證頁面與 JavaScript 只提供 OpenPLS 的操作入口。前端語法檢查亦通過。

## 2026-12-30 調整待人工確認規則

- `survey_check.straightline` 依原始題序找最長連續同分區段，將題項和明細交給 GUI 或命令列。匯入使用設定檔門檻，手動檢查使用畫面輸入並更新全檔狀態，只取消勾選命中門檻的已勾選列。
- 同一構念全部同分改用整份問卷的直線作答門檻判斷。漏答、補值及手動勾選均沿用原流程。更新 GUI 測試覆蓋跨構念、恰好等於門檻、漏答中斷與重新判讀。31 項測試及前端語法檢查通過，README 的補值範例也已核對。重新啟動服務後載入資料即可套用。

## 2026-12-24 OpenPLS 報表字色

- 修改 openpls_report.py、tests/test_openpls_report.py、README.md 與本檔。write_report 在原排序與格式完成後呼叫 apply_thresholds(sheet)，依 threshold_color 的原始數值比較設定靜態字色，末列加入圖例。回讀檢查涵蓋數值、字色和圖例。分析與抽樣未修改。
- 31 項測試通過。合成資料以各門檻及正負 0.0000001 驗證，另確認左下三角、空白、無法取得、非 p 欄與原格式。下游讀取資料列時需排除末列圖例。若要重新計算或反映手改的數值，請重新匯出。
- 既有批次 OpenPLS_20261223_212309_385866 已直接從舊報表另存 OpenPLS_report_字色版.xlsx，沿用原列序，清空 HTMT 對角線與上三角，未重跑該批 Bootstrap。已重開逐格核對 80 個判讀數值，原檔 SHA-256 未變。副本位於 result/，不納入 Git。新批次仍僅生成 OpenPLS_report.xlsx。
- 後續使用既有分析按鈕即可。未新增程式相依套件，尚未在桌面 Excel 目視檢查。

## 2026-12-23 OpenPLS 報表整理

- `openpls_analysis.analyze` 的批次報表資料夾集中產出 `OpenPLS_report.xlsx`，輸入 CSV 與狀態紀錄維持原位置。
- `openpls_report.write_report` 依構面代碼和路徑名稱排序。HTMT 只填左下半部，對角線和右上半部留空。正式環境請重啟 GUI 後執行新批次查看。
- 更新既有引擎測試，核對三張工作表、報表資料夾內容、排序與 HTMT 下三角輸出。全部 30 項自動測試通過，另以 50 筆合成資料執行完整分析，Bootstrap 成功 3/3 次，回讀核對 36 個 HTMT 配對及路徑統計量。分析口徑沿用原設定。

## 2026-12-23 OpenPLS 重抽樣與三表 Excel

- `GUI/session.py` 仍用批次 CSV 作為 argv[1]，環境變數 SURVEY_ANSWERS 傳遞作答版本。`analysis_job.run` 以 record 關鍵字參數傳入同一份狀態字典，PLS4_scripts.py 相容該參數，SmartPLS 流程不變。`GUI/gui.js` 在 /poll 成功時顯示 Excel 路徑。
- 新增 `openpls_report.py`，由 `openpls_analysis.analyze` 呼叫 bootstrap_settings、path_table、write_report。config.xml 的 analysis 預設 bootstrap_iterations 為 100、bootstrap_seed 為 20261223。requirements.txt 加入 openpyxl 3.1.5 至 4 以下。本機 .venv 已有 3.1.5。
- 查核本機 openpls-engine 1.10.0 的 plspm.py 和 bootstrap.py。內建多程序流程無 seed 參數，會略過失敗重抽且 paths() 未回報成功次數，因此自行抽整列，逐次重估 Plspm，沿用引擎私有 _create_summary。升版須重驗此介面。T 取 |O / STDEV|，p 為雙尾常態近似，詳見 README。部分失敗的重抽會整次排除。成功次數不足或路徑無法估計時，網頁不報完成，已產生的部分報表由 partial_report 指向。
- 測試批次 `tests/output/OpenPLS/OpenPLS_20261223_210832_550688/`。Edge 啟動失敗且瀏覽器連線工具不可用，改由 Node 以模擬 DOM 載入實際 HTTP 服務的 gui.js、觸發全選及取消第 20 份後的按鈕事件，送出後立即清空勾選並切換補值版。/poll 仍回傳 41 份原始作答、100/100 成功及 Excel 完整路徑。非實體瀏覽器點擊，下一步在一般桌面確認呈現。
- 逐列比對輸入 CSV 與 course_case.csv 的 41 × 51 題。重開 Excel 核對三表、欄位、9 構面、同批次兩份 CSV 及原模型指標。另以 OpenPLS Estimator、InnerModel 重播 100 次抽樣，以 NumPy 樣本標準差及 SciPy 雙尾機率交叉核對 8 條路徑的全部五項數值，皆一致。
- 新增 `tests/test_openpls_report.py`。專案 .venv 執行 `python -B -m unittest -q` 全部 30 項通過，含部分失敗、零變異、種子、標準差、負係數、報表回讀與摘要失敗。Node 語法檢查通過。未提交的檔案換機前須同步。

## OpenPLS 套件路徑修正

- 37 份資料已成功匯出後，OpenPLS 在匯入專案 .deps 的套件時收到 Permission denied。已移除分析腳本對 .deps 的路徑優先覆蓋，並把 requirements.txt 指定的 openpls-engine 1.10.0 安裝於專案 .venv。已確認 Python 3.12.7 可直接由 .venv 的 site-packages 載入。換機後請依 README 重建環境。

## 2026-12-20 23:19 分組及 OpenPLS 再驗證

- 23:15 的失敗紀錄僅留下 Python 3.13 缺少 pandas，無法判定先前候選環境失敗的確切原因。開發環境無權讀取該 Python 3.13 安裝目錄。已建立本機 .venv（以 Anaconda 3.12.7 的 --system-site-packages 建立，依賴原 Anaconda 和專案 .deps，換機需重建）。GUI/session.py 的 /openpls 直接以 .venv 的 -E -s 啟動分析，openpls_analysis.py 設定基底 DLL 目錄，候選程序失敗保留匯入訊息。需重啟 GUI 服務。
- 最新 success green 原檔已有 id、group。config.xml 保留未分組目標 42 並恢復 A–D 各 40。Session.load() 根據實際分組選用統計列，未設目標的組仍計入收件與勾選數。GUI/gui.js 同步處理空白目標。預設副本仍為未分組，原始檔未修改。
- 用無法匯入 pandas 的 Python -S 程序經 /upload、/openpls、/poll 驗證。實際 A–D 回收 11、11、10、10，預選 5、3、4、1。輸入逐位元等同 23:15 批次，重跑成功存至 result/OpenPLS/OpenPLS_20261220_231943_526397/。下一步仍需確認使用者原本 Python 3.13 啟動的操作。新增分組及解譯器回歸測試。

## 2026-12-20 OpenPLS 執行環境修正

- 23:02 批次使用 Python 3.13，因缺 pandas 失敗，原 CSV 與失敗紀錄保留於 result/ 根目錄。以相同 13 筆、51 題另開批次，已產生 `result/OpenPLS/OpenPLS_20261220_230600_217965/` 內的 9 × 4 信效度表及 9 × 9 HTMT。
- `openpls_analysis.main()` 優先載入目前環境的套件，缺少時改試專案 .venv 與 Windows 家目錄下的 Anaconda、Miniconda。候選子程序以 --candidate 避免遞迴，退出碼 78 表示相依套件無法載入。分析錯誤不重試。analysis_job.run 的狀態新增 python 路徑。
- Python 3.13 安裝目錄在此環境無法存取。使用無 pandas 的臨時 venv 驗證自動改用 Anaconda 3.12.7，實際產出兩檔。未修改系統套件。更新後請重啟 GUI，確認使用新的分類目錄。回歸測試共 23 項。

## 2026-12-20 輸出目錄整理

- `python gui.py` 使用 result/，`python gui.py --test-output` 使用 tests/output/。run_web、create_server 和 Session 接受 test_output 布林參數。兩種模式均以 Session.output_dir 作為「開啟結果」的目標，export_csv 依前綴建立 Selected、PLS4、OpenPLS。analysis_job.status_path 供腳本與 /poll 共用，狀態檔集中於 logs/。
- 已將既有 25 檔分為 7 個非本次測試檔及 18 個開發測試檔。20 份 CSV 搬移前後逐位元一致，5 份 JSON 同步更新 input 與存在的 path，已確認指向現有檔案。無刪除或覆蓋其他批次。兩個根目錄均由 .gitignore 排除。
- 20 項測試通過，含兩種啟動模式及兩條流程的狀態輪詢。更新後須重啟舊服務。21:40、21:43 的兩次 SmartPLS 工作區定位逾時紀錄保留在 result/logs/，尚待排查。測試模式不隔離外部 SmartPLS 工作區。

## 期末案例

- 舊課 success green 原檔另存為 `csv/course_case.csv`，只改首欄標題及新增未分組欄。已逐列比對原檔，42 筆、51 題均保留原值。未分組目標暫設 42。無漏答，29 份因構面內全同分需確認。全樣本分析須清除篩選並全選。
- 在 SmartPLS 4.1.1.8 繁中工作區 `../PLS_notebook` 核對專案和模型 `1220/1220.splsm`。已看到 SO → LV。完整八條路徑與反映式題項記在 config.xml 的 analysis。使用 Mode A、路徑加權、標準化、預設原始權重。腳本不儲存模型，不改圖。
- 實機匯入 `PLS4_20261220_212250_215219`，SmartPLS 顯示 51 指標、42 樣本、0 缺失。已在既有圖以「搜尋資料集」切換到該批次，計算並開啟報表，停在構念信度與效度總覽。再跑前請先回工作區首頁。專案內保留該資料集。
- 42 筆 OpenPLS 結果在 `tests/output/OpenPLS/OpenPLS_20261220_213300_081695/`，排除第 20 筆後在 `tests/output/OpenPLS/OpenPLS_20261220_213303_493498/`。兩次均有 reliability.csv、HTMT.csv。α、AVE 與 42 筆 SmartPLS 畫面至三位一致，rho_A、rho_C 有差異。OpenPLS 使用 fit.report().reliability() 原值，未調整數字，HTMT 未跨引擎逐格核對。

## 啟動與介面分工

- 執行 `python gui.py` 或雙擊 `GUI/start_gui.cmd`。舊的 `--web` 參數仍可使用。服務只監聽 127.0.0.1，按 Ctrl+C 結束。
- `GUI/web_gui.py` 的 `run_web()` 呼叫 `create_server()`，提供 `GUI/gui.html`、`GUI/gui.js` 及本機操作介面。
- `GUI/session.py` 的 `Session.load()` 讀取預設或上傳 CSV。`Session.action()` 核對版本並處理直線作答、門檻儲存、選取匯出及外部腳本。一般 /export 含 id、group。/pls 與 /openpls 寫入無 BOM 的題項 CSV，關閉後由同一解譯器呼叫根目錄腳本，argv[1] 為完整路徑。
- `analysis_job.py` 提供 model_spec、validate、run。腳本寫同名 .status.json，/poll 以 job 比對批次、輸入路徑、結束碼和 success。
- `PLS4_scripts.py` 編譯 `GUI/SmartPlsDriver.cs`。需 Windows .NET Framework 4、唯一的 SmartPLS 視窗與展開的專案。核對新資料集及報告標題、Excel 和 HTML 按鈕。
- `openpls_analysis.py` 以 openpls-engine 1.10.0 計算 9 構面及 36 組 HTMT，回讀輸出後才報成功。
- `GUI/gui.js` 的 `stats()` 依全檔勾選即時計算各組進度，總計列僅顯示目標、回收與有效份數。

## 換機前注意

執行 `python -m pip install -r requirements.txt`。本機的 .venv 以 Anaconda Python 3.12.7 建立，openpls-engine 安裝於 .venv。請另行移轉 CSV 副本及 SmartPLS 工作區，核對相對路徑。原問卷、.deps 及 result/ 不納入版本控制。

尚未提交。新增檔案包括 .gitignore、requirements.txt、analysis_job.py、PLS4_scripts.py、openpls_analysis.py、GUI/SmartPlsDriver.cs、GUI/__init__.py、GUI/preview.png，以及 tests/ 下 __init__.py、test_analysis.py、test_gui.py、test_survey_check.py 和 test_web_gui.py。保留先前瀏覽器單一介面改動與移除的兩個桌面版檔案狀態。

## 已實作的介面

```python
from survey_check import load_config, load_survey

config = load_config()
records = load_survey(config.default_csv, config)
for record in records:
    print(record.id, record.group, record.needs_review)
    for name, result in record.constructs.items():
        print(name, result.original, result.answers, result.missing)
```

- `load_config(path)` 預設讀取程式旁的 config.xml，回傳 Config，包含 id_field、group_field、constructs 和 gui_title。
- `load_survey(csv_path, config=None)` 可自行載入預設設定，依 CSV 順序回傳全部 SurveyRecord。每筆的 constructs 僅含設定指定的構念。needs_review 代表仍有未補漏答，直線作答另由 straightline 檢查。
- `check_construct(row, name, questions)` 已改回傳 ConstructResult。original 為原始字串字典，answers 為去除首尾空白及補值後的字串字典，missing 保留原漏答欄名，lines 和 needs_review 分別為訊息清單及人工確認旗標。舊版二元組解包方式已停用。
- 匯入時應處理 OSError、ValueError 與 csv.Error。題數依實際欄位計算，未設定預期題數，無法偵測單一題號缺欄。

## 驗證與後續

- `python -B -m unittest -q` 整理前共 18 項通過，`node --check GUI/gui.js` 及 .NET 驅動編譯通過。測試包含錯誤批次、程式結束卻無報告、空白、非有限數字、缺欄、原始與補值以及 42／41 筆快照。
- 本機 HTTP 實測 /load、/export、/openpls、/poll、/pls。兩種樣本數的兩條分析 CSV 逐位元相同，與原檔指定列及欄序相符。OpenPLS 真實執行，/pls 在 HTTP 測試中替代子程序以核對傳參。另以桌面操作工具逐步跑過 SmartPLS 全樣本。
- 下一步在可互動桌面回到工作區並展開 1220，若需延續 SmartPLS 整合開發，使用既有內部入口驗證 JavaFX 彈出選單、檔案對話框、資料集與完成回報。若失敗請依 .status.json 定位，勿將單純匯出判為成功。不同語言或版本可能需要調整控制項名稱。
- 跨次保存勾選、完整設定介面與 SmartPLS Excel 匯出仍待開發。
