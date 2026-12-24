"""Q1: ranking materials against a multi-property specification with t-norm logic. See notes/PREREG.md.
Usage: python experiments/q1_specs.py <n_train> <split_from> <split_to>
"""
import json
import os
import sys
import time

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupKFold

from q_specs import CRISP, PRED, SPECS, lit_truth, spec_cols, spec_truth

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FRANK = [1e-6, 1e-3, 0.1, 10.0, 1e3, 1e6]     # s -> 0: min; s = 1: product (added below); s -> inf: Lukasiewicz


def tnorm(name, a, b, s=None):
    if name == "product": return a * b
    if name == "godel": return np.minimum(a, b)
    if name == "luk": return np.maximum(0, a + b - 1)
    if name == "frank":
        if s == 1.0: return a * b
        return np.log1p(np.expm1(a * np.log(s)) * np.expm1(b * np.log(s)) / (s - 1)) / np.log(s)


def score(p, spec, name, s=None):
    """p: dict literal-name -> probability. AND = t-norm, OR = dual t-conorm, NOT = 1 - p."""
    v = lambda l: 1 - p[l[1:]] if l.startswith("!") else p[l]
    out = None
    for cl in SPECS[spec]:
        c = None
        for l in cl: c = 1 - v(l) if c is None else tnorm(name, c, 1 - v(l), s)
        c = 1 - c; out = c if out is None else tnorm(name, out, c, s)
    return np.clip(np.nan_to_num(out), 0, 1)


def clf(seed):
    return ExtraTreesClassifier(200, min_samples_leaf=2, max_features=0.3, n_jobs=2, random_state=seed)


def proba(Xtr, y, Xte, seed):
    if y.min() == y.max(): return np.full(len(Xte), float(y[0]))
    return clf(seed).fit(Xtr, y).predict_proba(Xte)[:, 1]


def run(t, n, seed):
    rng = np.random.default_rng(seed); X = t["X"]
    sys_ = np.unique(t["chem"]); rng.shuffle(sys_)
    order = {c: i for i, c in enumerate(sys_)}; rank = np.array([order[c] for c in t["chem"]])
    idx = np.argsort(rank, kind="stable"); tr = np.zeros(len(rank), bool)
    tr[rank <= rank[idx[n - 1]]] = True                      # whole chemical systems, about n materials
    need = sorted({l.lstrip("!") for s in SPECS for cl in SPECS[s] for l in cl} - CRISP)
    P, OOF = {}, {}
    for k in need:
        ok = tr & np.all([np.isfinite(t[c]) for c in PRED[k][0]], axis=0); y = PRED[k][1](t)
        P[k] = proba(X[ok], y[ok], X, seed)
        o = np.full(len(X), np.nan); ii = np.where(ok)[0]
        for a, b in GroupKFold(3).split(ii, groups=rank[ii]): o[ii[b]] = proba(X[ii[a]], y[ii[a]], X[ii[b]], seed)
        OOF[k] = o
    for k in CRISP: P[k] = OOF[k] = PRED[k][1](t).astype(float)
    rows = []
    for sp in SPECS:
        lab = np.all([np.isfinite(t[c]) for c in spec_cols(sp)], axis=0); y = spec_truth(t, sp); te = ~tr & lab; trl = tr & lab
        S = {m: score(P, sp, m)[te] for m in ("product", "godel", "luk")}
        cand = [1.0] + FRANK; val = []                       # choose Frank's s on out-of-fold training predictions
        for s in cand:
            val.append(average_precision_score(y[trl], score({k: v[trl] for k, v in OOF.items()}, sp, "frank", s)) if y[trl].any() else 0)
        best = cand[int(np.argmax(val))]; S["frank"] = score(P, sp, "frank", best)[te]
        hard = {k: (v >= .5).astype(float) for k, v in P.items()}
        met = sum(np.max([(1 - hard[l[1:]]) if l[0] == "!" else hard[l] for l in cl], axis=0) for cl in SPECS[sp])
        S["crisp"] = met[te] + 1e-3 * rng.random(te.sum())
        S["direct"] = proba(X[trl], y[trl], X[te], seed); S["random"] = rng.random(te.sum())
        yy = y[te]; r = {"spec": sp, "n": n, "seed": seed, "pool": int(te.sum()), "base": float(yy.mean()), "train_pos": int(y[trl].sum()), "frank_s": best}
        for m, v in S.items():
            v = v + 1e-9 * rng.random(len(v))                # random tie-break
            r["ap_" + m] = float(average_precision_score(yy, v)); r["hit_" + m] = int(yy[np.argsort(-v)[:100]].sum())
        rows.append(r)
    return rows


if __name__ == "__main__":
    z = np.load(os.path.join(ROOT, "data", "jarvis", "table.npz")); t = {k: z[k] for k in z.files}
    n, a, b = map(int, sys.argv[1:4]); out = os.path.join(ROOT, "results", "q1"); os.makedirs(out, exist_ok=True)
    for seed in range(a, b):
        t0 = time.time(); rows = run(t, n, seed)
        json.dump(rows, open(f"{out}/n{n}_s{seed}.json", "w"), indent=1); print(n, seed, round(time.time() - t0, 1), "s", flush=True)
