"""SHELM v1 model (L1 phasor readout, L2 energy gate, L3 fractional memory) and the GRU baseline.

score logit s = b + G * (sum_{k,h} w_kh |m_kh| cos(arg m_kh - phi_kh) + sum_k v_k D^{alpha_k} x_k + u . x)
              + (1 - G) * c0
G = sigmoid((E - Phi_line) / kappa) * (1 - exp(-Tp / T0))          (C_phi = 1 in v1, see SHELM_V1.md)
D^alpha: Grunwald-Letnikov operator, J = 96 taps, learnable order alpha_k in (-0.95, 0.95) per channel
         (alpha < 0: long fractional memory; alpha > 0: fractional trend).
Heads: onset-within-1-h probability (main) and lead time 1..H steps.
"""
from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F

from .data import H
from .features import FEAT_CH as CHANNELS

GL_CH = ("L_now", "L_heart", "L_heart1", "sys_load", "L_bus_from")
J = 96


def gl_kernel(alpha: torch.Tensor, J: int = J) -> torch.Tensor:
    """Grunwald-Letnikov coefficients c_0..c_J for orders alpha (K,): c_j = c_{j-1} (1 - (alpha+1)/j)."""
    j = torch.arange(1, J + 1, dtype=alpha.dtype, device=alpha.device)
    r = 1 - (alpha[:, None] + 1) / j[None, :]
    c = torch.cumprod(r, dim=1)
    return torch.cat([torch.ones_like(alpha)[:, None], c], 1)            # (K, J+1)


class SHELM(nn.Module):
    def __init__(self, n_lines: int, n_phasor: int, use_gate=True, use_frac=True, use_phasor=True, core="linear"):
        super().__init__()
        self.core = core
        C = len(CHANNELS)
        self.use_gate, self.use_frac, self.use_phasor = use_gate, use_frac, use_phasor
        self.gl_idx = [CHANNELS.index(c) for c in GL_CH]
        K = len(GL_CH)
        self.alpha_raw = nn.Parameter(torch.zeros(K))
        self.v = nn.Parameter(torch.zeros(K))
        self.w = nn.Parameter(torch.zeros(n_phasor))
        self.phi = nn.Parameter(torch.zeros(n_phasor))
        self.u = nn.Parameter(torch.zeros(C))
        self.b = nn.Parameter(torch.tensor(0.0))
        self.c0 = nn.Parameter(torch.tensor(-4.0))
        self.Phi = nn.Parameter(torch.full((n_lines,), 0.9))           # per-line "work function"
        self.log_kappa = nn.Parameter(torch.tensor(math.log(0.05)))
        self.log_T0 = nn.Parameter(torch.tensor(math.log(1.0)))
        self.lead = nn.Linear(C + K + n_phasor, 1)
        if core == "mlp":                                  # small nonlinear core on the same features
            self.mlp = nn.Sequential(nn.Linear(C + K + n_phasor, 16), nn.Tanh(), nn.Linear(16, 1))

    def alpha(self):
        return 0.95 * torch.tanh(self.alpha_raw)

    def frac(self, Xn):                                    # Xn (B, T, C) -> (B, T, K)
        x = Xn[:, :, self.gl_idx].transpose(1, 2)          # (B, K, T)
        if not self.use_frac:
            return x.transpose(1, 2)
        k = gl_kernel(self.alpha()).flip(1)[:, None, :]    # (K, 1, J+1), causal after left pad
        y = F.conv1d(F.pad(x, (J, 0)), k, groups=x.shape[1])
        return y.transpose(1, 2)

    def gate(self, E, Tp, line):
        if not self.use_gate:
            return torch.ones_like(E)
        g = torch.sigmoid((E - self.Phi[line][:, None]) / self.log_kappa.exp())
        return g * (1 - torch.exp(-Tp / self.log_T0.exp()))

    def forward(self, Xn, Zre, Zim, E, Tp, line):
        D = self.frac(Xn)
        ph = Zre * torch.cos(self.phi) + Zim * torch.sin(self.phi)       # |m| cos(arg m - phi)
        if not self.use_phasor:
            ph = torch.zeros_like(ph)
        core = (ph * self.w).sum(-1) + (D * self.v).sum(-1) + (Xn * self.u).sum(-1)
        if self.core == "mlp":
            core = core + self.mlp(torch.cat([Xn, D, ph], -1)).squeeze(-1)
        G = self.gate(E, Tp, line)
        logit = self.b + G * core + (1 - G) * self.c0
        lead = 1 + (H - 1) * torch.sigmoid(self.lead(torch.cat([Xn, D, ph], -1)).squeeze(-1))
        return logit, lead

    def l1(self):
        return self.w.abs().sum() + self.v.abs().sum() + self.u.abs().sum()

    @torch.no_grad()
    def wrap_phase(self):                                  # wrapped phase update: phi in (-pi, pi]
        self.phi.copy_(torch.remainder(self.phi + math.pi, 2 * math.pi) - math.pi)


class GRUBase(nn.Module):
    """Deep baseline: GRU over the same normalised channels (no phasor, gate or fractional memory)."""

    def __init__(self, hidden=32):
        super().__init__()
        C = len(CHANNELS)
        self.gru = nn.GRU(C, hidden, batch_first=True)
        self.out = nn.Linear(hidden, 2)

    def forward(self, Xn, Zre, Zim, E, Tp, line):
        h, _ = self.gru(Xn)
        o = self.out(h)
        return o[..., 0], 1 + (H - 1) * torch.sigmoid(o[..., 1])

    def l1(self):
        return torch.tensor(0.0)

    def wrap_phase(self):
        pass
