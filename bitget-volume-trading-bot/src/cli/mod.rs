use std::path::PathBuf;

use clap::{Parser, Subcommand, ValueEnum};

#[derive(Debug, Parser)]
#[command(name = "volume-bot", version, about = "Bitget 成交量交易系統")]
pub struct Cli {
    #[command(subcommand)]
    pub command: Command,
}

#[derive(Debug, Subcommand)]
pub enum Command {
    Run {
        #[arg(long, value_enum, default_value_t = TradingMode::Paper)]
        mode: TradingMode,
        #[arg(long)]
        confirm_live_trading: bool,
    },
    Status,
    Positions,
    Orders,
    Metrics,
    KillSwitch {
        #[command(subcommand)]
        command: KillSwitchCommand,
    },
    Replay {
        #[arg(long)]
        input: PathBuf,
        #[arg(long, default_value = "maximum")]
        speed: String,
    },
    Export {
        #[arg(long)]
        from: String,
        #[arg(long)]
        to: String,
        #[arg(long, default_value = "csv")]
        format: String,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, ValueEnum)]
pub enum TradingMode {
    Replay,
    Paper,
    Demo,
    Live,
}

#[derive(Debug, Subcommand)]
pub enum KillSwitchCommand {
    Status,
    Enable,
    Disable {
        #[arg(long)]
        confirm: bool,
    },
}
