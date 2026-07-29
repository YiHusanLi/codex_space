mod app;
mod cli;
mod config;
mod error;

use clap::Parser;
use tracing_subscriber::EnvFilter;

use crate::{cli::Cli, config::AppConfig};

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let cli = Cli::parse();
    let config = AppConfig::load(None)?;
    tracing_subscriber::fmt()
        .json()
        .with_env_filter(EnvFilter::try_new(&config.logging.level)?)
        .init();
    app::run(cli.command, &config).await?;
    Ok(())
}
