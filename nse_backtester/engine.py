"""Backtest engine: signal at bar close, fill at next bar open (no look-ahead)."""
import math

import numpy as np
import pandas as pd

from config import COMMISSION, SLIPPAGE, POSITION_PCT


def run_backtest(df, strategy, capital=100_000.0, commission=COMMISSION, slippage=SLIPPAGE,
                 position_pct=POSITION_PCT, fixed_qty=None):
    if len(df) < 2:
        raise ValueError("Not enough price data")
    pos = strategy.generate(df).reindex(df.index).fillna(0).astype(int).to_numpy()
    o, c = df.open.to_numpy(), df.close.to_numpy()
    days = df.index.normalize()
    last_of_day = np.r_[days[1:] != days[:-1], True]

    cash, qty, entry_px, entry_ts, entry_cost = float(capital), 0, 0.0, None, 0.0
    trades, equity = [], np.empty(len(df))

    def buy(px, ts, equity_now):
        nonlocal cash, qty, entry_px, entry_ts, entry_cost
        fill = px * (1 + slippage)
        q = fixed_qty or math.floor(equity_now * position_pct / (fill * (1 + commission)))
        q = min(q, math.floor(cash / (fill * (1 + commission))))
        if q <= 0:
            return
        entry_cost = q * fill * (1 + commission)
        cash -= entry_cost
        qty, entry_px, entry_ts = q, fill, ts

    def sell(px, ts):
        nonlocal cash, qty
        fill = px * (1 - slippage)
        proceeds = qty * fill * (1 - commission)
        cash += proceeds
        pnl = proceeds - entry_cost
        trades.append({"entry_datetime": entry_ts, "exit_datetime": ts, "entry_price": entry_px,
                       "exit_price": fill, "quantity": qty, "pnl": pnl, "pnl_pct": pnl / entry_cost})
        qty = 0

    in_mkt = np.zeros(len(df), dtype=bool)
    n = len(df)
    for i in range(n):
        # execute the signal generated at the previous bar's close at this bar's open
        if i > 0 and not (strategy.intraday and last_of_day[i - 1]):
            want = pos[i - 1]
            if want and not qty:
                buy(o[i], df.index[i], cash + qty * c[i - 1])
            elif not want and qty:
                sell(o[i], df.index[i])
        # intraday: flatten at the session's last bar close
        if strategy.intraday and last_of_day[i] and qty:
            sell(c[i], df.index[i])
        elif strategy.intraday and i > 0 and last_of_day[i - 1] and qty:
            sell(o[i], df.index[i])
        in_mkt[i] = qty > 0
        equity[i] = cash + qty * c[i]
    # close any open position at the final close so trade stats include it
    if qty:
        sell(c[-1], df.index[-1])
        equity[-1] = cash
    eq = pd.Series(equity, index=df.index, name="equity")
    return {"equity": eq, "trades": trades, "exposure": float(in_mkt.mean())}
