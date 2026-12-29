"""Global random-seed control for reproducible research runs."""
from __future__ import annotations

import os
import random

import numpy as np

SEED = 42


def set_seeds(seed: int = SEED) -> int:
    """Seed Python's ``random`` and NumPy. LightGBM is seeded via ``random_state`` in its params."""
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    return seed
