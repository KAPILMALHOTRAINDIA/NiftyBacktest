"""Zerodha Kite Connect historical data. Credentials from env vars only."""
import os
from datetime import datetime

import pandas as pd

INSTRUMENT_TOKENS = {"RELIANCE": 738561, "TCS": 2953217, "INFY": 408065, "HDFCBANK": 341249,
                     "NIFTY50": 256265, "BANKNIFTY": 260105}
# Kite caps the date range per request by interval
MAX_DAYS = {"minute": 60, "5minute": 100, "15minute": 200, "30minute": 200, "60minute": 400, "day": 2000}


def _client():
    from kiteconnect import KiteConnect
    key, tok = os.environ.get("KITE_API_KEY"), os.environ.get("KITE_ACCESS_TOKEN")
    if not key or not tok or not os.environ.get("KITE_API_SECRET"):
        raise RuntimeError("Set KITE_API_KEY, KITE_API_SECRET and KITE_ACCESS_TOKEN")
    k = KiteConnect(api_key=key)
    k.set_access_token(tok)
    return k


def fetch_kite(symbol, interval, start, end=None) -> pd.DataFrame:
    token = INSTRUMENT_TOKENS.get(symbol.upper())
    if token is None:
        raise ValueError(f"No instrument token for {symbol}; add it to INSTRUMENT_TOKENS")
    kite = _client()
    start = pd.Timestamp(start)
    end = pd.Timestamp(end) if end else pd.Timestamp(datetime.now())
    step = pd.Timedelta(days=MAX_DAYS[interval])
    frames, cur = [], start
    while cur < end:
        nxt = min(cur + step, end)
        rows = kite.historical_data(token, cur, nxt, interval)
        if rows:
            frames.append(pd.DataFrame(rows))
        cur = nxt + pd.Timedelta(days=1)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames).drop_duplicates("date")
    df["datetime"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    if interval == "day":
        df["datetime"] = df["datetime"].dt.normalize()
    df["adj_close"] = df["close"]
    return df.set_index("datetime")[["open", "high", "low", "close", "volume", "adj_close"]]
