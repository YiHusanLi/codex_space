PRAGMA journal_mode = WAL;

CREATE TABLE market_trades (execution_id TEXT PRIMARY KEY, timestamp_ms INTEGER NOT NULL, side TEXT NOT NULL, quantity TEXT NOT NULL, price TEXT NOT NULL, received_at_ms INTEGER NOT NULL);
CREATE TABLE volume_buckets (id INTEGER PRIMARY KEY AUTOINCREMENT, bucket_size_ms INTEGER NOT NULL, start_timestamp_ms INTEGER NOT NULL, end_timestamp_ms INTEGER NOT NULL, buy_volume TEXT NOT NULL, sell_volume TEXT NOT NULL, trade_count INTEGER NOT NULL, imbalance REAL NOT NULL, z_score REAL, volume_acceleration REAL, cvd TEXT NOT NULL);
CREATE TABLE strategy_signals (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp_ms INTEGER NOT NULL, signal_type TEXT NOT NULL, reason_json TEXT NOT NULL, strategy_version TEXT NOT NULL);
CREATE TABLE orders (client_order_id TEXT PRIMARY KEY, exchange_order_id TEXT, symbol TEXT NOT NULL, side TEXT NOT NULL, action TEXT NOT NULL, quantity TEXT NOT NULL, status TEXT NOT NULL, created_at_ms INTEGER NOT NULL, updated_at_ms INTEGER NOT NULL);
CREATE TABLE fills (id INTEGER PRIMARY KEY AUTOINCREMENT, client_order_id TEXT NOT NULL, exchange_trade_id TEXT, price TEXT NOT NULL, quantity TEXT NOT NULL, fee TEXT NOT NULL, timestamp_ms INTEGER NOT NULL);
CREATE TABLE positions (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL, side TEXT NOT NULL, quantity TEXT NOT NULL, entry_price TEXT NOT NULL, opened_at_ms INTEGER NOT NULL, closed_at_ms INTEGER, realized_pnl TEXT, total_fee TEXT);
CREATE TABLE risk_events (id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL, details_json TEXT, timestamp_ms INTEGER NOT NULL);
