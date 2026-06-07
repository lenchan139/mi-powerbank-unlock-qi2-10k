# 如何開啟小米行動電源 Qi2.2 無線快充

> 適用型號：**小米金沙江行動電源 超薄磁吸 10000 45W (WPB1025S)**
>
> 開啟 Qi2.2 後，即可使用 15W/25W 無線磁吸快充。

---

## 準備工作

1. **一條支援資料傳輸的 USB-C 線**（能連電腦傳檔案的那種，不能是純充電線）
2. **電腦**（Mac / Windows / Linux 均可）
3. **Chrome 或 Edge 瀏覽器**（只有這兩款支援 WebHID）
4. **Python 3**（macOS 和 Linux 預設內建，Windows 需安裝）

---

## 方法一：命令列（最簡單，推薦）

### 第 1 步：安裝依賴

```bash
pip3 install hidapi
```

> 如果提示 `pip3` 不存在，試試 `pip install hidapi`（Windows 通常用 `pip`）

### 第 2 步：讓行動電源進入資料傳輸模式

**用 USB-C 線連接行動電源和電腦**，然後**連續快速按電源鍵 8 次**。

（按完後行動電源不會亮燈，這是正常的）

### 第 3 步：執行命令

```bash
# 1. 先查詢目前狀態
python3 powerbank_hid.py qi2-status

# 2. 開啟 Qi2.2
python3 powerbank_hid.py qi2-on

# 3. 確認已開啟
python3 powerbank_hid.py qi2-status
```

**看到 `qi2_status: ON` 就代表成功了！**

---

## 方法二：網頁介面（圖形化）

### 第 1 步：啟動本地伺服器

```bash
python3 serve_site.py
```

### 第 2 步：開啟瀏覽器

用 **Chrome** 或 **Edge** 存取：

```
http://localhost:8080/qi2.html
```

### 第 3 步：連接裝置

1. 用 USB-C 線連接行動電源
2. **連續快速按電源鍵 8 次** 進入資料傳輸模式
3. 點選網頁上的 **「連接裝置」** 按鈕
4. 在彈出的視窗中選擇 **XiaomiPowerBank**，點選 **連接**

### 第 4 步：開啟 Qi2.2

點選 **「開啟 Qi2.2」** 按鈕，等待 1 秒。

頁面顯示 **「目前狀態：ON」** 即成功。

---

## 常見問題

### 問題 1：提示 "No Xiaomi powerbank found"

**原因**：行動電源沒有進入資料傳輸模式。

**解決**：拔掉 USB-C 線，重新插上，然後**連續快速按電源鍵 8 次**（要在 2 秒內按完）。

### 問題 2：提示 "hidapi not installed"

**解決**：執行 `pip3 install hidapi`，然後重試。

### 問題 3：命令列卡在 "No response"

**原因**：行動電源自動退出了資料傳輸模式（通常 30 秒無操作會退出）。

**解決**：重新按電源鍵 8 次，再執行命令。

### 問題 4：網頁顯示 "WebHID 不可用"

**原因**：用了 Safari 或 Firefox。

**解決**：換 **Chrome** 或 **Edge** 瀏覽器。

### 問題 5：網頁打不開，提示 "無法存取此網站"

**原因**：沒有啟動 `serve_site.py` 本地伺服器。

**解決**：在終端機裡執行 `python3 serve_site.py`，然後再重新整理網頁。

---

## 驗證 Qi2.2 是否開啟

### 方法 A：再次查詢狀態

```bash
python3 powerbank_hid.py qi2-status
```

回傳 `qi2_status: ON` 就是開啟了。

### 方法 B：看網頁狀態

開啟 `http://localhost:8080/qi2.html`，點選 **「查詢狀態」**，看 Qi2.2 狀態卡片是否顯示 **ON**。

### 方法 C：實際測試

拿一個支援 Qi2 / MagSafe 的 iPhone 貼上去，應該能看到 15W 快充動畫（而不是普通的 7.5W）。

---

## 關閉 Qi2.2

如果你需要關閉（例如飛機上不允許無線充），方法相同：

```bash
python3 powerbank_hid.py qi2-off
```

或網頁點選 **「關閉 Qi2.2」**。

---

## 命令速查表

| 功能 | 命令 |
|------|------|
| 查看裝置資訊 | `python3 powerbank_hid.py info` |
| 查詢 Qi2.2 狀態 | `python3 powerbank_hid.py qi2-status` |
| **開啟 Qi2.2** | `python3 powerbank_hid.py qi2-on` |
| **關閉 Qi2.2** | `python3 powerbank_hid.py qi2-off` |
| 掃描 HID 裝置 | `python3 powerbank_hid.py scan` |

---

## 如果還是不行

1. 確認行動電源型號是 **WPB1025S**（磁吸版本）
2. 確認 USB-C 線**能傳資料**（有些線只能充電）
3. 換電腦 USB 接口試試（盡量用主機板直連的 USB-C/A 口，不要用擴充基座）
4. 如果用的是 Windows，嘗試以系統管理員身分執行終端機

> 參考協定來源：Rednote ID 1526804696
