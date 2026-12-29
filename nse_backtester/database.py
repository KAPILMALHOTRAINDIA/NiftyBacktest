"""SQLite schema + helpers."""
import json
import sqlite3
from contextlib import contextmanager

import pandas as pd

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS stocks(symbol TEXT PRIMARY KEY, name TEXT, sector TEXT,
  instrument_token INTEGER, added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS prices(symbol TEXT, datetime TIMESTAMP, interval TEXT,
  open REAL, high REAL, low REAL, close REAL, volume INTEGER, adj_close REAL,
  PRIMARY KEY(symbol, datetime, interval));
CREATE INDEX IF NOT EXISTS idx_prices ON prices(symbol, interval, datetime);
CREATE TABLE IF NOT EXISTS strategies(id INTEGER PRIMARY KEY, name TEXT UNIQUE,
  description TEXT, params TEXT);
CREATE TABLE IF NOT EXISTS backtests(id INTEGER PRIMARY KEY, symbol TEXT, strategy_name TEXT,
  interval TEXT, start_date DATE, end_date DATE, initial_capital REAL, final_equity REAL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, metrics_json TEXT);
CREATE TABLE IF NOT EXISTS trades(id INTEGER PRIMARY KEY, backtest_id INTEGER,
  entry_datetime TIMESTAMP, exit_datetime TIMESTAMP, entry_price REAL, exit_price REAL,
  quantity INTEGER, pnl REAL, pnl_pct REAL, side TEXT,
  FOREIGN KEY(backtest_id) REFERENCES backtests(id));
CREATE TABLE IF NOT EXISTS equity_curve(backtest_id INTEGER, datetime TIMESTAMP, equity REAL,
  PRIMARY KEY(backtest_id, datetime));
"""


@contextmanager
def connect(path=None):
    conn = sqlite3.connect(str(path or DB_PATH))
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def upsert_stock(conn, symbol, name=None, sector=None, token=None):
    conn.execute("INSERT OR IGNORE INTO stocks(symbol,name,sector,instrument_token) VALUES(?,?,?,?)",
                 (symbol, name, sector, token))


def save_prices(conn, symbol, interval, df: pd.DataFrame) -> int:
    rows = [(symbol, str(ts), interval, float(r.open), float(r.high), float(r.low), float(r.close),
             int(r.volume) if pd.notna(r.volume) else 0,
             float(r.adj_close) if pd.notna(r.adj_close) else float(r.close))
            for ts, r in df.iterrows()]
    conn.executemany("INSERT OR REPLACE INTO prices VALUES(?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def load_prices(conn, symbol, interval, start=None, end=None) -> pd.DataFrame:
    q = "SELECT datetime,open,high,low,close,volume,adj_close FROM prices WHERE symbol=? AND interval=?"
    args = [symbol, interval]
    if start:
        q += " AND datetime>=?"; args.append(str(start))
    if end:
        q += " AND datetime<=?"; args.append(str(end))
    df = pd.read_sql_query(q + " ORDER BY datetime", conn, params=args)
    df["datetime"] = pd.to_datetime(df["datetime"])
    return df.set_index("datetime")


def register_strategy(conn, name, description, params):
    conn.execute("INSERT OR REPLACE INTO strategies(name,description,params) VALUES(?,?,?)",
                 (name, description, json.dumps(params)))


def save_backtest(conn, symbol, strategy, interval, capital, result, metrics) -> int:
    eq = result["equity"]
    cur = conn.execute(
        "INSERT INTO backtests(symbol,strategy_name,interval,start_date,end_date,initial_capital,"
        "final_equity,metrics_json) VALUES(?,?,?,?,?,?,?,?)",
        (symbol, strategy, interval, str(eq.index[0].date()), str(eq.index[-1].date()), capital,
         float(eq.iloc[-1]), json.dumps(metrics)))
    bid = cur.lastrowid
    conn.executemany(
        "INSERT INTO trades(backtest_id,entry_datetime,exit_datetime,entry_price,exit_price,quantity,"
        "pnl,pnl_pct,side) VALUES(?,?,?,?,?,?,?,?,?)",
        [(bid, str(t["entry_datetime"]), str(t["exit_datetime"]), t["entry_price"], t["exit_price"],
          t["quantity"], t["pnl"], t["pnl_pct"], "LONG") for t in result["trades"]])
    conn.executemany("INSERT INTO equity_curve VALUES(?,?,?)",
                     [(bid, str(ts), float(v)) for ts, v in eq.items()])
    return bid


def load_backtest(conn, bid):
    row = conn.execute("SELECT symbol,strategy_name,interval,initial_capital,metrics_json "
                       "FROM backtests WHERE id=?", (bid,)).fetchone()
    if not row:
        return None
    eq = pd.read_sql_query("SELECT datetime,equity FROM equity_curve WHERE backtest_id=? ORDER BY datetime",
                           conn, params=[bid])
    eq = eq.set_index(pd.to_datetime(eq["datetime"]))["equity"]
    return {"symbol": row[0], "strategy": row[1], "interval": row[2], "capital": row[3],
            "metrics": json.loads(row[4]), "equity": eq}
