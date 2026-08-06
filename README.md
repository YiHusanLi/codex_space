# SPY 定義風險選擇權策略範本

## 結論

新聞沒有公開 Joel Rieger 的實際進出場規則、資料來源或模型參數，因此**無法僅憑報導複製其績效**。本專案提供的是可稽核的研究起點：在標的高於 200 日均線、隱含波動率排名足夠高時，建立 SPY bull put credit spread，並限制每筆最大風險。它預設只做歷史回測，不會連接券商或送出真實訂單。

這不是投資建議。選擇權可能快速損失全部權利金；回測也不代表未來績效。請先用獨立樣本與券商 paper account 驗證。

## 三分鐘試跑（不需要 API key）

需要 Python 3.8 以上；不需要安裝第三方套件。以下資料是**人造示範資料**，只能用來確認程式操作，不能用來評估策略績效：

```bash
cd /workspace/codex_space
python3 examples/generate_demo_data.py --output /tmp/spy_demo.csv
python3 strategy.py --input /tmp/spy_demo.csv --output /tmp/trades.csv
cat /tmp/trades.csv
```

正常時，第二個指令會顯示 `initial_cash`、`ending_equity`、`total_return`、`max_drawdown`、`closed_trades` 與 `open_position`。示範資料預期 `closed_trades: 1`，`/tmp/trades.csv` 會有一筆 `profit_target` 交易。若指令回傳 `error: ...`，依錯誤行號修正 CSV；程式不會略過無效資料。

## 你需要準備的資料

每個交易日提供同一標的的完整 put chain CSV，欄位如下：

| 欄位 | 格式 | 說明 |
| --- | --- | --- |
| `date` | `YYYY-MM-DD` | 報價日 |
| `expiry` | `YYYY-MM-DD` | 到期日 |
| `underlying` | 文字 | 例如 `SPY` |
| `underlying_close` | 數字 | 當日標的收盤價 |
| `sma200` | 數字 | **只用當日及更早資料**計算的 200 日均線 |
| `strike` | 數字 | 履約價 |
| `option_type` | `put` | 選擇權類型 |
| `bid` / `ask` | 數字 | 收盤 bid/ask，且 `ask >= bid >= 0` |
| `delta` | `-1..0` | put delta |
| `iv` | 數字 | 隱含波動率，例如 `0.22`，不可填 `22` |

正式研究至少還要：已除權息且無存活者偏差的標的資料、歷史 option chain、交易日曆、拆股/股息處理、實際佣金與滑價。資料必須是當時可取得的 point-in-time 資料，否則會產生前視偏誤。

## 執行

```bash
python3 strategy.py --input <OPTION_CHAIN.csv> --output trades.csv
```

`<OPTION_CHAIN.csv>` 必須替換成你的實際檔案，例如 `/data/spy_options.csv`；尖括號不是指令的一部分。程式只讀取輸入 CSV，並建立或覆寫 `--output` 指定的交易結果檔。若要保留舊結果，請先改用新的輸出檔名。

常用參數：

```bash
python3 strategy.py \
  --input <OPTION_CHAIN.csv> \
  --initial-cash 100000 \
  --risk-per-trade 0.01 \
  --min-iv-rank 50 \
  --short-delta 0.25 \
  --spread-width 5 \
  --commission 0.65 \
  --slippage 0.02 \
  --output trades.csv
```

程式將摘要輸出至 stdout，逐筆已平倉交易寫入 `trades.csv`。先檢查資料與 CLI：

```bash
python3 -m unittest discover -s tests -v
python3 strategy.py --help
```

## 規則與防護

* 趨勢濾網：`underlying_close > sma200`。
* IV rank：以資料中過去 252 個交易日的每日 ATM IV 計算；至少要有 20 個既有觀察值。
* 到期：選 30–60 DTE 中最接近 45 DTE 的到期日。
* 組合：short put 接近 `-0.25 delta`；long put 位於 short strike 下方且最接近 5 點寬。
* 部位：單筆到期最大虧損不超過當下淨值的 1%；永遠不以負數或零 credit 開倉。
* 出場：獲利達 credit 的 50%、損失達 credit 的 2 倍、或剩 21 DTE。
* 成交假設：買入使用 mid 加滑價、賣出使用 mid 減滑價，另計每口每邊佣金。
* 同一時間只持有一個 spread；資料缺漏時不臆測報價。

## 如何判讀

先看 `max_drawdown`、交易數及成本，而不是只看 `total_return`。若交易數為 0，優先確認至少有 20 個交易日、30–60 DTE 報價、delta 與 `sma200`。接著應進行 walk-forward/out-of-sample 測試，並對滑價、IV 門檻與市場崩跌區間做壓力測試；不要只挑出回測最佳參數。

## 上線前仍需由你決定

1. 資料供應商及欄位對應（歷史 option chain 通常需要付費）。
2. 可承受最大回撤、單日停損、總曝險與熔斷條件。
3. 交易標的、帳戶規模、佣金、稅務與所在地監管限制。
4. 券商 paper API、訂單狀態機、重送去重、斷線恢復與告警。
5. 至少數週 paper trading 的驗收標準。未完成前不應加入 live-order 功能。
