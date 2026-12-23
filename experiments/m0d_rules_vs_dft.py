"""M0d: rules vs DFT stability for MatterGen and MiAD (pre-registered in notes/PREREG.md, M0d).
Joins results/m0b/<set>/per_crystal.jsonl (rules on the DFT-relaxed structures) with dft_e_above_hull_corrected.
Also the exploratory oxide-only comparison. Writes results/m0b/m0d_rules_vs_dft.json and fig_m0d.png.
Usage: python -I experiments/m0d_rules_vs_dft.py results/m0b data/wyformer_figshare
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
SETS = {"MatterGen_DFT10k": "MatterGen (DFT)", "MiAD_DFT": "MiAD (DFT)"}
COL, TH = "dft_e_above_hull_corrected", 0.1


def load(m):
    csv.field_size_limit(10**9)
    out = {}
    with gzip.open(os.path.join(data_root, m, "data.csv.gz"), "rt", newline="") as fh:
        r = csv.reader(fh)
        h = next(r)
        i_id, i_e = h.index("material_id"), h.index(COL)
        for row in r:
            try:
                v = float(row[i_e])
                if math.isfinite(v):
                    out[row[i_id]] = v
            except ValueError:
                pass
    return out


def compare(ok, bad):
    k1, n1, k0, n0 = sum(x <= TH for x in ok), len(ok), sum(x <= TH for x in bad), len(bad)
    p1, p0 = k1 / n1, k0 / n0
    p = (k1 + k0) / (n1 + n0)
    z = (p1 - p0) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n0))
    return {"n_obey": n1, "n_break": n0, "metastable_obey": p1, "metastable_break": p0, "gap_points": 100 * (p1 - p0),
            "z": z, "p": math.erfc(abs(z) / math.sqrt(2)), "median_obey": float(np.median(ok)), "median_break": float(np.median(bad))}


OXIDE = lambda r: r.get("anions_strict") == ["O"]
out = {}
for m in SETS:
    e = load(m)
    rows = [json.loads(l) for l in open(os.path.join(res_root, m, "per_crystal.jsonl"))]
    rows = [r for r in rows if r.get("parse_ok") and r["id"] in e]
    ion = [r for r in rows if r.get("cls_strict") == "ionic"]
    allok = lambda r: r["L1_strict"] and r["L2_strict"] and r["L3_strict"]
    rec = {"n_with_ehull": len(rows), "n_ionic": len(ion),
           "L1-L3": compare([e[r["id"]] for r in ion if allok(r)], [e[r["id"]] for r in ion if not allok(r)]),
           "R1": compare([e[r["id"]] for r in rows if r["R1"]], [e[r["id"]] for r in rows if not r["R1"]])}
    ox = [r for r in ion if OXIDE(r)]
    if sum(not allok(r) for r in ox) >= 20:
        rec["L1-L3 oxides only (exploratory)"] = compare([e[r["id"]] for r in ox if allok(r)], [e[r["id"]] for r in ox if not allok(r)])
    out[m] = rec
    print(m, json.dumps(rec, indent=None))
json.dump({"threshold_eV_per_atom": TH, "ehull_column": COL, "sets": out}, open(os.path.join(res_root, "m0d_rules_vs_dft.json"), "w"), indent=1)

C_OBEY, C_BREAK = "#257de0", "#f47230"
TEXT, GRID, SURF = "#191919", "#e6e6e6", "#ffffff"
plt.rcParams.update({"font.size": 9, "text.color": TEXT})
keys = [("L1-L3", "Local ionic rules L1-L3\n(ionic crystals)"), ("L1-L3 oxides only (exploratory)", "L1-L3, oxides only\n(exploratory)"), ("R1", "Charge balance R1\n(all crystals)")]
fig, axes = plt.subplots(1, 3, figsize=(12, 2.9), dpi=150, sharey=True)
names = list(SETS)
for ax, (k, title) in zip(axes, keys):
    for y, m in enumerate(names[::-1]):
        d = out[m].get(k)
        if not d:
            continue
        for p, n, c, lab in ((d["metastable_obey"], d["n_obey"], C_OBEY, "obeys the rule"), (d["metastable_break"], d["n_break"], C_BREAK, "breaks the rule")):
            h = 1.96 * math.sqrt(p * (1 - p) / n)
            ax.plot([100 * (p - h), 100 * (p + h)], [y, y], color=c, lw=2, solid_capstyle="round")
            ax.plot(100 * p, y, "o", ms=6.5, color=c, mec=SURF, mew=1.4, label=lab if (y == 0 and k == "L1-L3") else None)
    ax.set_yticks(range(len(names)), [SETS[m] for m in names[::-1]])
    ax.set_title(title, loc="left", fontsize=9)
    ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(f"share with DFT E_hull <= {TH} eV/atom (%), 95% interval")
fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=8, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.1))
fig.tight_layout()
fig.savefig(os.path.join(res_root, "fig_m0d.png"), bbox_inches="tight", facecolor=SURF)
print("wrote fig")
