# NiftyBacktest
Nifty Backtest Program


## NSE Backtester

```bash
pip install -r nse_backtester/requirements.txt
python main.py download                       # 5+ NSE symbols via yfinance -> nse_backtester/nse_backtester.db
python main.py list-strategies
python main.py backtest --symbol RELIANCE --strategy supertrend --capital 100000
python main.py backtest-all --symbol RELIANCE
python main.py backtest --symbol RELIANCE --strategy orb --interval 15minute   # needs intraday data (Kite)
python main.py report --backtest-id 1
```

Signals are computed at bar close and filled at the next bar's open, with 0.05% commission + 0.05% slippage per side.
Results (trades, equity curve, metrics JSON) are stored in SQLite; equity PNGs go to `nse_backtester/output/`.
Kite credentials come from `KITE_API_KEY`, `KITE_API_SECRET`, `KITE_ACCESS_TOKEN` (install `kiteconnect`).
Add a strategy by subclassing `Strategy` in `strategies.py` and decorating with `@register`.
