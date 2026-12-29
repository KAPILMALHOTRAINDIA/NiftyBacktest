"""CLI entry point."""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import database as db  # noqa: E402
import data  # noqa: E402
import reports  # noqa: E402
from engine import run_backtest  # noqa: E402
from metrics import compute_metrics  # noqa: E402
from strategies import REGISTRY, get_strategy  # noqa: E402
from utils import setup_logging  # noqa: E402

log = logging.getLogger("main")
DEFAULT_ALL = ["sma_crossover", "rsi", "supertrend", "daily_orb"]


def do_backtest(conn, symbol, name, interval, start, end, capital, commission, slippage):
    symbol = symbol.upper()
    df = db.load_prices(conn, symbol, interval, start, end)
    if df.empty:
        raise SystemExit(f"No {interval} data for {symbol}. Run: python main.py download --symbols {symbol}")
    strat = get_strategy(name)
    if strat.intraday and interval == "day":
        raise SystemExit(f"Strategy '{name}' needs intraday data; use daily_orb for daily data")
    res = run_backtest(df, strat, capital, commission, slippage)
    m = compute_metrics(res, capital)
    db.register_strategy(conn, strat.name, strat.description, strat.params)
    bid = db.save_backtest(conn, symbol, name, interval, capital, res, m)
    conn.commit()
    reports.print_report(symbol, name, interval, m, bid)
    png = reports.plot_equity(res["equity"], f"{name} | {symbol} | {interval}", bid)
    print(f"Equity curve saved: {png}")
    return bid, m


def build_parser():
    p = argparse.ArgumentParser(prog="main.py", description="NSE backtester")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("download", help="download prices into SQLite")
    d.add_argument("--symbols", nargs="+", default=config.DEFAULT_SYMBOLS)
    d.add_argument("--interval", default="day")
    d.add_argument("--start", default=config.DEFAULT_START)
    d.add_argument("--end")
    d.add_argument("--source", choices=["yfinance", "kite"], default="yfinance")

    def common(s):
        s.add_argument("--symbol", required=True)
        s.add_argument("--interval", default="day")
        s.add_argument("--start"); s.add_argument("--end")
        s.add_argument("--capital", type=float, default=config.DEFAULT_CAPITAL)
        s.add_argument("--commission", type=float, default=config.COMMISSION)
        s.add_argument("--slippage", type=float, default=config.SLIPPAGE)

    b = sub.add_parser("backtest", help="run one strategy"); common(b)
    b.add_argument("--strategy", required=True, choices=list(REGISTRY))
    a = sub.add_parser("backtest-all", help="run all default strategies"); common(a)
    r = sub.add_parser("report", help="re-display a stored backtest")
    r.add_argument("--backtest-id", type=int, required=True)
    sub.add_parser("list-strategies")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    setup_logging()
    if args.cmd == "list-strategies":
        for n, c in REGISTRY.items():
            print(f"{n:15s} {c.description}  params={c.defaults}")
        return 0
    with db.connect() as conn:
        if args.cmd == "download":
            res = data.download(args.symbols, args.interval, args.start, args.end, args.source, conn)
            print({k: v for k, v in res.items()})
            return 0 if any(res.values()) else 1
        if args.cmd == "backtest":
            do_backtest(conn, args.symbol, args.strategy, args.interval, args.start, args.end,
                        args.capital, args.commission, args.slippage)
        elif args.cmd == "backtest-all":
            names = [n for n in DEFAULT_ALL if not (REGISTRY[n].intraday and args.interval == "day")]
            if args.interval != "day":
                names = [n for n in REGISTRY if n != "daily_orb"]
            rows = []
            for n in names:
                bid, m = do_backtest(conn, args.symbol, n, args.interval, args.start, args.end,
                                     args.capital, args.commission, args.slippage)
                rows.append((n, bid, m))
            reports.print_summary(rows)
        elif args.cmd == "report":
            bt = db.load_backtest(conn, args.backtest_id)
            if not bt:
                raise SystemExit(f"No backtest {args.backtest_id}")
            reports.print_report(bt["symbol"], bt["strategy"], bt["interval"], bt["metrics"], args.backtest_id)
            print("Equity curve saved:", reports.plot_equity(
                bt["equity"], f"{bt['strategy']} | {bt['symbol']}", args.backtest_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())
