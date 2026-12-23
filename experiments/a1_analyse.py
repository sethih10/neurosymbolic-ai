"""A1, step 3: analysis exactly as pre-registered (notes/PREREG.md, A1).
Usage: python -I experiments/a1_analyse.py results/a1
Writes results/a1/analysis.json and results/a1/fig_a1.png.
"""
import glob
import json
import math
import os
import sys
import warnings
from collections import defaultdict

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
from scipy.stats import wilcoxon
import matplotlib
matplotlib.use("agg")
import matplotlib.pyplot as plt
from pymatgen.core import Structure

from m0_rule_audit import local_rules

root = sys.argv[1]
reps = {(r["model"], r["id"]): r for r in map(json.loads, open(os.path.join(root, "repairs.jsonl")))}
relax = {}
for f in glob.glob(os.path.join(root, "relax", "*.jsonl")):
    for line in open(f):
        r = json.loads(line)
        relax[r["uid"]] = r
B = 10_000
rng = np.random.default_rng(0)


def boot_median(x):
    x = np.asarray(x)
    if len(x) == 0:
        return [float("nan")] * 2
    idx = rng.integers(0, len(x), size=(B, len(x)))
    m = np.median(x[idx], axis=1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def wil(x):
    x = np.asarray(x)
    x = x[x != 0]
    if len(x) < 10:
        return float("nan")
    return float(wilcoxon(x).pvalue)


def summ(x):
    x = [v for v in x if v is not None and math.isfinite(v)]
    return {"n": len(x), "median": float(np.median(x)) if x else None, "mean": float(np.mean(x)) if x else None,
            "ci95_median": boot_median(x), "wilcoxon_p": wil(x),
            "share_below_-0.01": float(np.mean(np.array(x) < -0.01)) if x else None}


rows = []
issues = defaultdict(int)
for (m, cid), rec in reps.items():
    if rec.get("skip"):
        issues["skipped: " + rec["skip"]] += 1
        continue
    e = {}
    ok = True
    for arm in ("orig", "maxsat", "random", "ewald"):
        r = relax.get(f"{m}|{cid}|{arm}")
        if r is None:
            continue
        if "error" in r:
            issues[f"relax error ({arm})"] += 1
            ok = False if arm == "orig" else ok
            continue
        e[arm] = r
    if "orig" not in e:
        issues["orig not relaxed"] += 1
        continue
    E0 = e["orig"]["e_per_atom"]
    row = {"model": m, "id": cid, "ehull_chgnet": rec.get("ehull_chgnet"), "changed": rec["maxsat"]["changed"],
           "fully_repaired_geom": rec["maxsat"]["rule_viol_after"] == 0,
           "viol_before": rec["rule_viol_before"], "viol_after": rec["maxsat"]["rule_viol_after"],
           "solver": rec["maxsat"]["solver"], "solver_s": rec["maxsat"]["time_s"],
           "converged": {a: e[a].get("converged") for a in e}}
    for arm in ("maxsat", "random", "ewald"):
        if arm in e:
            row["dE_" + arm] = e[arm]["e_per_atom"] - E0
    if rec.get("ewald") and rec["ewald"]["changed"] == 0:
        row["dE_ewald"] = 0.0          # Ewald minimum = original decoration
    if "maxsat" in e:
        s_fin = Structure.from_dict(e["maxsat"]["final"])
        lr = local_rules(s_fin, rec["signs"])
        row["maxsat_rules_ok_after_relax"] = bool(lr["L1"] and lr["L2"] and lr["L3"])
    rows.append(row)

rep = [r for r in rows if r["changed"] > 0 and "dE_maxsat" in r]
out = {"n_crystals": len(reps), "n_with_orig": len(rows), "n_repairable": sum(r["changed"] > 0 for r in rows),
       "n_unrepairable": sum(r["changed"] == 0 for r in rows), "issues": dict(issues)}
out["feasibility"] = {"fully_repaired_geom_share_of_all": float(np.mean([r["fully_repaired_geom"] for r in rows])),
                      "repairable_share_of_all": float(np.mean([r["changed"] > 0 for r in rows])),
                      "solver_counts": dict(defaultdict(int, {s: sum(r["solver"] == s for r in rows) for s in {r["solver"] for r in rows}})),
                      "solver_time_median_s": float(np.median([r["solver_s"] for r in rows])),
                      "solver_time_max_s": float(np.max([r["solver_s"] for r in rows]))}


def block(rs):
    d = {"n": len(rs)}
    d["dE_maxsat"] = summ([r.get("dE_maxsat") for r in rs])
    d["dE_random"] = summ([r.get("dE_random") for r in rs])
    d["dE_ewald"] = summ([r.get("dE_ewald") for r in rs])
    d["maxsat_minus_random"] = summ([r["dE_maxsat"] - r["dE_random"] for r in rs if "dE_random" in r])
    d["ewald_minus_maxsat"] = summ([r["dE_ewald"] - r["dE_maxsat"] for r in rs if "dE_ewald" in r])
    ok_after = [r["maxsat_rules_ok_after_relax"] for r in rs if "maxsat_rules_ok_after_relax" in r]
    d["maxsat_rules_ok_after_relax"] = float(np.mean(ok_after)) if ok_after else None
    fr = [r for r in rs if r["fully_repaired_geom"]]
    d["fully_repaired_subset_dE_maxsat"] = summ([r["dE_maxsat"] for r in fr])
    eh = [r for r in rs if r["ehull_chgnet"] is not None]
    d["approx_metastable_share"] = {arm: float(np.mean([(r["ehull_chgnet"] + (r.get("dE_" + arm, 0.0) if arm != "orig" else 0.0)) <= 0.1
                                                        for r in eh if arm == "orig" or "dE_" + arm in r]))
                                    for arm in ("orig", "maxsat", "random", "ewald")} if eh else None
    conv = [all(v for v in r["converged"].values() if v is not None) for r in rs]
    d["all_arms_converged_share"] = float(np.mean(conv)) if conv else None
    d["dE_maxsat_converged_only"] = summ([r["dE_maxsat"] for r, c in zip(rs, conv) if c])
    return d


out["pooled"] = block(rep)
out["by_model"] = {m: block([r for r in rep if r["model"] == m]) for m in sorted({r["model"] for r in rep})}
P = out["pooled"]
lever = (P["dE_maxsat"]["median"] is not None and P["dE_maxsat"]["median"] <= -0.010 and P["dE_maxsat"]["ci95_median"][1] < 0
         and P["maxsat_minus_random"]["median"] < 0 and P["maxsat_minus_random"]["wilcoxon_p"] < 0.01)
symptom = P["dE_maxsat"]["median"] is not None and P["dE_maxsat"]["median"] > -0.005
physics = P["ewald_minus_maxsat"]["median"] is not None and P["ewald_minus_maxsat"]["median"] <= -0.010 and P["ewald_minus_maxsat"]["wilcoxon_p"] < 0.01
out["decision"] = {"repair_is_a_lever": bool(lever), "rules_are_a_symptom_only": bool(symptom), "physics_beats_logic": bool(physics)}
json.dump(out, open(os.path.join(root, "analysis.json"), "w"), indent=1)
json.dump(rows, open(os.path.join(root, "per_crystal_analysis.json"), "w"))
print(json.dumps({k: out[k] for k in ("n_crystals", "n_with_orig", "n_repairable", "n_unrepairable", "issues", "feasibility", "decision")}, indent=1))
for m, d in out["by_model"].items():
    print(f"{m:22s} n={d['n']:4d}  dE_maxsat med {d['dE_maxsat']['median']:+.4f}  random {d['dE_random']['median']:+.4f}  "
          f"ewald {d['dE_ewald']['median'] if d['dE_ewald']['median'] is not None else float('nan'):+.4f}  rules_ok_after {d['maxsat_rules_ok_after_relax']}")
print("pooled", json.dumps({k: P[k] for k in ("dE_maxsat", "dE_random", "dE_ewald", "maxsat_minus_random", "ewald_minus_maxsat")}, indent=None))

# ---------------------------------------------------------------- figure
COL = {"maxsat": "#257de0", "random": "#f47230", "ewald": "#00b894"}
NAME = {"maxsat": "MaxSAT rule repair", "random": "random re-decoration (same no. of sites)", "ewald": "lowest-Ewald re-decoration"}
TEXT, TEXT2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
plt.rcParams.update({"font.size": 9, "text.color": TEXT, "axes.labelcolor": TEXT})
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.2), dpi=150, gridspec_kw={"width_ratios": [1.1, 1]})
for arm in ("maxsat", "random", "ewald"):
    x = np.sort([r["dE_" + arm] for r in rep if "dE_" + arm in r])
    if len(x):
        ax1.plot(np.clip(x, -0.5, 0.5), np.arange(1, len(x) + 1) / len(x), color=COL[arm], lw=2, label=f"{NAME[arm]} (n={len(x)})")
ax1.axvline(0, color=TEXT2, lw=1.5, ls=(0, (6, 4)))
ax1.set_xlim(-0.5, 0.5)
ax1.set_xlabel("energy change after relaxation vs original, eV/atom (MACE-MPA-0; clipped at ±0.5)")
ax1.set_ylabel("cumulative share of crystals")
ax1.set_title("A. All repairable rule-breaking crystals (pooled)", loc="left", fontsize=10)
ax1.legend(frameon=False, fontsize=8, loc="lower right")
ax1.grid(color=GRID); ax1.set_axisbelow(True)
models = list(out["by_model"])
for k, arm in enumerate(("maxsat", "random", "ewald")):
    for y, m in enumerate(models[::-1]):
        d = out["by_model"][m]["dE_" + arm]
        if d["median"] is None:
            continue
        yy = y + (k - 1) * 0.22
        ax2.plot(d["ci95_median"], [yy, yy], color=COL[arm], lw=2, solid_capstyle="round")
        ax2.plot(d["median"], yy, "o", ms=6, color=COL[arm], mec=SURF, mew=1.4)
ax2.axvline(0, color=TEXT2, lw=1.5, ls=(0, (6, 4)))
ax2.set_yticks(range(len(models)), [f"{m.replace('_CHGNet', '').replace('pp', '++')}\n(n={out['by_model'][m]['n']})" for m in models[::-1]])
ax2.set_xlabel("median energy change, eV/atom (95% interval)")
ax2.set_title("B. By generator", loc="left", fontsize=10)
ax2.grid(axis="x", color=GRID); ax2.set_axisbelow(True)
for s in ("top", "right"):
    ax1.spines[s].set_visible(False); ax2.spines[s].set_visible(False)
ax2.spines["left"].set_visible(False); ax2.tick_params(axis="y", length=0)
fig.tight_layout()
fig.savefig(os.path.join(root, "fig_a1.png"), bbox_inches="tight", facecolor=SURF)
print("wrote", os.path.join(root, "fig_a1.png"))
