"""Data download (yfinance / Kite) and store/load."""
import logging

import pandas as pd

import database as db
from utils import yf_symbol

log = logging.getLogger(__name__)
YF_INTERVALS = {"day": "1d", "minute": "1m", "5minute": "5m", "15minute": "15m",
                "30minute": "30m", "60minute": "60m"}


def fetch_yfinance(symbol, interval="day", start=None, end=None) -> pd.DataFrame:
    import yfinance as yf
    df = yf.download(yf_symbol(symbol), start=start, end=end, interval=YF_INTERVALS[interval],
                     auto_adjust=False, progress=False)
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)
    if "adj close" in df.columns:
        df = df.rename(columns={"adj close": "adj_close"})
    if "adj_close" not in df.columns:
        df["adj_close"] = df["close"]
    df = df[["open", "high", "low", "close", "volume", "adj_close"]].dropna(subset=["close"])
    idx = pd.to_datetime(df.index)
    if idx.tz is not None:
        idx = idx.tz_convert("Asia/Kolkata").tz_localize(None)
    df.index = idx
    if interval == "day":
        df.index = df.index.normalize()
    df.index.name = "datetime"
    return df


def download(symbols, interval="day", start=None, end=None, source="yfinance", conn=None) -> dict:
    """Download and store; returns {symbol: rows}."""
    out = {}
    for sym in symbols:
        try:
            if source == "kite":
                from kite_data import fetch_kite
                df = fetch_kite(sym, interval, start, end)
            else:
                df = fetch_yfinance(sym, interval, start, end)
        except Exception as e:  # keep going on per-symbol failures
            log.error("%s: download failed: %s", sym, e)
            out[sym] = 0
            continue
        if df.empty:
            log.warning("%s: no data", sym)
            out[sym] = 0
            continue
        db.upsert_stock(conn, sym.upper())
        out[sym] = db.save_prices(conn, sym.upper(), interval, df)
        log.info("%s: stored %d rows", sym, out[sym])
    return out
