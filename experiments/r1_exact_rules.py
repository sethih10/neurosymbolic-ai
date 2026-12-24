"""R1: MOD-ECL-style rule loss on multi-label property prediction with exact rules. See notes/PREREG.md.
Usage: python experiments/r1_exact_rules.py <n_train> <seed_from> <seed_to>
"""
import itertools
import json
import os
import sys
import time

import numpy as np
import torch
from sklearn.metrics import average_precision_score

torch.set_num_threads(2)
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SYS = ["tric", "mono", "orth", "tetr", "trig", "hexa", "cubi"]
L = ["metal", "g0.3", "g1", "g2", "g3", "h0.02", "h0.1", "h0.3", "m1", "m3"] + SYS + ["noncentro", "polar"]
ix = {l: i for i, l in enumerate(L)}
SGB = [2, 15, 74, 142, 167, 194, 230]
POLAR = set([1] + [3, 4, 5, 6, 7, 8, 9] + list(range(25, 47)) + list(range(75, 81)) + list(range(99, 111)) + [143, 144, 145, 146]
            + list(range(156, 162)) + list(range(168, 174)) + list(range(183, 187)))
R = [["-g3", "g2"], ["-g2", "g1"], ["-g1", "g0.3"], ["-g0.3", "-metal"], ["-h0.02", "h0.1"], ["-h0.1", "h0.3"], ["-m3", "m1"], SYS,
     ["-polar", "noncentro"], ["-cubi", "-polar"], ["-tric", "-noncentro", "polar"], ["-mono", "-noncentro", "polar"]]
R += [["-" + a, "-" + b] for a, b in itertools.combinations(SYS, 2)]
RULES = [[(ix[l.lstrip("-")], not l.startswith("-")) for l in c] for c in R]


def labels(t):
    sg = t["X"][:, -2].astype(int); assert sg.min() >= 1 and sg.max() <= 230
    g, h, m = t["gap"], t["ehull"], np.nan_to_num(t["mag"])
    cs = np.searchsorted(SGB, sg)
    Y = [g <= .01, g >= .3, g >= 1, g >= 2, g >= 3, h <= .02, h <= .1, h <= .3, m >= 1, m >= 3] + [cs == i for i in range(7)] + [~t["centro"], np.isin(sg, list(POLAR))]
    return np.array(Y).T.astype(np.float32)


def violated(B):
    """B: (n, labels) boolean -> (n, rules) boolean, True where the clause is false."""
    return np.stack([np.logical_and.reduce([B[:, i] != pos for i, pos in c]) for c in RULES], 1)


def rule_loss(p, name):
    tot = 0
    for c in RULES:
        q = torch.stack([1 - p[:, i] if pos else p[:, i] for i, pos in c], 1)      # degree to which each literal is false
        tot = tot + {"product": q.prod(1), "godel": q.min(1).values, "luk": torch.relu(q.sum(1) - (q.shape[1] - 1))}[name].mean()
    return tot / len(RULES)


def worlds():
    """All valid label sets, as independent blocks."""
    out = []
    for blk in (range(0, 5), range(5, 8), range(8, 10), range(10, 19)):
        blk = list(blk); rs = [c for c in RULES if all(i in blk for i, _ in c)]
        W = np.array(list(itertools.product([0, 1], repeat=len(blk))), bool); F = np.zeros((len(W), len(L)), bool); F[:, blk] = W
        ok = ~np.any([np.logical_and.reduce([F[:, i] != pos for i, pos in c]) for c in rs], axis=0); out.append((blk, W[ok]))
    assert sum(len([c for c in RULES if all(i in b for i, _ in c)]) for b, _ in out) == len(RULES)
    return out


def decode(p, W):
    lp, ln = np.log(np.clip(p, 1e-6, 1)), np.log(np.clip(1 - p, 1e-6, 1)); B = np.zeros(p.shape, bool)
    for blk, w in W: B[:, blk] = w[np.argmax(lp[:, blk] @ w.T + ln[:, blk] @ (~w).T, 1)]
    return B


def fit(Xtr, Ytr, Xva, Yva, Xun, arm, seed):
    torch.manual_seed(seed); name, lam, un = arm
    net = torch.nn.Sequential(torch.nn.Linear(Xtr.shape[1], 256), torch.nn.SiLU(), torch.nn.Dropout(.2), torch.nn.Linear(256, 256), torch.nn.SiLU(), torch.nn.Dropout(.2), torch.nn.Linear(256, len(L)))
    opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-3); bce = torch.nn.BCEWithLogitsLoss(); best, state, bad = 9e9, None, 0
    for ep in range(80):
        net.train(); perm = torch.randperm(len(Xtr))
        for b in perm.split(128):
            z = net(Xtr[b]); loss = bce(z, Ytr[b])
            if lam: loss = loss + lam * rule_loss(torch.sigmoid(z), name)
            if un: loss = loss + lam * rule_loss(torch.sigmoid(net(Xun[torch.randint(len(Xun), (256,))])), name)
            opt.zero_grad(); loss.backward(); opt.step()
        net.eval()
        with torch.no_grad(): v = bce(net(Xva), Yva).item()
        if v < best - 1e-4: best, state, bad = v, {k: x.clone() for k, x in net.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= 8: break
    net.load_state_dict(state); net.eval(); return net


if __name__ == "__main__":
    z = np.load(os.path.join(ROOT, "data", "jarvis", "table.npz")); t = {k: z[k] for k in z.files}
    ok = np.isfinite(t["mag"]) & np.isfinite(t["gap"]) & np.isfinite(t["ehull"]); t = {k: v[ok] for k, v in t.items()}
    Y = labels(t); nv = violated(Y > .5).any(1).sum(); print("materials", len(Y), "breaking an exact rule in the labels:", nv, flush=True); assert nv == 0
    X = t["X"][:, :50]                                        # composition statistics only (no structure)
    n, a, b = map(int, sys.argv[1:4]); out = os.path.join(ROOT, "results", "r1"); os.makedirs(out, exist_ok=True); W = worlds()
    ARMS = {"bce": (None, 0, 0)} | {f"{m}_{l}": (m, l, 0) for m in ("product", "godel", "luk") for l in (1, 10)} | {"product_1_unlab": ("product", 1, 1)}
    for seed in range(a, b):
        t0 = time.time(); rng = np.random.default_rng(seed); s = np.unique(t["chem"]); rng.shuffle(s); o = {c: i for i, c in enumerate(s)}
        idx = np.argsort([o[c] for c in t["chem"]], kind="stable"); te, va, tr, un = idx[-15000:], idx[-17000:-15000], idx[:n], idx[n:-17000]
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6; T = lambda i: torch.tensor((X[i] - mu) / sd).clamp(-8, 8); Yt = torch.tensor(Y); res = {}
        for k, arm in ARMS.items():
            net = fit(T(tr), Yt[tr], T(va), Yt[va], T(un), arm, seed)
            with torch.no_grad(): p = torch.sigmoid(net(T(te))).numpy()
            B = p >= .5; Dm = decode(p, W); y = Y[te] > .5
            res[k] = {"violation": float(violated(B).any(1).mean()), "macro_ap": float(np.mean([average_precision_score(y[:, j], p[:, j]) for j in range(len(L))])),
                      "all_right_raw": float((B == y).all(1).mean()), "all_right_decoded": float((Dm == y).all(1).mean()), "violation_decoded": float(violated(Dm).any(1).mean()),
                      "label_acc_raw": float((B == y).mean()), "label_acc_decoded": float((Dm == y).mean())}
        json.dump({"n": n, "seed": seed, "arms": res}, open(f"{out}/n{n}_s{seed}.json", "w"), indent=1); print(n, seed, round(time.time() - t0, 1), "s", flush=True)
