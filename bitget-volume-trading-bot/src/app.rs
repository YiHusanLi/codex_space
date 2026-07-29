use tracing::info;

use crate::{
    cli::{Command, TradingMode},
    config::AppConfig,
    error::{AppError, Result},
};

pub async fn run(command: Command, config: &AppConfig) -> Result<()> {
    info!(
        component = "application",
        event = "configuration_loaded",
        configured_mode = %config.application.mode,
        strategy_version = %config.application.strategy_version,
        exchange = %config.exchange.name,
        symbol = %config.exchange.symbol,
        product_type = %config.exchange.product_type,
        margin_mode = %config.exchange.margin_mode,
        position_mode = %config.exchange.position_mode,
        leverage = config.exchange.leverage,
        database_url = %config.storage.database_url,
        batch_size = config.storage.batch_size,
        flush_interval_ms = config.storage.flush_interval_ms,
        log_directory = %config.logging.directory,
        mode = %config.application.mode,
        client_order_id = "",
        exchange_order_id = "",
        position_side = "",
        "設定已載入（不包含任何憑證）"
    );
    match command {
        Command::Run {
            mode,
            confirm_live_trading,
        } => {
            validate_live_confirmation(mode, confirm_live_trading)?;
            info!(component = "application", event = "run_requested", symbol = %config.exchange.symbol, mode = ?mode, client_order_id = "", exchange_order_id = "", position_side = "", "執行模式已通過啟動安全檢查");
        }
        other => {
            info!(component = "cli", event = "command_received", symbol = %config.exchange.symbol, mode = %config.application.mode, client_order_id = "", exchange_order_id = "", position_side = "", command = ?other, "Phase 1 CLI 指令已完成解析")
        }
    }
    Ok(())
}

fn validate_live_confirmation(mode: TradingMode, confirmed: bool) -> Result<()> {
    if mode == TradingMode::Live && !confirmed {
        return Err(AppError::LiveConfirmationRequired);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::validate_live_confirmation;
    use crate::cli::TradingMode;

    #[test]
    fn live_mode_requires_explicit_confirmation() {
        assert!(validate_live_confirmation(TradingMode::Live, false).is_err());
        assert!(validate_live_confirmation(TradingMode::Live, true).is_ok());
        assert!(validate_live_confirmation(TradingMode::Paper, false).is_ok());
    }
}
