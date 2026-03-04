from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def wilson_ci(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if trials <= 0:
        return (math.nan, math.nan)

    p_hat = successes / trials
    denom = 1.0 + (z**2 / trials)
    center = (p_hat + (z**2 / (2.0 * trials))) / denom
    margin = (z / denom) * math.sqrt((p_hat * (1.0 - p_hat) / trials) + (z**2 / (4.0 * trials**2)))
    low = max(0.0, center - margin)
    high = min(1.0, center + margin)
    return (low, high)


def bootstrap_proportion_ci(
    values: Iterable[int | bool],
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 42,
) -> tuple[float, float]:
    values_arr = np.asarray(list(values), dtype=float)
    if values_arr.size == 0:
        return (math.nan, math.nan)

    rng = np.random.default_rng(seed)
    draws = rng.choice(values_arr, size=(n_boot, values_arr.size), replace=True)
    props = draws.mean(axis=1)
    return (float(np.quantile(props, alpha / 2.0)), float(np.quantile(props, 1.0 - alpha / 2.0)))

