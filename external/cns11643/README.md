# CNS11643 全字庫開放資料

本目錄對應政府資料開放平台資料集「[CNS11643中文標準交換碼全字庫（簡稱全字庫）](https://data.gov.tw/dataset/5961)」。

資料由 GitHub Actions workflow [`font-cns11643`](../../.github/workflows/font-cns11643.yml) 在每次執行時直接從全字庫開放下載伺服器取得，**原樣保存**：不解壓、不改名、不重新打包，並以 Release 附件的形式發布。本機與版本庫不保存下載檔案，目錄中只保留本說明文件。

## 檔案與中文名稱

| 原檔案 | 中文名稱 | 下載連結 |
| --- | --- | --- |
| `release.txt` | 全字庫資料集更新說明（2026年10月28日更新） | <https://data.cns11643.gov.tw/opendata/release.txt> |
| `Fonts_Sung.zip` | 全字庫宋體字型檔 | <https://data.cns11643.gov.tw/opendata/Fonts_Sung.zip> |
| `Fonts_Kai.zip` | 全字庫楷體字型檔 | <https://data.cns11643.gov.tw/opendata/Fonts_Kai.zip> |
| `MapingTables.zip` | 全字庫中文碼對照表 | <https://data.cns11643.gov.tw/opendata/MapingTables.zip> |
| `Properties.zip` | 全字庫屬性資料集對照表 | <https://data.cns11643.gov.tw/opendata/Properties.zip> |
| `Voice.zip` | 全字庫聲音檔 | <https://data.cns11643.gov.tw/opendata/Voice.zip> |
| `OpenDataFilesList.csv` | 開放資料檔案清單 | <https://data.cns11643.gov.tw/opendata/OpenDataFilesList.csv> |

> `MapingTables.zip` 的拼寫沿用上游原始檔名（少一個 `p`），為保持原樣不做更名。

## 資料內容

依資料集頁面說明，整包內容包含三部分：

- **全字庫字型**：正宋體（宋體字型檔）、正楷體（楷體字型檔）兩種。
- **屬性資料**：注音、倉頡、筆畫、部首、拼音、部件、筆順共 7 種。
- **中文碼對照表**：BIG5、Unicode、電信碼、地政自造字、財稅內碼、稅務碼、工商自造字共 7 種中文內碼對照。

`release.txt` 為資料集更新說明，`OpenDataFilesList.csv` 為整包檔案的清單。

## 授權

- 提供機關：數位發展部
- 授權方式：可依使用需求選擇「政府資料開放授權條款－第1版」或「開源字型授權條款 OFL 1.1」**其中之一**（兩者非同時適用）。授權說明見 <https://data.gov.tw/license>。
- 更新頻率：不定期更新。

## 發布方式

workflow `font-cns11643` 的觸發門禁只跟蹤該 workflow 文件自身：推送修改 `.github/workflows/font-cns11643.yml` 到 `main` 時自動執行，也可手動觸發（`workflow_dispatch`）；修改本目錄、README 或其他檔案都不會觸發。執行規則：

- 執行一開始（在 checkout 之前）先取得 UTC 時間，格式為 `YYYY-MM-DDThh:mm:ssZ`，並全程沿用。
- Release 標題：`CNS11643中文標準交換碼全字庫 <執行時間>`，例如 `CNS11643中文標準交換碼全字庫 2026-12-03T04:15:30Z`。
- Release tag：`cns11643-<執行時間>`（把時間中的 `-`、`:` 去掉，例如 `cns11643-20261203T041530Z`），因為 Git 的 ref 名稱不允許冒號。
- 附件即上表 7 個原始檔案，另附本說明文件與 `SHA256SUMS.txt`。

## 相關連結

- 資料集頁面：<https://data.gov.tw/dataset/5961>
- 全字庫網站：<https://www.cns11643.gov.tw>
- 全字庫客服：<cnscode@cmex.org.tw>，電話 (02)2598-7557 轉 136
