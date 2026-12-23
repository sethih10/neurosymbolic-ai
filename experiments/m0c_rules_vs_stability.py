"""M0c: do rule-breaking generated crystals have higher CHGNet E_hull? (pre-registered in notes/PREREG.md, M0c)
Joins results/m0b/<model>/per_crystal.jsonl (rules on relaxed structures) with chgnet_e_above_hull_corrected
from data/wyformer_figshare/<model>/data.csv.gz.
Usage: python -I experiments/m0c_rules_vs_stability.py results/m0b data/wyformer_figshare
"""
import csv
import gzip
import json
import math
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("agg")
import matplotlib.pyplot as plt

res_root, data_root = sys.argv[1], sys.argv[2]
MODELS = ["DiffCSP_CHGNet", "DiffCSPpp_CHGNet", "SymmCD_CHGNet", "CrystalFormer_CHGNet"]
TH = 0.1


def load_ehull(m):
    csv.field_size_limit(10**9)
    out = {}
    with gzip.open(os.path.join(data_root, m, "data.csv.gz"), "rt", newline="") as fh:
        r = csv.reader(fh)
        h = next(r)
        i_id, i_e = h.index("material_id"), h.index("chgnet_e_above_hull_corrected")
        for row in r:
            try:
                out[row[i_id]] = float(row[i_e])
            except ValueError:
                pass
    return out


def two_prop(k1, n1, k0, n0):
    p1, p0 = k1 / n1, k0 / n0
    p = (k1 + k0) / (n1 + n0)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n0)) or float("nan")
    z = (p1 - p0) / se
    return p1, p0, z, math.erfc(abs(z) / math.sqrt(2))


out = {}
for m in MODELS:
    e = load_ehull(m)
    rows = [json.loads(l) for l in open(os.path.join(res_root, m, "per_crystal.jsonl"))]
    rows = [r for r in rows if r.get("parse_ok") and r["id"] in e and math.isfinite(e[r["id"]])]
    rec = {"n_with_ehull": len(rows)}
    for rule, subset in (("L1-L3", [r for r in rows if r.get("cls_strict") == "ionic"]), ("R1", rows)):
        ok = [e[r["id"]] for r in subset if (r["L1_strict"] and r["L2_strict"] and r["L3_strict"] if rule == "L1-L3" else r["R1"])]
        bad = [e[r["id"]] for r in subset if not (r["L1_strict"] and r["L2_strict"] and r["L3_strict"] if rule == "L1-L3" else r["R1"])]
        if len(ok) < 20 or len(bad) < 20:
            rec[rule] = {"n_obey": len(ok), "n_break": len(bad), "note": "too few"}
            continue
        k_ok, k_bad = sum(x <= TH for x in ok), sum(x <= TH for x in bad)
        p_ok, p_bad, z, pval = two_prop(k_ok, len(ok), k_bad, len(bad))
        rec[rule] = {"n_obey": len(ok), "n_break": len(bad), "metastable_obey": p_ok, "metastable_break": p_bad,
                     "gap_points": 100 * (p_ok - p_bad), "z": z, "p": pval,
                     "median_ehull_obey": float(np.median(ok)), "median_ehull_break": float(np.median(bad))}
    out[m] = rec
    print(m, json.dumps(rec))
json.dump({"threshold_eV_per_atom": TH, "models": out}, open(os.path.join(res_root, "m0c_rules_vs_stability.json"), "w"), indent=1)

# figure: metastable share, obey vs break, per model, for L1-L3 and R1
C_OBEY, C_BREAK = "#257de0", "#f47230"
TEXT, TEXT2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), dpi=150, sharey=True)
for ax, rule in zip(axes, ("L1-L3", "R1")):
    names = [m for m in MODELS if "metastable_obey" in out[m].get(rule, {})]
    for y, m in enumerate(names[::-1]):
        d = out[m][rule]
        for p, n, c, lab in ((d["metastable_obey"], d["n_obey"], C_OBEY, "obeys the rule"), (d["metastable_break"], d["n_break"], C_BREAK, "breaks the rule")):
            h = 1.96 * math.sqrt(p * (1 - p) / n)
            ax.plot([100 * (p - h), 100 * (p + h)], [y, y], color=c, lw=2, solid_capstyle="round")
            ax.plot(100 * p, y, "o", ms=6.5, color=c, mec=SURF, mew=1.4, label=lab if y == 0 else None)
    ax.set_yticks(range(len(names)), [n.replace("_CHGNet", "").replace("pp", "++") + "\n(relaxed)" for n in names[::-1]])
    ax.set_title({"L1-L3": "Local ionic rules L1-L3 (ionic crystals)", "R1": "Charge balance R1 (all crystals)"}[rule], loc="left", fontsize=9.5)
    ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(f"share with CHGNet E_hull <= {TH} eV/atom (%), 95% interval")
fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=8, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.07))
fig.tight_layout()
fig.savefig(os.path.join(res_root, "fig_m0c.png"), bbox_inches="tight", facecolor=SURF)
print("wrote fig")
