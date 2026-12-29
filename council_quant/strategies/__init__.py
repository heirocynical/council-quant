"""Strategy registry."""
from . import s4_multifactor, s8_lgbm_etf

STRATEGIES = {
    "s4": s4_multifactor,
    "s8": s8_lgbm_etf,
}
