"""Performance metrics."""
import numpy as np
import pandas as pd

from config import RISK_FREE_RATE, TRADING_DAYS


def _safe(a, b, default=0.0):
    return a / b if b not in (0, 0.0) and np.isfinite(b) else default


def compute_metrics(result, capital):
    eq = result["equity"]
    trades = result["trades"]
    final = float(eq.iloc[-1])
    total_ret = final / capital - 1
    years = max((eq.index[-1] - eq.index[0]).days / 365.25, 1 / 365.25)
    cagr = (final / capital) ** (1 / years) - 1 if final > 0 else -1.0

    daily = eq.groupby(eq.index.normalize()).last()
    rets = daily.pct_change().dropna()
    rf = (1 + RISK_FREE_RATE) ** (1 / TRADING_DAYS) - 1
    vol = float(rets.std(ddof=1)) if len(rets) > 1 else 0.0
    excess = float(rets.mean()) - rf if len(rets) else 0.0
    sharpe = _safe(excess, vol) * np.sqrt(TRADING_DAYS)
    downside = np.sqrt(np.mean(np.minimum(rets - rf, 0) ** 2)) if len(rets) else 0.0
    sortino = _safe(excess, downside) * np.sqrt(TRADING_DAYS)

    dd = (eq / eq.cummax() - 1)
    max_dd = float(-dd.min())
    calmar = _safe(cagr, max_dd)

    pnls = np.array([t["pnl"] for t in trades])
    wins, losses = pnls[pnls > 0], pnls[pnls <= 0]
    n = len(pnls)
    win_rate = _safe(len(wins), n)
    avg_win = float(wins.mean()) if len(wins) else 0.0
    avg_loss = float(abs(losses.mean())) if len(losses) else 0.0
    gl = abs(losses.sum())
    pf = float(wins.sum() / gl) if gl > 0 else (float("inf") if wins.sum() > 0 else 0.0)
    expectancy = win_rate * avg_win - (1 - win_rate) * avg_loss
    m = {
        "total_return_pct": total_ret * 100, "cagr_pct": cagr * 100,
        "annual_volatility_pct": vol * np.sqrt(TRADING_DAYS) * 100,
        "sharpe": sharpe, "sortino": sortino, "max_drawdown_pct": max_dd * 100, "calmar": calmar,
        "win_rate_pct": win_rate * 100, "profit_factor": pf, "expectancy": expectancy,
        "num_trades": n, "avg_win": avg_win, "avg_loss": avg_loss,
        "avg_win_loss_ratio": _safe(avg_win, avg_loss, float("inf") if avg_win > 0 else 0.0),
        "exposure_pct": result["exposure"] * 100,
        "initial_capital": capital, "final_equity": final,
    }
    return {k: (float(v) if isinstance(v, (np.floating, float)) else v) for k, v in m.items()}
