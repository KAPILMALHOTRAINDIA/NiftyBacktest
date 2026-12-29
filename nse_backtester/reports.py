"""Console + file reports."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from tabulate import tabulate

from config import OUTPUT_DIR

ROWS = [
    ("Initial Capital", "initial_capital", "{:,.2f}"), ("Final Equity", "final_equity", "{:,.2f}"),
    ("Total Return (%)", "total_return_pct", "{:.2f}"), ("CAGR (%)", "cagr_pct", "{:.2f}"),
    ("Annualized Volatility (%)", "annual_volatility_pct", "{:.2f}"),
    ("Sharpe Ratio (rf 6.5%)", "sharpe", "{:.2f}"), ("Sortino Ratio", "sortino", "{:.2f}"),
    ("Max Drawdown (%)", "max_drawdown_pct", "{:.2f}"), ("Calmar Ratio", "calmar", "{:.2f}"),
    ("Win Rate (%)", "win_rate_pct", "{:.2f}"), ("Profit Factor", "profit_factor", "{:.2f}"),
    ("Expectancy (Rs/trade)", "expectancy", "{:,.2f}"), ("Number of Trades", "num_trades", "{}"),
    ("Avg Win (Rs)", "avg_win", "{:,.2f}"), ("Avg Loss (Rs)", "avg_loss", "{:,.2f}"),
    ("Avg Win / Avg Loss", "avg_win_loss_ratio", "{:.2f}"),
    ("Time in Market (%)", "exposure_pct", "{:.2f}"),
]


def print_report(symbol, strategy, interval, metrics, backtest_id=None):
    title = f"{strategy} | {symbol} | {interval}" + (f" | backtest #{backtest_id}" if backtest_id else "")
    print(f"\n=== {title} ===")
    print(tabulate([(label, fmt.format(metrics[k])) for label, k, fmt in ROWS],
                   headers=["Metric", "Value"], tablefmt="simple"))


def plot_equity(equity, title, backtest_id):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"equity_curve_{backtest_id}.png"
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, height_ratios=[3, 1])
    a1.plot(equity.index, equity.values)
    a1.set_title(title); a1.set_ylabel("Equity (Rs)"); a1.grid(alpha=.3)
    dd = (equity / equity.cummax() - 1) * 100
    a2.fill_between(dd.index, dd.values, 0, color="tab:red", alpha=.4)
    a2.set_ylabel("Drawdown %"); a2.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)
    return path


def print_summary(rows):
    keys = [("Return%", "total_return_pct"), ("CAGR%", "cagr_pct"), ("Sharpe", "sharpe"),
            ("MaxDD%", "max_drawdown_pct"), ("Trades", "num_trades")]
    print("\n=== Summary ===")
    print(tabulate([[r[0], r[1]] + [f"{r[2][k]:.2f}" for _, k in keys] for r in rows],
                   headers=["Strategy", "ID"] + [h for h, _ in keys], tablefmt="simple"))
