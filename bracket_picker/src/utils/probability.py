from __future__ import annotations

import math


def logistic_probability(margin: float, scale: float) -> float:
    return 1.0 / (1.0 + math.exp(-margin / scale))


def implied_probability_from_moneyline(moneyline: int) -> float:
    if moneyline == 0:
        return 0.5
    if moneyline > 0:
        return 100 / (moneyline + 100)
    return abs(moneyline) / (abs(moneyline) + 100)


def clamp_probability(value: float) -> float:
    return max(0.01, min(0.99, value))
