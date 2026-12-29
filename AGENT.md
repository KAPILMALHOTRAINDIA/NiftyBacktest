# AGENT.md — NSE Stock Backtester

## Role
You are a senior quantitative developer. Build a complete, modular, production-quality Python program that downloads historical data for NSE stocks, stores it in SQLite, runs multiple default (and custom) trading strategies, and produces market-standard performance reports after every backtest.

## Core Requirements
- **Language**: Python 3.10+
- **Database**: SQLite (file: `nse_backtester.db`)
- **Data source**: `yfinance` (use `.NS` suffix, e.g. `RELIANCE.NS`, `TCS.NS`, `^NSEI` for Nifty 50)
- **Default strategies** (must be implemented and runnable out of the box):
  1. SMA Crossover (fast=20, slow=50)
  2. RSI Mean Reversion (period=14, oversold=30, overbought=70)
  3. Supertrend (ATR period=10, multiplier=3.0) — classic long-only flip
  4. Simple Opening Range Breakout style on daily data (first 15-min equivalent approximated by open vs previous close or high/low range; document the approximation)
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

## Project Structure (create exactly these files)
```
nse_backtester/
├── AGENT.md                  # this file
├── requirements.txt
├── README.md
├── main.py                   # CLI entry point
├── config.py                 # constants, risk-free rate, defaults
├── database.py               # SQLite schema + helpers
├── data.py                   # yfinance download + store/load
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
- `added_at` TIMESTAMP

### Table: `prices`
- `symbol` TEXT
- `date` DATE
- `open` REAL
- `high` REAL
- `low` REAL
- `close` REAL
- `volume` INTEGER
- `adj_close` REAL
- PRIMARY KEY (symbol, date)
- Index on (symbol, date)

### Table: `strategies`
- `id` INTEGER PRIMARY KEY
- `name` TEXT UNIQUE
- `description` TEXT
- `params` TEXT (JSON)

### Table: `backtests`
- `id` INTEGER PRIMARY KEY
- `symbol` TEXT
- `strategy_name` TEXT
- `start_date` DATE
- `end_date` DATE
- `initial_capital` REAL
- `final_equity` REAL
- `created_at` TIMESTAMP
- Metrics columns or store as JSON in `metrics_json` TEXT

### Table: `trades`
- `id` INTEGER PRIMARY KEY
- `backtest_id` INTEGER
- `entry_date` DATE
- `exit_date` DATE
- `entry_price` REAL
- `exit_price` REAL
- `quantity` INTEGER
- `pnl` REAL
- `pnl_pct` REAL
- `side` TEXT  # LONG
- FOREIGN KEY (backtest_id) REFERENCES backtests(id)

### Table: `equity_curve`
- `backtest_id` INTEGER
- `date` DATE
- `equity` REAL
- PRIMARY KEY (backtest_id, date)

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

### 4. Daily ORB-style
- Define opening range as first candle high-low or use previous day high/low breakout
- Document that true 15-min ORB requires intraday data (yfinance supports 5m/15m for limited history)
- Provide both daily approximation and a comment for future intraday extension

## Performance Metrics Formulas (must match market standards)

- **Total Return** = (Final Equity / Initial Capital) - 1
- **CAGR** = (Final / Initial) ** (1 / years) - 1
- **Sharpe** = (mean(daily_returns) - rf_daily) / std(daily_returns) * sqrt(252)
  - rf_daily = (1 + 0.065)**(1/252) - 1
- **Sortino** = (mean(daily_returns) - rf_daily) / downside_std * sqrt(252)
- **Max Drawdown** = max of (peak - trough) / peak on equity curve
- **Calmar** = CAGR / abs(MaxDD)
- **Win Rate** = winning_trades / total_trades
- **Profit Factor** = sum(winning_pnl) / abs(sum(losing_pnl))
- **Expectancy** = (win_rate * avg_win) - ((1-win_rate) * avg_loss)
- All calculations must handle edge cases (no trades, zero std, etc.)

## CLI Usage (main.py)
```bash
python main.py download --symbols RELIANCE.NS TCS.NS INFY.NS HDFCBANK.NS ^NSEI --start 2018-01-01
python main.py backtest --symbol RELIANCE.NS --strategy supertrend --start 2020-01-01 --capital 100000
python main.py backtest-all --symbol RELIANCE.NS --capital 100000
python main.py report --backtest-id 5
python main.py list-strategies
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
  pandas>=2.2
  numpy>=1.26
  matplotlib>=3.8
  rich>=13.0
  ```
- Include a sample `README.md` with setup, examples, and disclaimer (past performance ≠ future results, not financial advice).

## Acceptance Criteria
1. Running `python main.py download` populates SQLite with OHLCV for at least 5 NSE symbols.
2. All four default strategies can be backtested without errors.
3. Report output contains every metric listed above with sensible values.
4. Equity curve PNG is generated.
5. Results persist in SQLite and can be re-queried.
6. Code is modular, commented, and easy to extend with new strategies.

## Implementation Order (recommended)
1. `config.py` + `database.py` (schema + connection)
2. `data.py` (download + upsert prices)
3. `strategies.py` (signal generation functions that return a Series of 1/0/-1)
4. `engine.py` (apply signals → trades + equity curve)
5. `metrics.py` (calculate all stats from trades + equity)
6. `reports.py` (format and print/save)
7. `main.py` (argparse CLI)
8. Test end-to-end on RELIANCE.NS and ^NSEI

Start implementing now. Create all files, make the system runnable, and verify with a sample backtest.
