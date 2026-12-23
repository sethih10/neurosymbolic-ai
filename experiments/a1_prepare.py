"""A1, step 1 (CPU): build the four arms for each rule-breaking generated crystal (pre-registered in notes/PREREG.md, A1).

For each strict-ionic crystal that breaks at least one of L1-L3 (relaxed figshare sets with CHGNet E_hull):
  orig   - unchanged
  maxsat - weighted partial MaxSAT re-decoration (fixed lattice, positions, composition):
           hard: one species per site, species counts fixed; soft (weight N+1): L1/L2/L3 clauses; soft (weight 1): keep
           original species. RC2 with a 60 s limit, CP-SAT on the same WCNF as fallback.
  random - random re-decoration changing as many sites as maxsat did
  ewald  - lowest-Ewald-energy re-decoration (formal oxidation states), exhaustive if <= 200,000 decorations, else
           best of 8 swap-annealing runs
Writes results/a1/repairs.jsonl (one record per crystal), results/a1/tasks.jsonl (structures to relax) and
results/a1/wcnf/<model>__<id>.wcnf (the MaxSAT instances, for C0).
Usage: python -I experiments/a1_prepare.py --out results/a1 [--cap 300] [--limit-models ...]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import itertools
import json
import math
import multiprocessing as mp
import os
import random
import sys
import signal
import time
import warnings
import zlib
from collections import Counter

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
import smact
from smact import screening
from pymatgen.analysis.ewald import EwaldSummation
from pymatgen.core import Composition, Structure
from pysat.card import CardEnc, EncType
from pysat.examples.rc2 import RC2
from pysat.formula import WCNF

from m0_rule_audit import (CLASSICAL_ANIONS, COV, L1_FACTOR, NEIGH_R, TIE, charge_analysis, local_rules,
                           reduced_counts)

MODELS = ["DiffCSP_CHGNet", "DiffCSPpp_CHGNet", "CrystalFormer_CHGNet", "SymmCD_CHGNet", "MatterGen_CHGNet"]
DATA = "data/wyformer_figshare"
M0B = "results/m0b"
RC2_TIMEOUT = 60
EXHAUSTIVE_MAX = 200_000


# ---------------------------------------------------------------- geometry -> clauses
def geometry(s: Structure):
    neigh = s.get_all_neighbors(NEIGH_R[0])
    if any(len(n) == 0 for n in neigh):
        neigh = s.get_all_neighbors(NEIGH_R[1])
    dmin_pair = {}
    shells = []
    for i, nb in enumerate(neigh):
        d0 = min(n.nn_distance for n in nb)
        shells.append(sorted({int(n.index) for n in nb if n.nn_distance <= d0 + TIE}))
        for n in nb:
            j = int(n.index)
            key = (min(i, j), max(i, j))
            dmin_pair[key] = min(dmin_pair.get(key, math.inf), float(n.nn_distance))
    return dmin_pair, shells


def build_wcnf(species: list[str], signs: dict[str, int], dmin_pair, shells):
    """Return (wcnf, var(i,s) function, species set, rule clause ids)."""
    N = len(species)
    S = sorted(set(species))
    k = {s: t for t, s in enumerate(S)}
    v = lambda i, s: 1 + i * len(S) + k[s]
    anions = [s for s in S if signs[s] < 0]
    cations = [s for s in S if signs[s] > 0]
    w = WCNF()
    top = N * len(S)
    # hard: exactly one species per site
    for i in range(N):
        w.append([v(i, s) for s in S])
        for a, b in itertools.combinations(S, 2):
            w.append([-v(i, a), -v(i, b)])
    # hard: species counts fixed
    cnt = Counter(species)
    for s in S:
        enc = CardEnc.equals(lits=[v(i, s) for i in range(N)], bound=cnt[s], top_id=top, encoding=EncType.seqcounter)
        for c in enc.clauses:
            w.append(c)
        top = max(top, enc.nv)
    W = N + 1
    rule_clauses = []
    # L1: no anion-anion bond
    for (i, j), d in dmin_pair.items():
        for a in anions:
            for b in anions:
                if d < L1_FACTOR * (COV.get(a, 1.5) + COV.get(b, 1.5)):
                    cl = [-v(i, a)] if i == j else [-v(i, a), -v(j, b)]
                    if i == j and a != b:
                        continue
                    rule_clauses.append(cl)
    # L2 / L3: nearest-neighbour shell must contain an atom of opposite sign
    for i, sh in enumerate(shells):
        for s in cations:
            rule_clauses.append([-v(i, s)] + [v(j, a) for j in sh for a in anions])
        for a in anions:
            rule_clauses.append([-v(i, a)] + [v(j, c) for j in sh for c in cations])
    rule_clauses = [list(c) for c in {tuple(sorted(set(c))) for c in rule_clauses}]
    for c in rule_clauses:
        w.append(c, weight=W)
    # minimal change
    for i, s in enumerate(species):
        w.append([v(i, s)], weight=1)
    return w, v, S, rule_clauses


def n_violated(clauses, model_set):
    return sum(not any((l > 0 and l in model_set) or (l < 0 and -l not in model_set) for l in c) for c in clauses)


# ---------------------------------------------------------------- solvers
class _Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def solve_rc2(w: WCNF, timeout=RC2_TIMEOUT):
    """Exact RC2 with a wall-clock limit (SIGALRM; works inside pool workers)."""
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(timeout)
    t = time.time()
    try:
        with RC2(w) as r:
            m = r.compute()
            return {"model": m, "cost": r.cost, "time_s": time.time() - t}
    except _Timeout:
        return None
    finally:
        signal.alarm(0)


def solve_cpsat(w: WCNF, timeout=120):
    from ortools.sat.python import cp_model
    m = cp_model.CpModel()
    nv = max([w.nv] + [abs(l) for c in w.hard + w.soft for l in c])
    x = [None] + [m.NewBoolVar(f"x{i}") for i in range(1, nv + 1)]
    lit = lambda l: x[l] if l > 0 else x[-l].Not()
    for c in w.hard:
        m.AddBoolOr([lit(l) for l in c])
    obj = []
    for c, wt in zip(w.soft, w.wght):
        r = m.NewBoolVar("")
        m.AddBoolOr([lit(l) for l in c] + [r])
        obj.append(int(wt) * r)
    m.Minimize(sum(obj))
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = timeout
    s.parameters.num_workers = 4
    t = time.time()
    st = s.Solve(m)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    model = [i if s.Value(x[i]) else -i for i in range(1, nv + 1)]
    return {"model": model, "cost": int(s.ObjectiveValue()), "time_s": time.time() - t,
            "status": s.StatusName(st)}


# ---------------------------------------------------------------- arms
def decode(model, N, S, v):
    ms = set(l for l in model if l > 0)
    out = []
    for i in range(N):
        hits = [s for s in S if v(i, s) in ms]
        assert len(hits) == 1, f"site {i}: {hits}"
        out.append(hits[0])
    return out


def with_species(s: Structure, species: list[str]) -> Structure:
    return Structure(s.lattice, species, s.frac_coords, coords_are_cartesian=False)


def random_arm(orig: list[str], d: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    N = len(orig)
    best, best_gap = list(orig), math.inf
    for _ in range(2000):
        idx = rng.sample(range(N), d)
        vals = [orig[i] for i in idx]
        rng.shuffle(vals)
        new = list(orig)
        for i, val in zip(idx, vals):
            new[i] = val
        h = sum(a != b for a, b in zip(new, orig))
        if abs(h - d) < best_gap:
            best, best_gap = new, abs(h - d)
        if h == d:
            break
    return best


def oxi_states(species: list[str]) -> dict[str, float] | None:
    comp = Composition(Counter(species))
    try:
        g = comp.oxi_state_guesses(max_sites=-1)
        if g:
            return {k: float(val) for k, val in g[0].items()}
    except Exception:
        pass
    # fallback: first charge-neutral, Pauling-ordered ICSD-2024 assignment
    els, cnt = reduced_counts(dict(comp.get_el_amt_dict()))
    sm = [smact.Element(e) for e in els]
    for ox in itertools.product(*[x.oxidation_states_icsd24 or [] for x in sm]):
        if sum(o * c for o, c in zip(ox, cnt)) == 0 and screening.pauling_test(ox, [x.pauling_eneg for x in sm]):
            return dict(zip(els, map(float, ox)))
    return None


def n_decorations(species):
    c = Counter(species)
    n = math.factorial(len(species))
    for k in c.values():
        n //= math.factorial(k)
    return n


def multiset_perms(items):
    c = Counter(items)
    keys = sorted(c)
    N = len(items)
    out = [None] * N

    def rec(pos):
        if pos == N:
            yield list(out)
            return
        for k in keys:
            if c[k]:
                c[k] -= 1
                out[pos] = k
                yield from rec(pos + 1)
                c[k] += 1
    yield from rec(0)


def ewald_arm(s: Structure, species: list[str], seed: int):
    ox = oxi_states(species)
    if ox is None:
        return None
    su = s.copy()
    su.add_oxidation_state_by_site([1.0] * len(su))
    M = EwaldSummation(su).total_energy_matrix

    def E(sp):
        q = np.array([ox[x] for x in sp])
        return float(q @ M @ q)
    nd = n_decorations(species)
    if nd <= EXHAUSTIVE_MAX:
        best = min(multiset_perms(species), key=E)
        method = "exhaustive"
    else:
        rng = random.Random(seed)
        best, bestE = None, math.inf
        N = len(species)
        for r in range(8):
            cur = list(species); rng.shuffle(cur); e = E(cur)
            T0 = abs(e) * 0.05 + 1e-3
            steps = 4000
            for t in range(steps):
                T = T0 * (1 - t / steps) + 1e-6
                a, b = rng.randrange(N), rng.randrange(N)
                if cur[a] == cur[b]:
                    continue
                cur[a], cur[b] = cur[b], cur[a]
                e2 = E(cur)
                if e2 <= e or rng.random() < math.exp(-(e2 - e) / T):
                    e = e2
                else:
                    cur[a], cur[b] = cur[b], cur[a]
            if e < bestE:
                best, bestE = list(cur), e
        method = "annealing"
    return {"species": best, "oxi": ox, "method": method, "n_decorations": nd, "E": E,
            }


# ---------------------------------------------------------------- driver
def load_structs(model, ids):
    csv.field_size_limit(10**9)
    out = {}
    with gzip.open(os.path.join(DATA, model, "data.csv.gz"), "rt", newline="") as fh:
        r = csv.reader(fh)
        h = next(r)
        i_id, i_s = h.index("material_id"), h.index("structure")
        i_e = h.index("chgnet_e_above_hull_corrected")
        for row in r:
            if row[i_id] in ids:
                try:
                    e = float(row[i_e])
                except ValueError:
                    e = None
                out[row[i_id]] = (Structure.from_dict(json.loads(row[i_s])), e)
    return out


def process(args):
    model, cid, s, ehull = args
    rec = {"model": model, "id": cid, "n_sites": len(s), "ehull_chgnet": ehull}
    species = [site.specie.symbol for site in s]
    els, cnt = reduced_counts(Counter(species))
    ch = charge_analysis(els, cnt, "icsd24", CLASSICAL_ANIONS)
    if ch["cls"] != "ionic":
        rec["skip"] = "not strict ionic on re-read"
        return rec, [], None
    signs = ch["signs"]
    rec["signs"] = signs
    before = local_rules(s, signs)
    rec["rules_before"] = {k: before[k] for k in ("L1", "L2", "L3")}
    dmin_pair, shells = geometry(s)
    w, v, S, rule_clauses = build_wcnf(species, signs, dmin_pair, shells)
    orig_model = set(v(i, sp) for i, sp in enumerate(species))
    rec["n_rule_clauses"] = len(rule_clauses)
    rec["rule_viol_before"] = n_violated(rule_clauses, orig_model)
    res = solve_rc2(w)
    solver = "rc2"
    if res is None:
        res = solve_cpsat(w)
        solver = "cpsat"
    if res is None:
        rec["skip"] = "solver failed"
        return rec, [], w
    new = decode(res["model"], len(species), S, v)
    new_model = set(v(i, sp) for i, sp in enumerate(new))
    changed = sum(a != b for a, b in zip(new, species))
    s_max = with_species(s, new)
    after = local_rules(s_max, signs)
    rec["maxsat"] = {"solver": solver, "time_s": res["time_s"], "cost": res["cost"], "changed": changed,
                     "rule_viol_after": n_violated(rule_clauses, new_model),
                     "rules_ok_geom": bool(after["L1"] and after["L2"] and after["L3"]),
                     "species": new}
    # consistency check between clause count and the audit's rules
    rec["check_clause_vs_audit"] = (rec["maxsat"]["rule_viol_after"] == 0) == rec["maxsat"]["rules_ok_geom"]
    tasks = [{"uid": f"{model}|{cid}|orig", "model": model, "id": cid, "arm": "orig", "structure": s.as_dict()}]
    if changed > 0:
        tasks.append({"uid": f"{model}|{cid}|maxsat", "model": model, "id": cid, "arm": "maxsat", "structure": s_max.as_dict()})
        rnd = random_arm(species, changed, seed=zlib.crc32(f"{model}|{cid}|random".encode()))
        s_rnd = with_species(s, rnd)
        ra = local_rules(s_rnd, signs)
        rec["random"] = {"changed": sum(a != b for a, b in zip(rnd, species)),
                         "rules_ok_geom": bool(ra["L1"] and ra["L2"] and ra["L3"]), "species": rnd}
        tasks.append({"uid": f"{model}|{cid}|random", "model": model, "id": cid, "arm": "random", "structure": s_rnd.as_dict()})
    ew = ewald_arm(s, species, seed=zlib.crc32(f"{model}|{cid}|ewald".encode()))
    if ew is not None:
        E = ew.pop("E")
        s_ew = with_species(s, ew["species"])
        ea = local_rules(s_ew, signs)
        rec["ewald"] = {**ew, "changed": sum(a != b for a, b in zip(ew["species"], species)),
                        "rules_ok_geom": bool(ea["L1"] and ea["L2"] and ea["L3"]),
                        "ewald_eV_per_atom": {"orig": E(species) / len(species), "maxsat": E(new) / len(species),
                                              "random": E(rec["random"]["species"]) / len(species) if "random" in rec else None,
                                              "ewald": E(ew["species"]) / len(species)}}
        if rec["ewald"]["changed"] > 0:
            tasks.append({"uid": f"{model}|{cid}|ewald", "model": model, "id": cid, "arm": "ewald", "structure": s_ew.as_dict()})
    else:
        rec["ewald"] = None
    return rec, tasks, w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/a1")
    ap.add_argument("--cap", type=int, default=300)
    ap.add_argument("--models", nargs="*", default=MODELS)
    ap.add_argument("--limit", type=int, default=0, help="smoke test: crystals per model")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "wcnf"), exist_ok=True)
    jobs = []
    pop = {}
    for m in a.models:
        rows = [json.loads(l) for l in open(os.path.join(M0B, m, "per_crystal.jsonl"))]
        brk = [r["id"] for r in rows if r.get("cls_strict") == "ionic" and not (r["L1_strict"] and r["L2_strict"] and r["L3_strict"])]
        rng = random.Random(0)
        sel = sorted(brk) if len(brk) <= a.cap else sorted(rng.sample(sorted(brk), a.cap))
        if a.limit:
            sel = sel[: a.limit]
        pop[m] = {"n_breakers": len(brk), "n_selected": len(sel)}
        st = load_structs(m, set(sel))
        jobs += [(m, cid, st[cid][0], st[cid][1]) for cid in sel if cid in st]
    print(json.dumps(pop), flush=True)
    t0 = time.time()
    n_tasks = 0
    pool = mp.get_context("fork").Pool(a.workers)
    with open(os.path.join(a.out, "repairs.jsonl"), "w") as fr, open(os.path.join(a.out, "tasks.jsonl"), "w") as ft:
        for k, (job, (rec, tasks, w)) in enumerate(zip(jobs, pool.imap(process, jobs, chunksize=2))):
            fr.write(json.dumps(rec) + "\n")
            for t in tasks:
                ft.write(json.dumps(t) + "\n")
            n_tasks += len(tasks)
            if w is not None:
                w.to_file(os.path.join(a.out, "wcnf", f"{job[0]}__{job[1]}.wcnf"))
            if (k + 1) % 50 == 0:
                print(f"{k + 1}/{len(jobs)} crystals, {n_tasks} tasks, {time.time() - t0:.0f} s", flush=True)
    json.dump({"population": pop, "n_crystals": len(jobs), "n_tasks": n_tasks, "seconds": time.time() - t0,
               "settings": {"rc2_timeout_s": RC2_TIMEOUT, "exhaustive_max": EXHAUSTIVE_MAX, "cap": a.cap}},
              open(os.path.join(a.out, "prepare_summary.json"), "w"), indent=1)
    print("done", len(jobs), "crystals", n_tasks, "tasks", f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
