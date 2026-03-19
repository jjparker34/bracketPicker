from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
SAVED_BRACKETS_DIR = DATA_DIR / "saved_brackets"
MODEL_PICKS_DIR = DATA_DIR / "model_pick_snapshots"


@dataclass(frozen=True)
class ModelWeights:
    model: float = 0.40
    vegas: float = 0.45
    context: float = 0.15


LOGISTIC_SCALE = 6.5
DEFAULT_SIMULATION_RUNS = 10000
DEFAULT_RANDOM_SEED = 2026
