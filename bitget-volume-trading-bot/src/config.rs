use serde::Deserialize;

use crate::error::Result;

#[derive(Clone, Debug, Deserialize)]
pub struct AppConfig {
    pub application: ApplicationConfig,
    pub exchange: ExchangeConfig,
    pub storage: StorageConfig,
    pub logging: LoggingConfig,
}

#[derive(Clone, Debug, Deserialize)]
pub struct ApplicationConfig {
    pub mode: String,
    pub strategy_version: String,
}

#[derive(Clone, Debug, Deserialize)]
pub struct ExchangeConfig {
    pub name: String,
    pub symbol: String,
    pub product_type: String,
    pub margin_mode: String,
    pub position_mode: String,
    pub leverage: u8,
}

#[derive(Clone, Debug, Deserialize)]
pub struct StorageConfig {
    pub database_url: String,
    pub batch_size: usize,
    pub flush_interval_ms: u64,
}

#[derive(Clone, Debug, Deserialize)]
pub struct LoggingConfig {
    pub level: String,
    pub directory: String,
}

impl AppConfig {
    pub fn load(profile: Option<&str>) -> Result<Self> {
        let mut builder = config::Config::builder()
            .add_source(config::File::with_name("config/default").required(true));

        if let Some(profile) = profile {
            builder = builder.add_source(
                config::File::with_name(&format!("config/{profile}"))
                    .required(profile != "default"),
            );
        }

        Ok(builder
            .add_source(config::Environment::with_prefix("VOLUME_BOT").separator("__"))
            .build()?
            .try_deserialize()?)
    }
}
