# Firefox 雙版本 XPI

## Firefox 顯示「因為此附加元件尚未經過驗證，無法安裝」

使用者貼出這段文字或截圖，或在 Finder 選到 `-UNSIGNED-DO-NOT-INSTALL.xpi` 或 Firefox ZIP 時，先確認檔名和版本。截圖沒顯示檔名時，不要斷言使用者選了哪個檔。保留現有附加元件、已匯入的譯文及字幕設定，不要求移除重裝或關閉 Firefox 的簽章驗證。

- **一般安裝**只提供驗證過的 `udemy-bilingual-firefox-<版本>-signed.xpi` 絕對路徑。在 Firefox「附加元件與主題」右上角按齒輪，選「從檔案安裝附加元件」，選取簽章檔，再重新整理 Udemy 播放器。若選到的已是簽章檔，先核對 SHA-256 和版本，損毀時重新下載原檔。
- **暫時測試**才使用 `-UNSIGNED-DO-NOT-INSTALL.xpi`。在 `about:debugging#/runtime/this-firefox` 按「載入暫用附加元件」。關閉 Firefox 後暫用版本會移除。不要雙擊未簽章檔，也不要把 ZIP 改名當成簽章檔。

## 取得與驗證同版 XPI

1. 從 `udemy-bilingual/manifest.json` 讀版本。
2. 在 `dist/v<版本>/` 找出以下兩份 XPI 和 `udemy-bilingual-firefox-<版本>.zip`。通過下方驗證即可交付簽章檔。
   - `udemy-bilingual-firefox-<版本>-signed.xpi`
   - `udemy-bilingual-firefox-<版本>-UNSIGNED-DO-NOT-INSTALL.xpi`
3. 缺檔時，若該版本已在 [GitHub Releases](https://github.com/goldshoot0720/Udemygpt/releases) 發布，先下載同版兩份 XPI、Firefox ZIP 和 `SHA256SUMS.txt`，核對三個檔案的 SHA-256。尚未發布或需要重新建置時執行 `python3 scripts/build_release.py --key-file ~/.config/udemy-bilingual/amo-key.txt`。憑證只留在該檔。
4. 腳本回報同一版本已在 AMO（HTTP 409）或簽署仍在排隊時，改執行 `python3 scripts/fetch_signed.py <版本> --key-file ~/.config/udemy-bilingual/amo-key.txt`，下載既有提交。下載後仍須兩份都在。
5. 腳本回報兩份 XPI 內容不同、要換新版本號時，把 `manifest.json` 的修訂號加一，再從步驟 3 簽這個新版本。

交付前，核對兩份 XPI 內的 `manifest.json` 版本，使用 `scripts/build_release.py` 的 `verify_xpi_pair(unsigned, signed)` 檢查簽章檔含 `META-INF/mozilla.rsa` 且套件內容一致，再以 `cmp` 確認未簽章 XPI 與 Firefox ZIP 位元組完全相同。單純修復安裝問題時，不另建 GitHub Release。

## Mozilla 簽署回傳 HTTP 403

先看 AMO 回應的 `detail`。若明確要求接受 Firefox Add-on Distribution Agreement 或 Review Policies and Rules，請帳號持有人登入 [Mozilla 開發者頁面](https://addons.mozilla.org/en-US/developers/addon/api/key/)，親自閱讀並決定是否接受。不要代為同意、索取金鑰或用升版重試。對方確認接受後，從步驟 3 續簽原版本。

等待期間可提供最近已發布且驗證通過的簽章版，清楚標明版本與缺少的新功能。各版本分開存放，不能把舊版簽章檔當作新版交付。新版兩份 XPI 驗證通過前，GitHub Release 保留為草稿。

## Git 提交

- 使用者說「自動提交至 https://github.com/goldshoot0720/Udemygpt」或「提交至」同一網址時，完成本次變更與相關檢查後，自動提交並推送到 `origin/main`。純網址與 Markdown 連結都適用。推送後確認遠端 `main` 的提交雜湊與本次提交一致。
- 使用者說「自動提交」或「提交」時，提交到目前分支。同一句包含上述儲存庫連結時也要推送。稍後說「推上」或「推上去」時，將已提交的變更推送到同一遠端。

只提交本次要求的變更，包含相關的課程翻譯、對齊、擴充功能程式碼、測試、文件或使用者點名的檔案。保留工作區內未追蹤的 `.workbuddy-ai/`、`bun-deck/`、`bun-tutorial/`、`lottery-trust-plan.html`、`public/`、`scripts/scan_glued.py`，以及故事與合約草案。

## 新版本自動發布

以後建立擴充功能新版本，或使用者要求「自動releases」「自動發布」時，先在本機向 Mozilla 申請簽署，再由 GitHub Actions 公開發布。只修改文件、測試或發布流程時維持原版號，不另發新版。

1. 在 `main` 確認 `udemy-bilingual/manifest.json` 的新版本號，準備 `releases/v<版本>.md`。核對這次要提交的檔案。使用 `python3 scripts/publish_release.py` 一次完成下列流程。預設只提交擴充功能目錄和同版發布說明，需要精確指定範圍時用 `--paths` 列出本次所有檔案。
2. 腳本先跑測試，使用本機 `~/.config/udemy-bilingual/amo-key.txt` 透過 AMO 取得正式簽章，再驗證兩份 XPI、Firefox ZIP 和校驗碼。金鑰只留在本機，不放進 Git、GitHub Actions Secrets、草稿或紀錄。簽署失敗時依上方 AMO 排隊或 HTTP 403 步驟處理。
3. 本機腳本提交並推送至 `origin/main`，以遠端確認過的提交雜湊建立同版 Release 草稿。只上傳 `-signed.xpi`，再把版本號與簽章檔的 SHA-256 傳給 `.github/workflows/release.yml`。不要預先推送版本標籤或從本機直接公開 Release。
4. Actions 核對草稿的目標提交、版本及本機簽章檔雜湊，使用該檔離線建置其餘套件。執行 `python3 scripts/build_release.py --verify-only` 驗證內容後，補齊四份 ZIP、未簽章 XPI、`INSTALL.md` 和 `SHA256SUMS.txt`。確認草稿上的八份檔案與本次建置的 SHA-256 全部一致後才公開。Actions 不讀取 AMO 憑證，也不重新簽署。
5. 腳本等待本次 Actions 執行成功，確認標籤指向預期提交，重新下載並驗證公開檔案。驗證通過後，執行發布的 Codex 依下一節自動升級本機 Firefox，無須等使用者另行要求。

### 發布後自動升級本機 Firefox

只處理已公開的正式版。草稿、預覽版、`--dry-run`、發布失敗或驗證未通過時，維持現有安裝。若發布後中斷，重新驗證同版公開檔案後從這裡續做。

1. 在 Firefox 原有設定檔開啟 `about:addons`，確認擴充功能 ID 為 `udemy-bilingual@local.personal`，記下版本和啟用狀態。同版跳到步驟 4。若本機版本較新、找不到原設定檔或 ID 不符，保留現況並回報。
2. 選一堂已匯入譯文的 Udemy 講座，記下課程與講座 ID、雙語字幕段數、字幕開關、底色、效果、字體大小、水平與垂直位置、時間校正。無可比對的講座時仍可升級，回報時註明未實測的項目。
3. 確認 `dist/v<版本>/udemy-bilingual-firefox-<版本>-signed.xpi` 的 SHA-256 與該版公開檔一致，包內版本、ID 和 Mozilla 簽章均通過核對。在同一設定檔開啟該檔的 `file://` 網址，或用「從檔案安裝附加元件」選取該檔，完成原地升級。保留原權限與隱私瀏覽選項。
4. 在 `about:addons` 確認版本與 Release 相同且啟用狀態不變。重新整理同一講座，核對雙語字幕段數、顯示狀態及各項設定。回覆 Release 連結、Actions 結果、本機升級前後版本及實際核對範圍。

保留 `browser.storage.local` 內所有課程的譯文、原文及 `subtitlePrefs`。淡黃色只作為未設定時的預設值。禁止先移除擴充功能、清空儲存區、重設偏好或以重新匯入取代驗證。若無法操作 Firefox、遇到需本人確認的新權限或資料不符，分別回報安裝與資料驗證進度、原因及已驗證的簽章檔絕對路徑，不要為本機問題重新發布。

### 中斷、重跑與缺少 AMO 憑證

- 尚未發布時，修正失敗原因後重跑 `python3 scripts/publish_release.py`，沿用同一提交、同一份簽章的草稿。若提交或簽章雜湊不同，先確認差異，不要覆蓋或發布錯版。缺少簽章時回到本機取得，不在 GitHub 設定 AMO 金鑰。
- 已發布的版本只下載驗證，不會重簽或改動下載檔。修復 Actions 後可執行 `gh workflow run release.yml --ref main -f version=<版本>`，前提是 `main` 的擴充功能內容仍與該版相同。確認新執行成功，不要重跑沿用舊流程的失敗紀錄。
- `python3 scripts/publish_release.py --dry-run` 會執行本機測試、簽署與驗證，可能向 AMO 送出新版本，但不會提交、推送或寫入 GitHub。
