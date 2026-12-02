# NDHU Power Tracking 東華宿舍電費自動通知

東華宿舍的電費只能上 [AOTECH 智慧學校平台](https://www.aotech.tw/ndhu_power/) 查，沒有任何預警，常常用完就直接斷電。
這個小工具每天自動登入查一次剩餘電費，再透過 Discord Webhook 發到群組，餘額太低時會 tag 大家提醒儲值。

## 功能

- 用 Playwright 開無頭瀏覽器登入學生帳號，讀取「購電餘額」
- 每天 22:00 由 Windows 工作排程器自動執行
- 餘額低於門檻（預設 50 元）時發 ⚠️ 警告並 `@everyone`
- 依歷史紀錄估算每天平均用電費和還能撐幾天
- 查詢失敗（密碼被改、網站改版）也會發通知，不會默默壞掉
- 只讀取餘額，**不會操作網頁上的開／關電按鈕**

Discord 訊息範例：

```
🔌 房號 H000 目前電費餘額：**120.5 元**
📉 上次查詢到現在平均每天用 18.3 元，照這速度大約還能撐 6.6 天
```

```
@everyone ⚠️ 電費快用完了！
房號 H000 剩餘 46.2 元（低於 50 元）
請盡快儲值，避免斷電！
```

## 環境需求

- Windows 10 / 11
- Python 3.9 以上（安裝時記得勾選 *Add Python to PATH*）
- 一個 Discord 頻道的 Webhook 網址

## 安裝與設定

1. 下載或 clone 這個 repo
   ```bash
   git clone https://github.com/42444977/NDHU_Power_Tracking.git
   ```
2. 雙擊 **`install.bat`**：建立 `.venv`、安裝套件、下載 Chromium
3. 把 `.env.example` 複製一份改名成 **`.env`**，填入：

   | 變數 | 說明 |
   |---|---|
   | `NDHU_ACCOUNT` | 電費系統帳號（學號） |
   | `NDHU_PASSWORD` | 電費系統密碼 |
   | `DISCORD_WEBHOOK_URL` | Discord Webhook 網址 |
   | `WARN_THRESHOLD` | 低於多少元發警告，預設 `50` |
   | `WARN_MENTION` | 警告時 tag 誰，預設 `@everyone` |

4. 雙擊 **`test.bat`**：先只查詢不發送，再實際發一則到 Discord，確認設定正確
5. 雙擊 **`setup_task.bat`**：在工作排程器建立 `NDHU_Power_Check`，每天 22:00 執行

## 檔案說明

| 檔案 | 用途 |
|---|---|
| `check_power.py` | 主程式：登入、讀餘額、發 Discord |
| `install.bat` | 一鍵安裝環境 |
| `test.bat` | 測試用，會停住讓你看結果 |
| `run.bat` | 實際執行一次（工作排程器呼叫的就是它，也可以手動雙擊） |
| `setup_task.bat` / `setup_task.ps1` | 建立每日排程 |
| `.env.example` | 設定檔範本 |

執行後會自動產生（不會上傳）：

- `run.log`：每次執行的紀錄
- `power_log.csv`：歷次餘額
- `debug/`：查詢失敗時的截圖和網頁，方便除錯

## 手動執行與除錯

```bat
.venv\Scripts\python.exe check_power.py          :: 查詢並發送
.venv\Scripts\python.exe check_power.py --test   :: 只查詢，不發 Discord
.venv\Scripts\python.exe check_power.py --show   :: 顯示瀏覽器畫面，看它怎麼操作
```

## 管理排程

可以按 `Win + R` 輸入 `taskschd.msc`，在「工作排程器程式庫」找到 `NDHU_Power_Check`，查看、停用或刪除；也可以用 PowerShell：

```powershell
Get-ScheduledTask -TaskName NDHU_Power_Check | Get-ScheduledTaskInfo   # 上次／下次執行時間
Start-ScheduledTask -TaskName NDHU_Power_Check                         # 立刻執行一次
Disable-ScheduledTask -TaskName NDHU_Power_Check                       # 暫停（例如寒暑假）
Unregister-ScheduledTask -TaskName NDHU_Power_Check -Confirm:$false    # 刪除
```

排程有設定「錯過時間就在開機後補跑」和「從睡眠喚醒執行」，但電腦完全關機時不會執行。

## 注意事項

- `.env` 裡有帳號密碼，已列在 `.gitignore`，**請不要把它上傳**
- 學校系統的密碼改了，記得一起更新 `.env`，否則每天都會收到「查詢失敗」通知
- 如果網站改版導致讀不到資料，可以看 `debug/last_error.png` 判斷原因
