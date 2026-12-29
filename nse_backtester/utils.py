import logging


def setup_logging(level=logging.INFO):
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def yf_symbol(symbol: str) -> str:
    from config import INDEX_MAP
    s = symbol.upper()
    if s in INDEX_MAP:
        return INDEX_MAP[s]
    if s.startswith("^") or s.endswith(".NS"):
        return s
    return s + ".NS"
