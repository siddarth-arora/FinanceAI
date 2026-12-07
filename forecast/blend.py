"""Shrink a model forecast towards the historical mean, and guard flat inputs."""

from __future__ import annotations

import numpy as np

BLEND_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)

# The baseline frontier runs from GMV's expected return up to max(mu). When the
# span is near zero the target grid collapses and SLSQP fails (seen in probes
# at 1e-9; 0.5% worked). Below this span the profiles keep their previous
# targets, the same rule the harness applies to an unverified frontier.
MIN_FRONTIER_SPAN = 0.005


def blend(a: float, model: np.ndarray, hist: np.ndarray) -> np.ndarray:
    """``a * model + (1 - a) * hist``; ``a = 0`` is the current method."""
    return a * np.asarray(model) + (1 - a) * np.asarray(hist)


def choose_blend(model: np.ndarray, hist: np.ndarray, actual: np.ndarray,
                 grid: tuple[float, ...] = BLEND_GRID) -> float:
    """Pick ``a`` minimising squared error on validation rows only.

    Ties go to the smaller ``a`` (closer to the current method).
    """
    errors = [float(np.mean((blend(a, model, hist) - actual) ** 2)) for a in grid]
    return grid[int(np.argmin(errors))]


def frontier_span(mu: np.ndarray, gmv_weights: np.ndarray) -> float:
    """Distance from GMV's expected return to the frontier endpoint ``max(mu)``."""
    return float(np.max(mu) - np.asarray(gmv_weights) @ np.asarray(mu))
