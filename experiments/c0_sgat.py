"""C0 (exploratory, pre-registered in notes/PREREG.md): can SGAT (Moriyama & Inoue, NeurIPS 2025) solve materials MaxSAT?

Uses the authors' code unchanged (third_party/SGAT-MS, commit c1efa16, Apache-2.0); this script only prepares data
and calls it. Stages:
  convert : A1 repair instances (new WCNF format, 'h' = hard) and M1 fcc instances -> old WCNF format with hard
            clauses at weight top = 1 + total soft weight (SGAT's parser has no notion of hard clauses; it would
            read 'h' as weight 1.0 -- checked in src/utils/data.py, _parse_wcnf_lines).
  dataset : 70/30 split of A1 instances by crystal (seed 0) -> lists of PyG Data built by SGATData (torch.save).
  train   : the authors' src/main.py with their experiment1-2.sh settings (6 layers, 2 heads, hidden 4, Godel,
            Adam lr 2e-3, batch 4, trans-prob 1, edge dim 4, normalization); fewer epochs.
  solve   : the authors' LSGNNSolver (LS-SGAT) per instance with a time limit; cost < top means every hard clause
            holds. Compared with the exact optimum (A1, from results/a1/repairs.jsonl) or CP-SAT best/bound (M1).
Usage: python experiments/c0_sgat.py <stage> [options]   (not -I: the authors' modules import each other)
"""
import argparse
import glob
import json
import os
import random
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SGAT_SRC = os.path.join(ROOT, "third_party", "SGAT-MS", "src")
C0 = os.path.join(ROOT, "data", "c0")


def read_wcnf_any(path):
    """Read new-format ('h' hard) or old-format WCNF; return (nv, hard, soft[(w, clause)])."""
    hard, soft, nv, top = [], [], 0, None
    for line in open(path):
        s = line.split()
        if not s or s[0] == "c":
            continue
        if s[0] == "p":
            nv = int(s[2]); top = float(s[4]) if len(s) > 4 else None
            continue
        lits = [int(x) for x in s[1:-1]]
        nv = max([nv] + [abs(l) for l in lits])
        if s[0] == "h" or (top is not None and float(s[0]) >= top):
            hard.append(lits)
        else:
            soft.append((int(float(s[0])), lits))
    return nv, hard, soft


def write_old(path, nv, hard, soft):
    top = 1 + sum(w for w, _ in soft)
    with open(path, "w") as f:
        f.write(f"p wcnf {nv} {len(hard) + len(soft)} {top}\n")
        for c in hard:
            f.write(f"{top} " + " ".join(map(str, c)) + " 0\n")
        for w, c in soft:
            f.write(f"{w} " + " ".join(map(str, c)) + " 0\n")
    return top


def stage_convert(a):
    os.makedirs(os.path.join(C0, "a1"), exist_ok=True)
    meta = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "results", "a1", "wcnf", "*.wcnf"))):
        nv, hard, soft = read_wcnf_any(f)
        out = os.path.join(C0, "a1", os.path.basename(f))
        meta[os.path.basename(f)] = {"top": write_old(out, nv, hard, soft), "nv": nv, "n_hard": len(hard), "n_soft": len(soft)}
    # M1 fcc instances
    sys.path.insert(0, os.path.join(ROOT, "experiments"))
    from m1_maxsat_scaling import build, fcc_sites, pairs
    os.makedirs(os.path.join(C0, "m1"), exist_ok=True)
    for n in (2, 3, 4):
        frac = fcc_sites(n); N = len(frac); nn, nnn = pairs(frac, n)
        w = build(N, nn, nnn)
        name = f"fcc_{N}.wcnf"
        meta[name] = {"top": write_old(os.path.join(C0, "m1", name), w.nv, w.hard, list(zip(map(int, w.wght), w.soft))),
                      "nv": w.nv, "n_hard": len(w.hard), "n_soft": len(w.soft), "N_sites": N}
    json.dump(meta, open(os.path.join(C0, "meta.json"), "w"), indent=1)
    print(len(meta), "instances converted")


def stage_dataset(a):
    sys.path.insert(0, SGAT_SRC)
    import torch
    from utils.data import SGATData
    files = sorted(glob.glob(os.path.join(C0, "a1", "*.wcnf")))
    rng = random.Random(0)
    rng.shuffle(files)
    k = int(0.7 * len(files))
    split = {"train": sorted(files[:k]), "test": sorted(files[k:])}
    json.dump({s: [os.path.basename(f) for f in v] for s, v in split.items()}, open(os.path.join(C0, "split.json"), "w"), indent=1)
    for s, fl in split.items():
        data = []
        for f in fl:
            d = SGATData(file_path=f, preload=False, device=torch.device("cpu"))
            d.quickLoad()
            data.append(d.to_data(random_init=True))
        torch.save(data, os.path.join(C0, f"{s}.pt"))
        print(s, len(data))


def stage_train(a):
    plots = os.path.join(C0, "plots")
    os.makedirs(plots, exist_ok=True)
    before = set(os.listdir(plots))
    cmd = [sys.executable, "main.py", "--dataset-train", os.path.join(C0, "train.pt"), "--dataset-test", os.path.join(C0, "test.pt"),
           "--epochs", str(a.epochs), "--layers", "6", "--heads", "2", "--hidden", "4", "--t-norm", "godel",
           "--optimizer", "Adam", "--lr", "0.002", "--batch-size", "4", "--output-epochs", "10",
           "--trans-prob", "1", "--edge_dimension", "4", "--normalization", "--dir", plots]
    # = the authors' script/experiments/experiment1-2.sh settings, except the number of epochs
    if a.cuda:
        cmd += ["--cuda", a.cuda]
    t = time.time()
    p = subprocess.run(cmd, cwd=SGAT_SRC, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    new = sorted(set(os.listdir(plots)) - before)
    json.dump({"cmd": cmd, "returncode": p.returncode, "seconds": time.time() - t, "new_dirs": new,
               "stdout_tail": p.stdout[-3000:], "stderr_tail": p.stderr[-3000:]},
              open(os.path.join(C0, "train_log.json"), "w"), indent=1)
    print("new model dirs:", new, "seconds", round(time.time() - t))


def _solve_one(args):
    path, model_dir, model_id, timeout, device = args
    sys.path.insert(0, SGAT_SRC)
    import contextlib, io, torch
    from solver.gnn_solver import LSGNNSolver
    torch.manual_seed(1)
    t = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        solver = LSGNNSolver(model_dir=model_dir, model_id=model_id, device=torch.device(device))
        cost = solver.solve(path, timeout)
    return {"file": os.path.basename(path), "cost": int(cost), "seconds": time.time() - t}


def _load_exact(path):
    import numpy as np
    nv, hard, soft = read_wcnf_any(path)
    clauses = [(c, None) for c in hard] + [(c, w) for w, c in soft]
    lits = np.array([l for c, _ in clauses for l in c])
    cid = np.array([k for k, (c, _) in enumerate(clauses) for _ in c])
    is_hard = np.array([w is None for _, w in clauses])
    w = np.array([0 if w is None else w for _, w in clauses], dtype=float)
    return nv, lits, cid, is_hard, w


def _exact_cost(vals01, nv, lits, cid, is_hard, w):
    import numpy as np
    truth = vals01[np.abs(lits) - 1] == (lits > 0)
    sat = np.zeros(len(is_hard), dtype=bool)
    np.logical_or.at(sat, cid, truth)
    return int((~sat & is_hard).sum()), int(w[~sat].sum())


def _solve_exact_one(args):
    """LS-SGAT as published, but every candidate it visits is rounded to 0/1 and scored exactly; keep the best
    (fewest hard violations, then lowest soft cost). Generous to SGAT: it is credited with any point on its path."""
    path, model_dir, model_id, timeout, device = args
    sys.path.insert(0, SGAT_SRC)
    import contextlib, io, numpy as np, torch
    from solver.gnn_solver import LSGNNSolver
    torch.manual_seed(1)
    ex = _load_exact(path)
    best = {"hard_viol": 10**9, "soft_cost": 10**18, "n_candidates": 0}

    class Capture(LSGNNSolver):
        def _update_best(self, current_best, candidate_cost, candidate_values, epoch, n_clauses):
            v = candidate_values.detach().cpu().numpy().reshape(-1)[: ex[0]]
            hv, sc = _exact_cost(v >= 0.5, *ex)
            best["n_candidates"] += 1
            if (hv, sc) < (best["hard_viol"], best["soft_cost"]):
                best.update({"hard_viol": hv, "soft_cost": sc})
            return super()._update_best(current_best, candidate_cost, candidate_values, epoch, n_clauses)

    t = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        solver = Capture(model_dir=model_dir, model_id=model_id, device=torch.device(device))
        fuzzy = solver.solve(path, timeout)
    return {"file": os.path.basename(path), "fuzzy_cost": int(fuzzy), **best, "seconds": time.time() - t}


def stage_exact(a):
    import multiprocessing as mp
    plots = os.path.join(C0, "plots")
    if a.set == "a1":
        files = [os.path.join(C0, "a1", f) for f in json.load(open(os.path.join(C0, "split.json")))["test"]]
    else:
        files = sorted(glob.glob(os.path.join(C0, "m1", "*.wcnf")))
    out = []
    with mp.get_context("spawn").Pool(a.workers) as pool:
        for r in pool.imap(_solve_exact_one, [(f, plots, a.model_id, a.timeout, a.device) for f in files]):
            out.append(r)
            print(json.dumps(r), flush=True)
    json.dump({"set": a.set, "model_id": a.model_id, "timeout_s": a.timeout, "results": out},
              open(os.path.join(ROOT, "results", "c0", f"sgat_exact_{a.set}.json"), "w"), indent=1)


def stage_solve(a):
    import multiprocessing as mp
    meta = json.load(open(os.path.join(C0, "meta.json")))
    plots = os.path.join(C0, "plots")
    model_id = a.model_id or sorted((d for d in os.listdir(plots) if d.startswith("train_")), key=lambda d: int(d.split("_")[1]))[-1].split("_")[1]
    if a.set == "a1":
        files = [os.path.join(C0, "a1", f) for f in json.load(open(os.path.join(C0, "split.json")))["test"]]
    else:
        files = sorted(glob.glob(os.path.join(C0, "m1", "*.wcnf")))
    jobs = [(f, plots, model_id, a.timeout, a.device) for f in files]
    out = []
    with mp.get_context("spawn").Pool(a.workers) as pool:
        for r in pool.imap(_solve_one, jobs):
            m = meta[r["file"]]
            r["top"] = m["top"]; r["hard_ok"] = r["cost"] < m["top"]
            out.append(r)
            print(json.dumps(r), flush=True)
    json.dump({"set": a.set, "model_id": model_id, "timeout_s": a.timeout, "results": out},
              open(os.path.join(ROOT, "results", "c0", f"sgat_{a.set}.json"), "w"), indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["convert", "dataset", "train", "solve", "exact"])
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--cuda", default=None)
    ap.add_argument("--set", choices=["a1", "m1"], default="a1")
    ap.add_argument("--timeout", type=float, default=5)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--model-id", default=None)
    a = ap.parse_args()
    os.makedirs(os.path.join(ROOT, "results", "c0"), exist_ok=True)
    {"convert": stage_convert, "dataset": stage_dataset, "train": stage_train, "solve": stage_solve,
     "exact": stage_exact}[a.stage](a)


if __name__ == "__main__":
    main()
