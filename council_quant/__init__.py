"""council_quant: shared backtesting, data and signal tooling for the trading council."""
from . import backtest, metrics, splits
from .data import CachedLoader

__version__ = "0.1.0"
__all__ = ["CachedLoader", "metrics", "splits", "backtest", "__version__"]
