# jotpress

jotpress — 隨手記下，壓成圖文。快速筆記、整理、產出可分享的圖文報告，一站完成。

## URL 與路徑命名規範

為保持分享網址精簡、零中文編碼亂碼，所有目錄與 Slug 一律使用**精煉英文小寫短詞**（`a-z`、`0-9`、`-`），介面顯示的繁體中文分類名稱由 `posts/categories.json` 統一對應：

- **分類目錄**：`posts/<兩碼排序>-<英文短詞>/`
  - `posts/01-parenting/` → 育兒筆記
  - `posts/02-meetings/` → 會議紀錄
  - `posts/03-notes/` → 知識整理
- **文章資料夾**：`YYYYMMDD-<short-english-slug>/index.html`（建議 2–4 個英文短詞，例：`20261221-wenshan-childcare`）
- **分享網址格式**：`https://miiiiiiw.github.io/jotpress/#post/<category-slug>/<YYYYMMDD-short-slug>`
  - 例：`#post/parenting/20261221-wenshan-childcare`
