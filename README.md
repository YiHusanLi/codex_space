# TAIFEX Signal Lab：台指期預測臺灣加權方向

純 Python 標準函式庫的時間序列分析工具。系統在**下一交易日 08:30、臺股開盤前**產生預測，目標是該交易日加權指數收盤相對前一交易日收盤上漲或下跌。這是研究與回測工具，不含下單、券商或自動交易 API。

> 90% 是嚴格的驗收門檻，不是準確率或獲利保證。人造資料只驗證程式可重現，不能證明市場有效性。真實驗證建議使用至少 3～5 年、正確 point-in-time 的資料。

## 資料格式與時間歸屬

### baseline（相容舊格式）

```csv
date,futures_close,index_close
```

### extended

```csv
date,futures_close,index_close,futures_volume,futures_open_interest,foreign_futures_net_oi,put_call_volume_ratio,put_call_oi_ratio,taiwan_vix,foreign_stock_net_buy,tx_night_return
```

| 欄位 | 意義與限制 |
|---|---|
| `date` | **預測所針對交易日**，格式 `YYYY-MM-DD` |
| `futures_close`, `index_close` | 前一交易日正式收盤價，必須 > 0 |
| `futures_volume`, `futures_open_interest` | 前一交易日期貨成交量／未平倉量，必須 > 0 |
| `foreign_futures_net_oi` | 前一交易日外資期貨淨 OI，可正、負或零 |
| `put_call_volume_ratio`, `put_call_oi_ratio` | 前一交易日選擇權 PCR，不可 < 0 |
| `taiwan_vix` | 前一交易日正式公布 VIX，必須 > 0 |
| `foreign_stock_net_buy` | 前一交易日外資現貨買賣超，可正、負或零 |
| `tx_night_return` | **前一交易日 15:00 到 `date` 當日 05:00** 的夜盤報酬 |

因此 `date=2026-08-07` 的整列表示 2026-08-07 08:30 可取得、用來預測 2026-08-07 收盤方向的資料。夜盤跨午夜仍歸屬其結束後的日曆交易日。來源若延遲公布到 08:30 之後，就不能放入該列。程式不補值、不跳過壞列；部分 extended 欄位也會報錯，而不是冒充完整模型。錯誤會包含 CSV 行號與欄位名稱。

## 特徵與防止資料洩漏

baseline 使用報酬、基差、基差變化、期現貨方向一致性、1/3/5/10/20 日動能與 5/10/20 日波動。extended 再加入成交量與 OI 變化、外資期貨淨部位變化及 3/5 日累積、外資現貨 3/5 日累積、PCR 變化、VIX 變化、夜盤報酬、日夜方向一致性、量/OI 與價格交互項，以及籌碼情緒欄位的 20 日 rolling Z-score。

Rolling 統計只使用該列或更早資料。每個外層測試點只用其過去資料訓練；標準化均值／標準差也只來自訓練區段。正則化、動能窗口與波動窗口以訓練區段內最後一段做時間序列驗證，絕不以完整資料回頭選參數。演算法沒有隨機訓練步驟；示範產生器使用固定 seed `20260807`。回歸測試會修改未來資料，確認較早預測完全不變。

## CLI

```bash
python -m taifex_predictor.demo_data demo.csv --count 400
python -m taifex_predictor demo.csv \
  --min-train 120 \
  --confidence-threshold 0.60 \
  --target-accuracy 0.90 \
  --output report.json
```

上漲機率 `>= threshold` 為看漲，`<= 1-threshold` 為看跌，中間為訊號不明。exit code：驗收通過 `0`、未通過 `2`、資料／參數錯誤 `1`。驗收同時要求訊號準確率達標、涵蓋率至少 10%、有效訊號至少 20 筆；門檻集中在 `BacktestConfig`。

## Web UI

```bash
python -m taifex_predictor.web
# 開啟 http://127.0.0.1:8000
```

上傳限制 2 MB。畫面顯示 baseline/extended、三態最新訊號、上漲機率、信心度、原始準確率、balanced accuracy、有訊號準確率、coverage、近期勝率、訊號計數、最大連錯與支撐壓力區。baseline 會明確提示缺少擴充資訊。

## 報告指標

* `accuracy`：每天強制二分類的原始準確率；`balanced_accuracy`：漲跌 recall 平均。
* `signal_accuracy`：只有跨過信心門檻時的準確率；`coverage`：有訊號日／全部測試日。兩者必須一起看。
* `recent_accuracy`：最近 20 次有訊號預測準確率；`brier_score`：機率平方誤差，越低越好。
* `confusion_matrix`、`max_consecutive_errors`：原始二分類混淆矩陣及最大連錯。
* `confidence`：最新方向的模型機率信心，既不是歷史勝率也不是保證。
* `calibration`：機率分組的平均預測與實際上漲率；`coefficients`：標準化特徵係數。
* `data_rows`、`skipped_feature_rows`：輸入筆數及因 rolling warm-up 無法產生特徵的筆數。
* `feature_profile`、選定參數、預測截止時間與驗收門檻均隨 JSON 揭露。

## 驗證

```bash
make test
make check
```

所有真實市場欄位都必須保存當時可見的 point-in-time 值；使用事後修訂、回補或錯誤夜盤歸屬仍會造成資料洩漏，程式無法替資料供應商證明發布時間。
