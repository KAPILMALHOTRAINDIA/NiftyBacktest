"""Constants and defaults."""
from pathlib import Path

import os
DB_PATH = Path(os.environ.get("NSE_DB", Path(__file__).resolve().parent / "nse_backtester.db"))
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
RISK_FREE_RATE = 0.065
TRADING_DAYS = 252
COMMISSION = 0.0005   # per side
SLIPPAGE = 0.0005     # per side
DEFAULT_CAPITAL = 100_000.0
POSITION_PCT = 1.0    # fraction of equity per trade
DEFAULT_SYMBOLS = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "NIFTY50"]
INDEX_MAP = {"NIFTY50": "^NSEI", "BANKNIFTY": "^NSEBANK"}
DEFAULT_START = "2018-01-01"
MARKET_OPEN = "09:15"
MARKET_CLOSE = "15:30"
