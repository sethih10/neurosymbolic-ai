"""Q1 harder baselines (deviation 1): value filter, mean score, direct + facts. Same splits and models as q1_specs.py.
Usage: python experiments/q1_controls.py <n_train> <split_from> <split_to>
"""
import json
import os
import sys
import time

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import average_precision_score

from q1_specs import ROOT, proba, score
from q_specs import CRISP, PRED, SPECS, spec_cols, spec_truth

z = np.load(os.path.join(ROOT, "data", "jarvis", "table.npz")); t = {k: z[k] for k in z.files}
n, a, b = map(int, sys.argv[1:4]); X = t["X"]; need = sorted({l.lstrip("!") for s in SPECS for cl in SPECS[s] for l in cl} - CRISP)
for seed in range(a, b):
    t0 = time.time(); rng = np.random.default_rng(seed); s_ = np.unique(t["chem"]); rng.shuffle(s_); o = {c: i for i, c in enumerate(s_)}
    rank = np.array([o[c] for c in t["chem"]]); idx = np.argsort(rank, kind="stable"); tr = rank <= rank[idx[n - 1]]
    P, V = {}, {"toxic": t["toxic"], "centro": t["centro"]}
    for k in need:
        ok = tr & np.all([np.isfinite(t[c]) for c in PRED[k][0]], axis=0); P[k] = proba(X[ok], PRED[k][1](t)[ok], X, seed)
    for c in ("ehull", "gap", "mag", "K", "G", "eps", "spill"):
        ok = tr & np.isfinite(t[c]); V[c] = ExtraTreesRegressor(200, min_samples_leaf=2, max_features=0.3, n_jobs=2, random_state=seed).fit(X[ok], t[c][ok]).predict(X)
    for k in CRISP: P[k] = PRED[k][1](t).astype(float)
    rows = []
    for sp in SPECS:
        lab = np.all([np.isfinite(t[c]) for c in spec_cols(sp)], axis=0); y = spec_truth(t, sp); te = ~tr & lab; trl = tr & lab; yy = y[te]
        lit = lambda l, v: 1 - v if l[0] == "!" else v
        facts = np.prod([P[c[0]] for c in SPECS[sp] if c[0] in CRISP] or [np.ones(len(y))], axis=0)
        met = sum(np.max([lit(l, PRED[l.lstrip("!")][1](V).astype(float)) for l in cl], axis=0) for cl in SPECS[sp])
        soft = [1 - np.prod([1 - lit(l, P[l.lstrip("!")]) for l in cl], axis=0) for cl in SPECS[sp] if cl[0] not in CRISP]
        S = {"product": score(P, sp, "product"), "value_filter": met - 1e-3 * V["ehull"], "mean": np.mean(soft, axis=0) * facts, "direct_facts": proba(X[trl], y[trl], X, seed) * facts}
        r = {"spec": sp, "n": n, "seed": seed}
        for m, v in S.items():
            v = v[te] + 1e-9 * rng.random(te.sum()); r["ap_" + m] = float(average_precision_score(yy, v)); r["hit_" + m] = int(yy[np.argsort(-v)[:100]].sum())
        rows.append(r)
    os.makedirs(f"{ROOT}/results/q1_controls", exist_ok=True); json.dump(rows, open(f"{ROOT}/results/q1_controls/n{n}_s{seed}.json", "w"), indent=1); print(n, seed, round(time.time() - t0, 1), "s", flush=True)
