"""M1b: same fcc decoration problems as M1, solved with OR-Tools CP-SAT (exact, with a proven lower bound).
Checks whether RC2's slowness in M1 is the solver or the problem. Exploratory, not pre-registered.
Usage: python -I experiments/m1b_cpsat.py results/m1
"""
import json
import os
import sys
import time

from ortools.sat.python import cp_model

sys.path.insert(0, os.path.dirname(__file__))
from m1_maxsat_scaling import W1, W2, energy, fcc_sites, local_search, pairs  # noqa: E402

out_dir = sys.argv[1]
rows = []
for n in (1, 2, 3, 4):
    frac = fcc_sites(n)
    N = len(frac)
    nn, nnn = pairs(frac, n)
    m = cp_model.CpModel()
    x = [m.NewBoolVar(f"x{i}") for i in range(N)]
    m.Add(sum(x) == N // 2)
    terms = []
    for (i, j), w, like_cost in [(p, W1, True) for p in nn] + [(p, W2, False) for p in nnn]:
        e = m.NewBoolVar("")       # e = 1 iff the pair is unlike
        m.AddBoolXOr([x[i], x[j], e.Not()])
        terms.append(w * (e.Not() if like_cost else e))
    m.Minimize(sum(terms))
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = 120
    s.parameters.num_workers = 4
    t = time.time()
    st = s.Solve(m)
    sol = [int(s.Value(v)) for v in x]
    row = {"n_cells": n, "N_sites": N, "status": s.StatusName(st), "time_s": time.time() - t,
           "energy": energy(sol, nn, nnn), "lower_bound": s.BestObjectiveBound(),
           "sa_energy_best_of_5": min(local_search(N, nn, nnn, seed=k)["energy"] for k in range(5))}
    rows.append(row)
    print(json.dumps(row), flush=True)
json.dump({"note": "CP-SAT, 4 workers, 120 s limit; SA = best of 5 swap-annealing runs", "rows": rows},
          open(os.path.join(out_dir, "cpsat.json"), "w"), indent=1)
