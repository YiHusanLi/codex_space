use thiserror::Error;

#[derive(Debug, Error)]
pub enum AppError {
    #[error("設定載入失敗: {0}")]
    Configuration(#[from] config::ConfigError),

    #[error("Live 模式必須明確提供 --confirm-live-trading")]
    LiveConfirmationRequired,
}

pub type Result<T> = std::result::Result<T, AppError>;
