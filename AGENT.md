# AGENT.md — NSE Stock Backtester

## Role
You are a senior quantitative developer. Build a complete, modular, production-quality Python program that downloads historical data for NSE stocks, stores it in SQLite, runs multiple default (and custom) trading strategies on both **daily and intraday** timeframes, and produces market-standard performance reports after every backtest.

## Core Requirements
- **Language**: Python 3.10+
- **Database**: SQLite (file: `nse_backtester.db`)
- **Data sources** (support both):
  - `yfinance` (fallback / daily data, use `.NS` suffix, e.g. `RELIANCE.NS`, `^NSEI`)
  - **Zerodha Kite Connect** (preferred for intraday + accurate daily):
    - Read credentials **only** from environment variables:
      - `KITE_API_KEY`
      - `KITE_API_SECRET`
      - `KITE_ACCESS_TOKEN`
    - Use official `kiteconnect` library
    - Support intervals: `minute`, `5minute`, `15minute`, `30minute`, `60minute`, `day`
    - Instrument tokens for NSE equity and indices (e.g. RELIANCE, TCS, NIFTY 50, BANKNIFTY)
- **Default strategies** (must be implemented and runnable out of the box):
  1. SMA Crossover (fast=20, slow=50) — works on any timeframe
  2. RSI Mean Reversion (period=14, oversold=30, overbought=70)
  3. Supertrend (ATR period=10, multiplier=3.0) — classic long-only flip
  4. **Opening Range Breakout (ORB)** — true intraday version (default 15-minute range on 5min/15min data)
  5. Simple daily ORB approximation (for daily data fallback)
- **Timeframes supported**: Daily and Intraday (5min, 15min recommended)
- **After backtest**: Generate and display (console + optional file) market-standard reports containing at least:
  - Total Return (%)
  - CAGR (%)
  - Annualized Volatility
  - Sharpe Ratio (use risk-free rate = 6.5% for India, annualized)
  - Sortino Ratio
  - Max Drawdown (%)
  - Calmar Ratio
  - Win Rate (%)
  - Profit Factor
  - Expectancy (₹ or %)
  - Number of Trades
  - Average Win / Average Loss
  - Time in Market / Exposure (%)
  - Equity curve (save as PNG and print summary)
- Support long-only for simplicity (optional shorting flag later).
- Commission & slippage configurable (default: 0.05% per side + 0.05% slippage).
- Paper trading style position sizing: fixed % of equity or fixed quantity.
- Intraday sessions: respect NSE market hours (09:15–15:30 IST). Square-off open positions at end of day for pure intraday strategies.

## Project Structure (create exactly these files)
```
nse_backtester/
├── AGENT.md                  # this file
├── requirements.txt
├── README.md
├── main.py                   # CLI entry point
├── config.py                 # constants, risk-free rate, defaults
├── database.py               # SQLite schema + helpers
├── data.py                   # yfinance + Kite download + store/load
├── kite_data.py              # Zerodha Kite Connect historical data helper
├── strategies.py             # strategy classes / signal generators
├── engine.py                 # backtest engine (vectorized preferred)
├── metrics.py                # performance calculations
├── reports.py                # pretty console + file reports
└── utils.py                  # helpers (dates, logging, etc.)
```

## Database Schema (SQLite)

### Table: `stocks`
- `symbol` TEXT PRIMARY KEY
- `name` TEXT
- `sector` TEXT
- `instrument_token` INTEGER
- `added_at` TIMESTAMP

### Table: `prices`
- `symbol` TEXT
- `datetime` TIMESTAMP          # full timestamp for intraday, date-only for daily
- `interval` TEXT               # 'day', '5minute', '15minute', etc.
- `open` REAL
- `high` REAL
- `low` REAL
- `close` REAL
- `volume` INTEGER
- `adj_close` REAL
- PRIMARY KEY (symbol, datetime, interval)
- Index on (symbol, interval, datetime)

### Table: `strategies`
- `id` INTEGER PRIMARY KEY
- `name` TEXT UNIQUE
- `description` TEXT
- `params` TEXT (JSON)

### Table: `backtests`
- `id` INTEGER PRIMARY KEY
- `symbol` TEXT
- `strategy_name` TEXT
- `interval` TEXT
- `start_date` DATE
- `end_date` DATE
- `initial_capital` REAL
- `final_equity` REAL
- `created_at` TIMESTAMP
- Metrics columns or store as JSON in `metrics_json` TEXT

### Table: `trades`
- `id` INTEGER PRIMARY KEY
- `backtest_id` INTEGER
- `entry_datetime` TIMESTAMP
- `exit_datetime` TIMESTAMP
- `entry_price` REAL
- `exit_price` REAL
- `quantity` INTEGER
- `pnl` REAL
- `pnl_pct` REAL
- `side` TEXT  # LONG
- FOREIGN KEY (backtest_id) REFERENCES backtests(id)

### Table: `equity_curve`
- `backtest_id` INTEGER
- `datetime` TIMESTAMP
- `equity` REAL
- PRIMARY KEY (backtest_id, datetime)

## Default Strategies Implementation Notes

### 1. SMA Crossover
- Buy when fast SMA crosses above slow SMA
- Sell when fast SMA crosses below slow SMA
- Use only close prices

### 2. RSI Mean Reversion
- Buy when RSI < 30 and previous RSI >= 30 (or simple RSI < 30)
- Sell when RSI > 70
- Optional: exit on SMA or fixed hold

### 3. Supertrend (classic)
- Calculate ATR(10)
- Basic upper/lower bands: (high+low)/2 ± multiplier * ATR
- Ratcheting logic (band only moves in trend direction)
- Signal: flip to long when close > upper band, exit/short when close < lower band
- Implement vectorized version carefully (see standard Supertrend formulas)

### 4. Opening Range Breakout (ORB) — Intraday
- On 5min or 15min data:
  - Define opening range as first N minutes (default 15 min) high and low after 09:15 IST
  - Long entry: close breaks above OR high
  - Exit: close breaks below OR low, or end-of-day square-off at 15:15–15:25
  - Optional stop-loss / target
- Document parameters: range_minutes, interval

### 5. Daily ORB approximation
- For daily data only: long if close > previous day high, exit if close < previous day low
- Clearly mark as approximation (true ORB needs intraday)

## Performance Metrics Formulas (must match market standards)

- **Total Return** = (Final Equity / Initial Capital) - 1
- **CAGR** = (Final / Initial) ** (1 / years) - 1
- **Sharpe** = (mean(daily_returns) - rf_daily) / std(daily_returns) * sqrt(252)
  - rf_daily = (1 + 0.065)**(1/252) - 1
  - For intraday, still annualize from equity curve daily marks or use trade-based if preferred
- **Sortino** = (mean(daily_returns) - rf_daily) / downside_std * sqrt(252)
- **Max Drawdown** = max of (peak - trough) / peak on equity curve
- **Calmar** = CAGR / abs(MaxDD)
- **Win Rate** = winning_trades / total_trades
- **Profit Factor** = sum(winning_pnl) / abs(sum(losing_pnl))
- **Expectancy** = (win_rate * avg_win) - ((1-win_rate) * avg_loss)
- All calculations must handle edge cases (no trades, zero std, etc.)

## CLI Usage (main.py)
```bash
# Download daily data (yfinance or Kite)
python main.py download --symbols RELIANCE TCS INFY HDFCBANK NIFTY50 --interval day --start 2018-01-01 --source kite

# Download intraday (Kite required)
python main.py download --symbols RELIANCE TCS --interval 15minute --start 2024-01-01 --source kite

# Backtest daily
python main.py backtest --symbol RELIANCE --strategy supertrend --interval day --start 2020-01-01 --capital 100000

# Backtest intraday ORB
python main.py backtest --symbol RELIANCE --strategy orb --interval 15minute --start 2024-06-01 --capital 100000

python main.py backtest-all --symbol RELIANCE --interval day --capital 100000
python main.py report --backtest-id 5
python main.py list-strategies
```

Environment variables required for Kite:
```bash
export KITE_API_KEY=your_api_key
export KITE_API_SECRET=your_api_secret
export KITE_ACCESS_TOKEN=your_access_token
```

## Additional Requirements
- Use `pandas` + `numpy` for speed (vectorized signals preferred over pure loops).
- Store every backtest result and full equity curve in SQLite so reports can be regenerated later.
- Pretty console tables using `rich` or `tabulate` (optional dependency).
- Save equity curve plot as `equity_curve_{backtest_id}.png` using `matplotlib`.
- Logging with Python `logging`.
- Type hints throughout.
- `requirements.txt`:
  ```
  yfinance>=0.2.40
  kiteconnect>=5.0.0
  pandas>=2.2
  numpy>=1.26
  matplotlib>=3.8
  rich>=13.0
  python-dotenv>=1.0.0
  ```
- Load Kite credentials via `os.environ` or `python-dotenv` (`.env` file). Never hardcode secrets.
- Include a sample `README.md` with setup, Kite token generation steps, examples, and disclaimer (past performance ≠ future results, not financial advice).

## Acceptance Criteria
1. Running `python main.py download` (with `--source yfinance` or `--source kite`) populates SQLite with OHLCV for at least 5 NSE symbols on both `day` and `15minute` intervals (Kite required for reliable intraday).
2. All default strategies (including true ORB) can be backtested on both daily and intraday data without errors.
3. Report output contains every metric listed above with sensible values.
4. Equity curve PNG is generated.
5. Results persist in SQLite and can be re-queried.
6. Kite credentials are read only from environment variables.
7. Code is modular, commented, and easy to extend with new strategies or intervals.

## Implementation Order (recommended)
1. `config.py` + `database.py` (schema + connection, support interval + datetime)
2. `data.py` + `kite_data.py` (yfinance + Kite historical download + upsert prices, support interval)
3. `strategies.py` (signal generation functions that return a Series of 1/0/-1; include proper ORB)
4. `engine.py` (apply signals → trades + equity curve; handle intraday EOD square-off)
5. `metrics.py` (calculate all stats from trades + equity)
6. `reports.py` (format and print/save)
7. `main.py` (argparse CLI with --interval and --source)
8. Test end-to-end on RELIANCE (daily + 15minute) and NIFTY50

Start implementing now. Create all files, make the system runnable, and verify with a sample backtest.
