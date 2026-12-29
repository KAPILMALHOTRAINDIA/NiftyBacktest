"""Root shim so `python main.py ...` works from the repo root."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    here = Path(__file__).resolve().parent / "nse_backtester"
    sys.path.insert(0, str(here))
    sys.argv[0] = str(here / "main.py")
    runpy.run_path(str(here / "main.py"), run_name="__main__")
