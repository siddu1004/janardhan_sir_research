"""Heart v2: the canonical rhythm + drift forecaster plus a damped residual trend (SHELM v2).

Diagnosis (shelm/anatomy.py, dev seeds 220-224): heatwave episodes are warned at 0.56 against 0.81
for rhythm episodes. Heatwaves ramp the load for hours; the v1 drift pulls the last residual back toward
its 24 h mean, so it under-forecasts a ramp. v2 adds  damp * slope * h, where slope is the least-squares
slope of the area residual over the last TREND_STEPS steps. Only data up to step s is used.
"""
from __future__ import annotations

import numpy as np

from heartweb.heart import HeartForecaster, area_totals, rhythm_design, STEPS_PER_DAY

TREND_STEPS = 8
DAMP = 0.5


class HeartTrend(HeartForecaster):
    name = "Heart v2 (rhythm + drift + trend)"

    def __init__(self, areas, n_areas=3, damp=DAMP, k=TREND_STEPS):
        super().__init__(areas, n_areas)
        self.damp, self.k = damp, k
        x = np.arange(k) - (k - 1) / 2
        self.wx = x / (x ** 2).sum()

    def predict(self, s, Pd, Qd, h=4):
        pd = super().predict(s, Pd, Qd, h)
        if self.coef is None or s < self.k or self.damp == 0:
            return pd
        idx = np.arange(s - self.k + 1, s + 1)
        A = area_totals(Pd[idx], self.areas, self.n_areas)
        r = np.log(np.maximum(A, 1e-6)) - rhythm_design(idx) @ self.coef
        slope = self.wx @ r                                   # per step, per area
        return pd * np.exp(self.damp * slope * h)[self.areas]
