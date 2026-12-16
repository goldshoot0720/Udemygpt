# Firefox 雙版本 XPI

## Firefox 顯示「因為此附加元件尚未經過驗證，無法安裝」

使用者貼出這段文字或截圖，或在 Finder 選到 `-UNSIGNED-DO-NOT-INSTALL.xpi` 或 Firefox ZIP 時，先確認檔名和版本。截圖沒顯示檔名時，不要斷言使用者選了哪個檔。保留現有附加元件和已匯入的譯文，不要求移除重裝或關閉 Firefox 的簽章驗證。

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

## GitHub Release

使用者說「自動releases」或「自動發布」時，依 `udemy-bilingual/manifest.json` 的版本準備 `releases/v<版本>.md`，執行測試並建置套件。確認上述兩份 Firefox XPI 通過驗證後，從本次已推送的提交發布 GitHub Release。附上兩份 XPI、各瀏覽器 ZIP、`INSTALL.md` 和 `SHA256SUMS.txt`，核對發布檔案並回覆連結。

### GitHub Actions 顯示缺少 AMO 憑證

本機發布 Release 會建立標籤，可能再觸發一次 `.github/workflows/release.yml`。先確認同版 Release 的狀態，再決定是否需要簽署。

- **已發布**時，Actions 下載該版八份檔案，執行 `python3 scripts/build_release.py --verify-only`。檢查 SHA-256、兩份 XPI、Firefox ZIP 和各瀏覽器套件與原始碼是否相符。此流程不讀取 AMO 憑證、不重簽、不覆寫發布檔。驗證失敗時先處理缺檔或內容差異。
- **草稿已有同版簽章檔**時，Actions 使用草稿的 `-signed.xpi` 建置其餘套件，通過相同檢查後才發布。若尚未設定雲端簽署，在本機依上方步驟取得簽章檔，將它上傳到對應版本的 GitHub Release 草稿，再從包含本次程式碼的分支執行 Release 工作流程。
- **沒有可用簽章檔**時，雲端簽署需要同時具備 `AMO_JWT_ISSUER` 和 `AMO_JWT_SECRET` 兩項 Actions Secrets。缺任一項就停止發布，改用本機簽署。保留本機金鑰檔，不把金鑰寫進儲存庫、命令列參數、紀錄或發布檔。

修復工作流程後，使用 `gh workflow run release.yml --ref main -f version=<版本>` 從更新後的 `main` 驗證，確認該次執行成功及發布檔案未被更動。不要重跑舊標籤的失敗紀錄，那會沿用舊工作流程。
