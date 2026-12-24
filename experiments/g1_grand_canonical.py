"""G1: SGAT on ordering problems with no hard clauses (fixed chemical potential / collinear magnet). See notes/PREREG.md.
Stages: make | train | sgat <part> <nparts> | base <part> <nparts> | report
"""
import glob
import json
import os
import subprocess
import sys
import time

import numba as nb
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = os.environ.get("NS_G1_DATA", os.path.join(ROOT, "data", "g1")); OUT = os.path.join(ROOT, "results", "g1")
sys.path.insert(0, os.path.join(ROOT, "experiments"))
SGAT_S = 20.0


def shells(frac, n, dists):
    """Pairs (i<j) at each distance in dists (units of the conventional edge) under periodic boundaries."""
    N = len(frac); out = [[] for _ in dists]
    for i in range(N - 1):
        d = frac[i + 1:] - frac[i]; d -= n * np.round(d / n)
        r = np.sqrt((d ** 2).sum(1))
        for s, x in enumerate(dists):
            out[s] += [(i, int(i + 1 + k)) for k in np.where(np.abs(r - x) < 1e-6)[0]]
    return out


def instance(kind, n, rng):
    """Energy E = sum J_ij s_i s_j + h sum s_i, s = +-1, with integer J and h."""
    g = np.array([[a, b, c] for a in range(n) for b in range(n) for c in range(n)], float)
    if kind == "fcc":
        base = np.array([[0, 0, 0], [.5, .5, 0], [.5, 0, .5], [0, .5, .5]])
        f = (g[:, None] + base[None]).reshape(-1, 3)
        J = rng.normal(size=3) * [1, .5, .25]
        P = shells(f, n, [np.sqrt(.5), 1.0, np.sqrt(1.5)])
        I, K, W = [], [], []
        for p, j in zip(P, J):
            for a, b in p:
                I.append(a); K.append(b); W.append(round(100 * j))
        h = round(100 * rng.uniform(-3, 3)); N = len(f)
    else:
        P = shells(g, n, [1.0])[0]; N = len(g)
        I = [a for a, _ in P]; K = [b for _, b in P]; W = [round(100 * x) for x in rng.normal(size=len(P))]; h = 0
    return N, np.array(I), np.array(K), np.array(W, dtype=np.int64), int(h)


def write(path, N, I, K, W, h):
    """Weighted MaxSAT, soft clauses only. x_i true <=> s_i = +1. cost = E + sum|J| + N|h|."""
    L = []
    for i, k, w in zip(I + 1, K + 1, W):
        if w > 0: L += [(2 * w, i, k), (2 * w, -i, -k)]
        elif w < 0: L += [(-2 * w, i, -k), (-2 * w, -i, k)]
    if h: L += [(2 * abs(h), -(i + 1) if h > 0 else i + 1) for i in range(N)]
    with open(path + ".wcnf", "w") as f:
        f.write(f"p wcnf {N} {len(L)} {1 + sum(l[0] for l in L)}\n" +   # top above every weight: nothing is hard
                 "".join(" ".join(map(str, l)) + " 0\n" for l in L))
    np.savez(path + ".npz", N=N, I=I, K=K, W=W, h=h)


def make():
    for s in ("train", "test"): os.makedirs(os.path.join(D, s), exist_ok=True)
    rng = np.random.default_rng(1)
    for k in range(96):
        kind, n = [("fcc", 2), ("cub", 4), ("fcc", 3)][k % 3]
        write(os.path.join(D, "train", f"{kind}{n}_{k:03d}"), *instance(kind, n, rng))
    rng = np.random.default_rng(2)
    for kind, n in [("fcc", 2), ("fcc", 3), ("fcc", 4), ("fcc", 5), ("cub", 4), ("cub", 6), ("cub", 8)]:
        for s in range(3): write(os.path.join(D, "test", f"{kind}{n}_{s}"), *instance(kind, n, rng))
    # check: WCNF cost equals the energy formula for random states
    from c0_sgat import _exact_cost, _load_exact
    for p in sorted(glob.glob(os.path.join(D, "test", "*.wcnf")))[::5]:
        z = np.load(p[:-5] + ".npz"); s = rng.choice([-1, 1], int(z["N"])); ex = _load_exact(p)
        hv, c = _exact_cost(s > 0, *ex)
        assert hv == 0 and c == cost(s, z), (p, c, cost(s, z))
    print("made", len(glob.glob(D + "/train/*.wcnf")), "train,", len(glob.glob(D + "/test/*.wcnf")), "test; cost check passed")


def cost(s, z):
    return int((z["W"] * s[z["I"]] * s[z["K"]]).sum() + z["h"] * s.sum() + np.abs(z["W"]).sum() + int(z["N"]) * abs(int(z["h"])))


def train(epochs):
    import torch
    src = os.path.join(ROOT, "third_party", "SGAT-MS", "src"); sys.path.insert(0, src)
    from utils.data import SGATData
    fl = sorted(glob.glob(os.path.join(D, "train", "*.wcnf")))
    for name, part in (("train", fl[:80]), ("val", fl[80:])):
        data = []
        for f in part:
            d = SGATData(file_path=f, preload=False, device=torch.device("cpu")); d.quickLoad(); data.append(d.to_data(random_init=True))
        torch.save(data, os.path.join(D, name + ".pt"))
    plots = os.path.join(D, "plots"); os.makedirs(plots, exist_ok=True)
    cmd = [sys.executable, "main.py", "--dataset-train", D + "/train.pt", "--dataset-test", D + "/val.pt", "--epochs", str(epochs),
           "--layers", "6", "--heads", "2", "--hidden", "4", "--t-norm", "godel", "--optimizer", "Adam", "--lr", "0.002", "--batch-size", "4",
           "--output-epochs", "10", "--trans-prob", "1", "--edge_dimension", "4", "--normalization", "--dir", plots]
    t = time.time(); p = subprocess.run(cmd, cwd=src, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    json.dump({"cmd": cmd[1:], "rc": p.returncode, "s": time.time() - t, "out": p.stdout[-3000:], "err": p.stderr[-3000:]}, open(D + "/train_log.json", "w"), indent=1)
    print("rc", p.returncode, "seconds", round(time.time() - t), p.stdout[-600:], p.stderr[-600:])


def neigh(z):
    N = int(z["N"]); a = [[] for _ in range(N)]
    for i, k, w in zip(z["I"], z["K"], z["W"]): a[i].append((k, w)); a[k].append((i, w))
    ptr = np.cumsum([0] + [len(x) for x in a]); return ptr, np.array([k for x in a for k, _ in x]), np.array([w for x in a for _, w in x], float)


@nb.njit
def greedy(s, ptr, idx, w, h):
    N = len(s); moved = True
    while moved:
        moved = False
        for i in range(N):
            f = h
            for q in range(ptr[i], ptr[i + 1]): f += w[q] * s[idx[q]]
            if s[i] * f > 0: s[i] = -s[i]; moved = True
    return s


@nb.njit
def anneal(N, ptr, idx, w, h, sweeps, seed, T0):
    np.random.seed(seed)
    s = np.where(np.random.random(N) < .5, 1, -1)
    for t in range(sweeps):
        T = T0 * (0.01 ** (t / sweeps))
        for i in range(N):
            f = h
            for q in range(ptr[i], ptr[i + 1]): f += w[q] * s[idx[q]]
            dE = -2 * s[i] * f
            if dE <= 0 or np.random.random() < np.exp(-dE / T): s[i] = -s[i]
    return greedy(s, ptr, idx, w, h)


def tests(part, nparts):
    return sorted(glob.glob(os.path.join(D, "test", "*.wcnf")))[part::nparts]


def base(part, nparts):
    from ortools.sat.python import cp_model
    for p in tests(part, nparts):
        z = np.load(p[:-5] + ".npz"); z = {k: z[k] for k in z.files}; N = int(z["N"]); ptr, idx, w = neigh(z); h = float(z["h"])
        T0 = 2.0 * np.max([np.abs(w[ptr[i]:ptr[i + 1]]).sum() for i in range(N)]) / 3
        rng = np.random.default_rng(0); r = {"name": os.path.basename(p)[:-5], "N": N}
        r["random"] = float(np.mean([cost(rng.choice([-1, 1], N), z) for _ in range(200)]))
        anneal(N, ptr, idx, w, h, 2, 0, T0)     # compile
        for name, sweeps, budget in (("sa", 1000, 5.0), ("sa_long", 5000, 15.0)):
            t = time.time(); best, tb, k = 1 << 60, 0, 0
            while time.time() - t < budget:
                c = cost(anneal(N, ptr, idx, w, h, sweeps, 1000 * (name == "sa_long") + k, T0), z); k += 1
                if c < best: best, tb = c, time.time() - t
            r[name] = {"cost": best, "time_to_best_s": tb, "runs": k, "budget_s": budget}
        t = time.time(); g = []
        while time.time() - t < 5.0: g.append(cost(greedy(rng.choice([-1, 1], N), ptr, idx, w, h), z))
        r["greedy"] = {"cost": min(g), "median": float(np.median(g)), "runs": len(g)}
        m = cp_model.CpModel(); x = [m.NewBoolVar(f"x{i}") for i in range(N)]; obj = []
        for i, k, wt in zip(z["I"], z["K"], z["W"]):
            if wt == 0: continue
            b = m.NewBoolVar(""); m.AddBoolXOr([x[int(i)], x[int(k)], b]); obj.append((2 * int(wt), b))   # b = 1 iff alike
        off = sum(min(0, 2 * int(wt)) for wt in z["W"])
        m.Minimize(sum(c * b for c, b in obj) - off + 2 * int(z["h"]) * sum(x) + (2 * abs(int(z["h"])) * N if z["h"] < 0 else 0))
        s = cp_model.CpSolver(); s.parameters.max_time_in_seconds = 10; s.parameters.num_workers = 2
        st = s.Solve(m); r["cpsat"] = {"cost": int(round(s.ObjectiveValue())), "bound": float(s.BestObjectiveBound()), "status": s.StatusName(st)}
        json.dump(r, open(os.path.join(OUT, f"base_{r['name']}.json"), "w")); print(json.dumps(r), flush=True)


def sgat(part, nparts):
    import contextlib, io, torch
    torch.set_num_threads(2)
    from c0_sgat import _solve_exact_one, SGAT_SRC
    mid = sorted(os.listdir(D + "/plots"))[-1].split("_")[1]
    for p in tests(part, nparts):
        r = _solve_exact_one((p, D + "/plots", mid, SGAT_S, "cpu"))
        z = np.load(p[:-5] + ".npz"); z = {k: z[k] for k in z.files}; N = int(z["N"]); ptr, idx, w = neigh(z); h = float(z["h"])
        sys.path.insert(0, SGAT_SRC)
        from solver.gnn_solver import LSGNNSolver
        warm, raw, rnd = [], [], []; rng = np.random.default_rng(5)
        with contextlib.redirect_stdout(io.StringIO()):
            S = LSGNNSolver(model_dir=D + "/plots", model_id=mid, device=torch.device("cpu"))
            for _ in range(50):
                v = np.array(S.predict_initial_values(p)).reshape(-1)[:N]; s0 = np.where(v >= .5, 1, -1)
                raw.append(cost(s0, z)); warm.append(cost(greedy(s0.copy(), ptr, idx, w, h), z))
                rnd.append(cost(greedy(rng.choice([-1, 1], N), ptr, idx, w, h), z))
        r.update(name=os.path.basename(p)[:-5], N=N, forward_median=float(np.median(raw)), warm_median=float(np.median(warm)), rand_greedy_median=float(np.median(rnd)))
        json.dump(r, open(os.path.join(OUT, f"sgat_{r['name']}.json"), "w")); print(json.dumps(r), flush=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); a = sys.argv
    {"make": make, "train": lambda: train(int(a[2])), "base": lambda: base(int(a[2]), int(a[3])), "sgat": lambda: sgat(int(a[2]), int(a[3]))}[a[1]]()
