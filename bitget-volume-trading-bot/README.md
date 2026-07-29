# bitget-volume-trading-bot

以 Rust 建置的 Bitget 純成交量交易系統。本次交付範圍為 **Phase 1 專案骨架**；預設僅使用 `paper` 模式，尚未實作行情接收、策略、下單或 Live 交易。

## 開發與測試

需要 Rust Stable 1.85 或更新版本（Edition 2024）。

```bash
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo run -- run --mode paper
```

設定由 `config/default.toml` 載入，並可用 `VOLUME_BOT__<SECTION>__<KEY>` 環境變數覆寫。Bitget 憑證只能透過 `BITGET_API_KEY`、`BITGET_API_SECRET`、`BITGET_API_PASSPHRASE` 提供。

Live 模式具有顯式確認閘門，但目前尚未實作交易功能：

```bash
cargo run -- run --mode live --confirm-live-trading
```

## SQLite migration

`migrations/001_initial.sql` 建立可稽核的行情、窗口、訊號、訂單、成交、持倉與風控事件資料表，並啟用 WAL。後續 Phase 將加入非同步批次 repository，資料庫不會進入逐筆成交熱路徑。

## 後續階段

依序為核心型別、成交量窗口與指標、單元測試、Replay 與報表、即時行情、Paper、風控、Demo、對帳，最後才會加入 Live 模式。
