"""Training: supervised BCE or nnPU, lead-time MSE, wind penalty, L1; Adam (complex-free Wirtinger
equivalent: phasors enter through real Re/Im parts) with wrapped phase; optional fractional-order GD
and FGSM min-max adversarial training."""
from __future__ import annotations

import copy
import math
import time

import numpy as np
import torch
import torch.nn.functional as F
from sklearn.metrics import average_precision_score

from .model import SHELM, GRUBase
from .data import H

torch.set_num_threads(4)


def tensors(P):
    return dict(Xn=torch.from_numpy(P["Xn"]), Zre=torch.from_numpy(P["Zn"].real.copy()),
                Zim=torch.from_numpy(P["Zn"].imag.copy()), E=torch.from_numpy(P["E"]),
                Tp=torch.from_numpy(P["Tp"]), line=torch.from_numpy(P["line"]).long(),
                y=torch.from_numpy(P["y"]), tte=torch.from_numpy(P["tte"].astype(np.float32)),
                m=torch.from_numpy(P["mt"]), wind=torch.from_numpy(P["wind"]))


IN = ("Xn", "Zre", "Zim", "E", "Tp", "line")


def predict(model, T, bs=256):
    model.eval()
    out, lead = [], []
    with torch.no_grad():
        for i in range(0, T["Xn"].shape[0], bs):
            lo, ld = model(*[T[k][i:i + bs] for k in IN])
            out.append(torch.sigmoid(lo)); lead.append(ld)
    return torch.cat(out).numpy(), torch.cat(lead).numpy()


def ap(model, T):
    p, _ = predict(model, T)
    m = T["m"].numpy()
    return average_precision_score(T["y"].numpy()[m], p[m])


def loss_fn(model, B, cfg, prior):
    logit, lead = model(*[B[k] for k in IN])
    m, y = B["m"], B["y"]
    lg, yy = logit[m], y[m]
    if cfg["pu"]:
        lab = B["lab"][m]                                   # labelled positives (the "database")
        unl = ~lab
        lp = F.softplus(-lg[lab]).mean() if lab.any() else lg.sum() * 0   # loss as positive
        ln_p = F.softplus(lg[lab]).mean() if lab.any() else lg.sum() * 0  # positives as negative
        ln_u = F.softplus(lg[unl]).mean()
        neg = ln_u - prior * ln_p
        L = prior * lp + torch.clamp(neg, min=0.0)          # nnPU (Kiryo et al. 2017)
    elif cfg["mil"]:
        # episode-level (multiple-instance) loss: one term per episode on the max logit over its
        # warning window [onset-H, onset-1]; it only asks that SOME step in the window alarms
        neg = m & (y == 0)
        wn = 1.0 + cfg["wind_w"] * B["wind"][neg].float()
        Ln = (F.softplus(logit[neg]) * wn).sum()
        pooled = F.max_pool1d(F.pad(logit[:, None, :], (H - 1, 0), value=-1e4), H, 1)[:, 0, :]
        last = (B["tte"] == 1) & (y > 0) & m
        Lp = F.softplus(-pooled[last]).sum() * cfg["pos_w"] * H
        L = (Ln + Lp) / (wn.sum() + cfg["pos_w"] * H * last.sum())
    else:
        w = torch.where(yy > 0, torch.full_like(yy, cfg["pos_w"]), torch.ones_like(yy))
        w = w + cfg["wind_w"] * (B["wind"][m] & (yy == 0)).float()
        L = (F.binary_cross_entropy_with_logits(lg, yy, reduction="none") * w).sum() / w.sum()
    pos = m & (y > 0) if not cfg["pu"] else m & B["lab"]
    if pos.any():
        L = L + cfg["lead_w"] * F.mse_loss(lead[pos], B["tte"][pos])
    return L + cfg["l1"] * model.l1()


DEFAULT = dict(kind="shelm", epochs=60, bs=64, lr=0.02, pos_w=20.0, wind_w=2.0, lead_w=0.05, l1=1e-4,
               pu=False, pu_frac=0.5, mil=False, opt="adam", frac_beta=0.9, adv_eps=0.0, patience=12, seed=0,
               use_gate=True, use_frac=True, use_phasor=True, core="linear")


def build_model(cfg, n_lines, n_phasor):
    if cfg["kind"] == "gru":
        return GRUBase()
    return SHELM(n_lines, n_phasor, cfg["use_gate"], cfg["use_frac"], cfg["use_phasor"], cfg["core"])


def fit(Ptr, Pva, cfg_over=None, verbose=True):
    cfg = {**DEFAULT, **(cfg_over or {})}
    torch.manual_seed(cfg["seed"]); rng = np.random.default_rng(cfg["seed"])
    Tr, Va = tensors(Ptr), tensors(Pva)
    if cfg["pu"]:   # emulate a positive-only database: a random fraction of positives is labelled
        lab = (Tr["y"] > 0) & torch.from_numpy(rng.random(Tr["y"].shape) < cfg["pu_frac"])
        Tr["lab"] = lab
        m = Tr["m"]
        prior = float((Tr["y"][m] > 0).float().mean())     # class prior: known in simulation (see doc)
    else:
        prior = None
    n_lines = int(Tr["line"].max()) + 1
    model = build_model(cfg, n_lines, Tr["Zre"].shape[-1])
    lr = cfg["lr"] if cfg["kind"] == "shelm" else 3e-3
    opt = torch.optim.Adam(model.parameters(), lr=lr) if cfg["opt"] == "adam" else None
    prev = {n: p.detach().clone() for n, p in model.named_parameters()}
    best, best_state, bad, t0 = -1, None, 0, time.time()
    N = Tr["Xn"].shape[0]
    for ep in range(cfg["epochs"]):
        model.train()
        for idx in np.array_split(rng.permutation(N), max(1, N // cfg["bs"])):
            B = {k: v[idx] for k, v in Tr.items()}
            if cfg["adv_eps"] > 0:                          # min-max: FGSM on the normalised inputs
                Xa = B["Xn"].clone().requires_grad_(True)
                Bx = {**B, "Xn": Xa}
                g, = torch.autograd.grad(loss_fn(model, Bx, cfg, prior), Xa)
                B = {**B, "Xn": (B["Xn"] + cfg["adv_eps"] * g.sign()).detach()}
            L = loss_fn(model, B, cfg, prior)
            model.zero_grad(); L.backward()
            if opt is not None:
                opt.step()
            else:                                           # fractional-order GD (Caputo-type step)
                b = cfg["frac_beta"]
                with torch.no_grad():
                    for n, p in model.named_parameters():
                        if p.grad is None:
                            continue
                        dist = (p - prev[n]).abs().clamp_min(1e-3) ** (1 - b) / math.gamma(2 - b)
                        prev[n] = p.detach().clone()
                        p -= cfg["lr"] * p.grad * dist
            model.wrap_phase()
        score = ap(model, Va)
        if verbose:
            print(f"  ep {ep:3d} val AP {score:.4f}  ({time.time() - t0:.0f}s)", flush=True)
        if score > best:
            best, best_state, bad = score, copy.deepcopy(model.state_dict()), 0
        else:
            bad += 1
            if bad >= cfg["patience"]:
                break
    model.load_state_dict(best_state)
    return model, best, time.time() - t0
