"""M1: how large must a crystal decoration problem be before exact MaxSAT gets slow? (exploratory, not pre-registered)

Problem: binary A/B decoration of an fcc supercell (n x n x n conventional cells, 4 n^3 sites) at fixed
composition 50/50, with pair interactions J1 > 0 (nearest neighbours prefer unlike pairs) and J2 < 0
(second neighbours prefer like pairs) -- a classic ordering (cluster-expansion-like) Hamiltonian.
Encoding (weighted partial MaxSAT, as in Huang et al. PRB 2016):
  x_i = 1 if site i holds B. For each pair, the energy is penalised when the pair is (dis)alike:
  like pair (x_i == x_j) costs |J1| for NN    -> soft clauses (x_i v x_j) and (~x_i v ~x_j), weight w1
  unlike pair costs |J2| for NNN              -> soft clauses (x_i v ~x_j) and (~x_i v x_j), weight w2
  composition sum x_i = N/2                   -> hard cardinality constraint (sequential counter / totalizer)
Solver: RC2 (exact, from python-sat). Also reports a greedy+swap local search for comparison.
Usage: python -I experiments/m1_maxsat_scaling.py results/m1
"""
import itertools
import json
import os
import random
import sys
import time
import multiprocessing as mp

import numpy as np
from pysat.card import CardEnc, EncType
from pysat.examples.rc2 import RC2
from pysat.formula import WCNF

W1, W2 = 2, 1   # integer weights: |J1| = 2, |J2| = 1


def fcc_sites(n):
    base = np.array([[0, 0, 0], [0.5, 0.5, 0], [0.5, 0, 0.5], [0, 0.5, 0.5]])
    pts = [(b + np.array(c)) for c in itertools.product(range(n), repeat=3) for b in base]
    return np.array(pts) / n          # fractional coordinates in the supercell


def pairs(frac, n):
    N = len(frac)
    nn, nnn = [], []
    d_nn, d_nnn = (0.5 ** 0.5) / n, 1.0 / n   # in units of the supercell edge
    for i in range(N):
        d = frac[i + 1:] - frac[i]
        d -= np.round(d)
        r = np.sqrt((d ** 2).sum(1))
        for k in np.where(np.abs(r - d_nn) < 1e-6)[0]:
            nn.append((int(i), int(i + 1 + k)))
        for k in np.where(np.abs(r - d_nnn) < 1e-6)[0]:
            nnn.append((int(i), int(i + 1 + k)))
    return nn, nnn


def energy(x, nn, nnn):
    return sum(W1 for i, j in nn if x[i] == x[j]) + sum(W2 for i, j in nnn if x[i] != x[j])


def build(N, nn, nnn):
    w = WCNF()
    v = lambda i: i + 1
    for i, j in nn:
        w.append([v(i), v(j)], weight=W1)
        w.append([-v(i), -v(j)], weight=W1)
    for i, j in nnn:
        w.append([v(i), -v(j)], weight=W2)
        w.append([-v(i), v(j)], weight=W2)
    card = CardEnc.equals(lits=[v(i) for i in range(N)], bound=N // 2, top_id=N, encoding=EncType.seqcounter)
    for c in card.clauses:
        w.append(c)
    return w


def rc2_solve(args):
    N, nn, nnn, q = args
    w = build(N, nn, nnn)
    t = time.time()
    with RC2(w) as r:
        m = r.compute()
    x = [1 if m[i] > 0 else 0 for i in range(N)]
    q.put({"time_s": time.time() - t, "energy": energy(x, nn, nnn), "n_clauses": len(w.soft) + len(w.hard)})


def local_search(N, nn, nnn, seed=0, sweeps=200):
    rng = random.Random(seed)
    x = [1] * (N // 2) + [0] * (N - N // 2)
    rng.shuffle(x)
    nb = [[] for _ in range(N)]
    for i, j in nn:
        nb[i].append((j, W1, True)); nb[j].append((i, W1, True))
    for i, j in nnn:
        nb[i].append((j, W2, False)); nb[j].append((i, W2, False))

    def site_e(i, xi):
        return sum(w for j, w, like in nb[i] if (xi == x[j]) == like)
    t = time.time()
    T0 = 2.0
    for s in range(sweeps):
        T = T0 * (1 - s / sweeps) + 1e-3
        for _ in range(N):
            a, b = rng.randrange(N), rng.randrange(N)
            if x[a] == x[b]:
                continue
            e0 = site_e(a, x[a]) + site_e(b, x[b])
            x[a], x[b] = x[b], x[a]
            e1 = site_e(a, x[a]) + site_e(b, x[b])
            if e1 > e0 and rng.random() > np.exp(-(e1 - e0) / T):
                x[a], x[b] = x[b], x[a]
    return {"time_s": time.time() - t, "energy": energy(x, nn, nnn)}


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    TIMEOUT = 120
    res = []
    for n in (1, 2, 3, 4, 5, 6):
        frac = fcc_sites(n)
        N = len(frac)
        nn, nnn = pairs(frac, n)
        row = {"n_cells": n, "N_sites": N, "n_nn": len(nn), "n_nnn": len(nnn)}
        q = mp.Queue()
        p = mp.Process(target=rc2_solve, args=((N, nn, nnn, q),))
        p.start(); p.join(TIMEOUT)
        if p.is_alive():
            p.terminate(); p.join()
            row["rc2"] = {"time_s": None, "timeout_s": TIMEOUT}
        else:
            row["rc2"] = q.get()
        row["sa"] = local_search(N, nn, nnn)
        res.append(row)
        print(json.dumps(row), flush=True)
        if row["rc2"].get("time_s") is None and n >= 4:
            break
    json.dump({"note": "binary fcc decoration, 50/50, J1(NN unlike)=2, J2(NNN like)=1; RC2 exact; SA = swap annealing, 200 sweeps",
               "rows": res}, open(os.path.join(out_dir, "scaling.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
