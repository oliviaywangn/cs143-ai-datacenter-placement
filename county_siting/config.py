from copy import deepcopy
from pathlib import Path
import json
import hashlib
import math
import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_config(path=None):
    with open(path or ROOT / "configs/baseline.yaml") as f:
        c = yaml.safe_load(f)
    validate(c)
    return c


def validate(c):
    for key in ["it_mw", "pue", "acres", "horizon"]:
        if not math.isfinite(c[key]) or c[key] <= 0:
            raise ValueError(f"{key} must be finite and positive")
    if c["pue"] < 1 or not 0 < c["utilization"] <= 1:
        raise ValueError("PUE must be >=1; utilization must be in (0,1]")
    for key in ["rate", "wue"]:
        if not math.isfinite(c[key]) or c[key] < 0:
            raise ValueError(f"{key} must be finite and nonnegative")
    for key in ["price_lambda", "humidity_share", "hazard_missing_penalty"]:
        if not math.isfinite(c[key]) or not 0 <= c[key] <= 1:
            raise ValueError(f"{key} must be in [0,1]")
    weights = c["weights"]
    if len(weights) != 5 or any(not math.isfinite(w) or w < 0 for w in weights) or abs(sum(weights)-1) > 1e-9:
        raise ValueError("Five finite nonnegative weights must sum to one")
    for key, options in {"land_mode": ["purchase", "lease"], "water_mode": ["source_year_proxy", "harmonized"],
                         "normalization": ["minmax", "percentile"], "hazard_set": ["four", "six"],
                         "proximity": ["benefit", "avoidance"], "ercot_view": ["all", "reported", "only"]}.items():
        if c[key] not in options:
            raise ValueError(f"Invalid {key}: choose {options}")
    if c["simulations"] < 1 or c["tie_tolerance"] <= 0:
        raise ValueError("Simulation count and tie tolerance must be positive")


def variant(c, **changes):
    result = deepcopy(c)
    result.update(changes)
    validate(result)
    return result


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:12]


def resolve(path):
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, indent=2, default=str, allow_nan=False) + "\n")
