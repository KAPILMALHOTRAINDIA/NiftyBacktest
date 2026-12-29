"""Strategies. Each returns a 0/1 'position' Series (desired long state after bar close).

To add a strategy: subclass Strategy, set name/description/params, implement
generate(df), and decorate with @register.
"""
import numpy as np
import pandas as pd

REGISTRY = {}


def register(cls):
    REGISTRY[cls.name] = cls
    return cls


def get_strategy(name, **params):
    if name not in REGISTRY:
        raise KeyError(f"Unknown strategy '{name}'. Available: {', '.join(REGISTRY)}")
    return REGISTRY[name](**params)


class Strategy:
    name = ""
    description = ""
    intraday = False      # True => engine squares off at the last bar of each session
    defaults = {}

    def __init__(self, **params):
        self.params = {**self.defaults, **params}

    def generate(self, df: pd.DataFrame) -> pd.Series:
        raise NotImplementedError


def _state(entry: pd.Series, exit_: pd.Series) -> pd.Series:
    """Stateful 0/1 series: 1 from entry until exit (loop is O(n), trivially cheap)."""
    pos, cur = np.zeros(len(entry), dtype=int), 0
    e, x = entry.to_numpy(), exit_.to_numpy()
    for i in range(len(pos)):
        if cur == 0 and e[i]:
            cur = 1
        elif cur == 1 and x[i]:
            cur = 0
        pos[i] = cur
    return pd.Series(pos, index=entry.index)


@register
class SMACrossover(Strategy):
    name = "sma_crossover"
    description = "Long when fast SMA is above slow SMA"
    defaults = {"fast": 20, "slow": 50}

    def generate(self, df):
        f = df.close.rolling(self.params["fast"]).mean()
        s = df.close.rolling(self.params["slow"]).mean()
        return ((f > s) & s.notna()).astype(int)


@register
class RSIMeanReversion(Strategy):
    name = "rsi"
    description = "Buy RSI<oversold, sell RSI>overbought"
    defaults = {"period": 14, "oversold": 30, "overbought": 70}

    def generate(self, df):
        p = self.params
        d = df.close.diff()
        up = d.clip(lower=0).ewm(alpha=1 / p["period"], adjust=False, min_periods=p["period"]).mean()
        dn = (-d.clip(upper=0)).ewm(alpha=1 / p["period"], adjust=False, min_periods=p["period"]).mean()
        rsi = 100 - 100 / (1 + up / dn.replace(0, np.nan))
        rsi = rsi.fillna(100.0).where(up.notna())  # no losses => RSI 100
        return _state(rsi < p["oversold"], rsi > p["overbought"])


def supertrend(df, period=10, mult=3.0):
    """Returns (direction series: 1 uptrend / -1 downtrend)."""
    h, l, c = df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
    pc = np.r_[np.nan, c[:-1]]
    tr = np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc)))
    tr[0] = h[0] - l[0]
    atr = pd.Series(tr).ewm(alpha=1 / period, adjust=False, min_periods=period).mean().to_numpy()
    mid = (h + l) / 2
    ub, lb = mid + mult * atr, mid - mult * atr
    n = len(c)
    fub, flb, direction = ub.copy(), lb.copy(), np.zeros(n, dtype=int)
    for i in range(1, n):
        if np.isnan(atr[i]):
            continue
        if np.isnan(fub[i - 1]):
            direction[i] = 1 if c[i] > mid[i] else -1
            continue
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or c[i - 1] > fub[i - 1]) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or c[i - 1] < flb[i - 1]) else flb[i - 1]
        if direction[i - 1] <= 0 and c[i] > fub[i]:
            direction[i] = 1
        elif direction[i - 1] >= 0 and c[i] < flb[i]:
            direction[i] = -1
        else:
            direction[i] = direction[i - 1] or (1 if c[i] > mid[i] else -1)
    return pd.Series(direction, index=df.index)


@register
class Supertrend(Strategy):
    name = "supertrend"
    description = "Long-only Supertrend flip (ATR 10, x3)"
    defaults = {"period": 10, "multiplier": 3.0}

    def generate(self, df):
        return (supertrend(df, self.params["period"], self.params["multiplier"]) == 1).astype(int)


@register
class DailyORB(Strategy):
    name = "daily_orb"
    description = "APPROXIMATION of ORB for daily data: long if close > prev high, exit if close < prev low"
    defaults = {}

    def generate(self, df):
        return _state(df.close > df.high.shift(1), df.close < df.low.shift(1))


@register
class IntradayORB(Strategy):
    name = "orb"
    description = "True intraday Opening Range Breakout (use 5minute/15minute data)"
    intraday = True
    defaults = {"range_minutes": 15, "squareoff": "15:15"}

    def generate(self, df):
        p = self.params
        day = df.index.normalize()
        tod = df.index.hour * 60 + df.index.minute
        open_m = 9 * 60 + 15
        in_range = (tod >= open_m) & (tod < open_m + p["range_minutes"])
        hh, mm = map(int, p["squareoff"].split(":"))
        sq = tod >= hh * 60 + mm
        rng_hi = df.high.where(in_range).groupby(day).transform("max")
        rng_lo = df.low.where(in_range).groupby(day).transform("min")
        after = (tod >= open_m + p["range_minutes"]) & ~sq
        entry = (df.close > rng_hi) & after
        exit_ = (df.close < rng_lo) | sq
        pos = np.zeros(len(df), dtype=int)
        cur, last_day = 0, None
        e, x, dd = entry.to_numpy(), exit_.to_numpy(), day
        for i in range(len(df)):
            if dd[i] != last_day:
                cur, last_day = 0, dd[i]
            if cur == 0 and e[i]:
                cur = 1
            elif cur == 1 and x[i]:
                cur = 0
            pos[i] = cur
        return pd.Series(pos, index=df.index)
