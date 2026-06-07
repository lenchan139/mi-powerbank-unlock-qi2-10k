# Xiaomi Powerbank HID Tool

透過 Python CLI 與本地 Web UI 控制小米行動電源的 HID 通訊工具。

從 `https://powerbank.mieco.net/` 以及 Qi2.2 協定參考（Rednote ID: 1526804696）逆向工程取得。

---

## 需求

- **macOS、Linux 或 Windows**
- **Python 3.7+**
- **Chrome / Edge**（Web UI 需要 WebHID 支援）
- 一條**支援資料傳輸的 USB-C 線**（不能是純充電線）

## 安裝

```bash
cd ~/Downloads/mi2
pip3 install hidapi
```

> `hidapi` 是唯一的依賴套件，提供跨平台的 HID 存取能力。

---

## 快速上手

### 1. 讓行動電源進入資料傳輸模式

**用 USB-C 線連接行動電源與電腦**，然後**連續快速按電源鍵 8 次**。

### 2. 使用 Python 命令列

```bash
# 顯示完整裝置資訊（型號、電量、序號、Qi2.2 狀態）
python3 powerbank_hid.py info

# 查詢 Qi2.2 狀態
python3 powerbank_hid.py qi2-status

# 開啟 Qi2.2 無線充電
python3 powerbank_hid.py qi2-on

# 關閉 Qi2.2 無線充電
python3 powerbank_hid.py qi2-off
```

### 3. 或使用 Web UI

```bash
python3 serve_site.py
```

用 **Chrome/Edge** 開啟：
- `http://localhost:8080/qi2.html` — Qi2.2 控制面板
- `http://localhost:8080/index.html` — 原始小米行動電源資訊頁面

---

## `powerbank_hid.py` — 完整 CLI 參考

### `scan` — 列出所有 HID 裝置

```bash
python3 powerbank_hid.py scan
```

顯示系統中所有 HID 裝置。尋找：
```
⚡ VID:0x2717 PID:0x5118
    Product: XiaomiPowerBank
    Mfr:     xiaomi.inc
```

如果看不到 `XiaomiPowerBank`，請重新按電源鍵 **8 次** 後再試。

---

### `info` — 讀取完整裝置資訊

```bash
python3 powerbank_hid.py info
```

**範例輸出：**
```
✅ Device found! Connecting...
   Manufacturer: xiaomi.inc
   Product: XiaomiPowerBank
   Serial: 688595.SH

📤 Sending Hello command...
   Sent: A5000D8A81256A7869616F6D692D706275
   Raw: A51017090037373231302F455A41444A463653523030314E36...
   cmd: Hello Response
   device_model_hex: 0900
   device_model_id: 9
   serial_number: 77210/EZADJF6SR001N6
   charging_status: 充電(Charging)
   📱 Model: 小米金沙江行動電源 超薄磁吸 10000 45W (WPB1025S)

📤 Requesting battery info (CMD=0x01)...
   status: 成功
   activate: 已啟用
   cycle_count: 0
   battery_health: 100
   battery_level: 33
   battery_temp_c: 56
   charge_error: 正常

📤 Sending heartbeat (CMD=0x0a)...
   ✅ Communication established!
```

**各欄位說明：**
| 欄位 | 意義 |
|------|------|
| `device_model_id` | 內部型號 ID（9 = WPB1025S、11 = WPB1007ZX 等） |
| `serial_number` | 裝置序號 |
| `charging_status` | 閒置 / 充電 / 放電 |
| `battery_level` | 目前電量 % |
| `battery_health` | 電池健康度 % |
| `cycle_count` | 充電循環次數 |
| `battery_temp_c` | 電池溫度（°C） |

---

### `qi2-status` — 查詢 Qi2.2 無線充電狀態

```bash
python3 powerbank_hid.py qi2-status
```

**範例輸出：**
```
📤 Sent: A50700E3
📩 Raw: A517020001CA0000000000000000000000000000000000000000000000000000
   cmd: Qi2.2 Status Response
   qi2_status: ON
   qi2_raw: 1
```

- `qi2_status: ON` → Qi2.2 已開啟（無線充電啟用中）
- `qi2_status: OFF` → Qi2.2 已關閉（無線充電停用中）

---

### `qi2-on` — 開啟 Qi2.2 無線充電

```bash
python3 powerbank_hid.py qi2-on
```

**範例輸出：**
```
📤 Sent: A5060101DE
📩 Raw: A51601007B000000000000000000000000000000000000000000000000000000
   cmd: Set Qi2.2 Response
   status: 設定成功
```

開啟後，腳本會自動重新整理狀態以確認。

---

### `qi2-off` — 關閉 Qi2.2 無線充電

```bash
python3 powerbank_hid.py qi2-off
```

**範例輸出：**
```
📤 Sent: A5060100D9
📩 Raw: A51601007B000000000000000000000000000000000000000000000000000000
   cmd: Set Qi2.2 Response
   status: 設定成功
```

---

### `hex` — 傳送原始十六進位命令

進階使用者 / 除錯用：

```bash
python3 powerbank_hid.py hex "A50700E3"
```

- 空格可選：`A5 07 00 E3` 亦可
- 命令會自動補零至 32 位元組
- 回應會自動解析並顯示

---

## `serve_site.py` — 本地 Web 伺服器

託管複製的網站與 Qi2.2 控制面板於 `localhost`。

```bash
python3 serve_site.py        # 預設連接埠 8080
python3 serve_site.py 3000   # 自訂連接埠
```

| URL | 頁面 |
|-----|------|
| `http://localhost:8080/qi2.html` | **Qi2.2 控制面板** — 連接、查詢、開啟/關閉 |
| `http://localhost:8080/index.html` | 原始小米行動電源資訊頁面 |

> **WebHID 需要 `localhost` 或 HTTPS。** 伺服器會自動處理此需求。

---

## `monitor_usb.py` — USB 裝置監視器

當你插入 USB 裝置時，用此腳本監視新裝置。

```bash
python3 monitor_usb.py
```

**適用情境：**
- 行動電源未出現在 HID 掃描中
- 你想查看裝置在 macOS 上的列舉方式

它會顯示：
- 新的 `/dev/cu.*` 序列埠
- 新的網路介面
- 透過 `system_profiler` 的 USB 樹狀變更
- IOKit 註冊表資訊

---

## Qi2.2 協定快速參考

| 動作 | 命令（十六進位） | 回應（十六進位） | 意義 |
|------|-----------------|-------------------|------|
| **開啟 Qi2.2** | `A5 06 01 01 DE` | `A5 16 01 00 7B` | 設定成功 |
| **關閉 Qi2.2** | `A5 06 01 00 D9` | `A5 16 01 00 7B` | 設定成功 |
| **查詢 OFF** | `A5 07 00 E3` | `A5 17 02 00 00 CD` | Qi2.2 關閉 |
| **查詢 ON** | `A5 07 00 E3` | `A5 17 02 00 01 CA` | Qi2.2 開啟 |

**訊框格式：**
```
[HEAD=0xA5] [CMD] [LEN] [PAYLOAD...] [CRC8]
```

- 訊框大小：32 位元組（零填補）
- CRC8：多項式 `0x07`，標準 CRC-8

---

## 疑難排解

| 問題 | 解決方案 |
|---------|----------|
| `No Xiaomi powerbank found` | 連續快速按電源鍵 **8 次**，然後重試 |
| `hidapi not installed` | 執行 `pip3 install hidapi` |
| `NO_RESPONSE` | 裝置可能已自動退出資料模式。以 8 次按鍵重新進入 |
| WebHID 無法運作 | 使用 **Chrome** 或 **Edge** — Safari/Firefox 不支援 WebHID |
| 網站無法開啟 | 確保你存取的是 `http://localhost:8080`，而非 `file://` |
| 權限被拒（Linux） | 為 `ATTRS{idVendor}=="2717"` 新增 udev 規則，或以 `sudo` 執行 |

---

## 支援裝置

| ID | 名稱 | 型號 | USB-C 連接埠 |
|----|------|-------|------------|
| 9 | 小米金沙江行動電源 超薄磁吸 10000 45W | WPB1025S | C1 |
| 11 | 小米行動電源 磁吸支架 10000 7.5W 2026版 | WPB1007ZX | C2 |
| 13 | 小米自帶線行動電源 10000 口袋版 2026 | P15 | C2 |
| 14 | 小米自帶線行動電源 20000 22.5W 2026 | PB2020 | C2 |

> Qi2.2 控制已於 **WPB1025S**（磁吸/無線版本）上確認可用。

---

## 致謝

- 協定逆向工程來自 `https://powerbank.mieco.net/`
- Qi2.2 命令由 **Rednote ID: 1526804696** 記錄
- `hidapi` Python 繫結由 `https://github.com/trezor/cython-hidapi` 提供
