"""M0b: do generators break the rules more often than real crystals? (pre-registered in notes/PREREG.md, M0b)

Compares results/m0b/<model>/summary.json with results/m0b/split_test (real MP-20 test crystals, same file
format and same code path). Ratio = generated violation rate / real violation rate, with a 95% interval
from a log-ratio normal approximation. Decision rule (pre-registered): headroom is "little" for a model if
every rule's ratio is <= 1.2.
Also draws results/m0b/fig_m0b.png.
Usage: python -I experiments/m0b_compare.py results/m0b
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("agg")
import matplotlib.pyplot as plt

root = sys.argv[1]
REF = "split_test"
MODELS = ["DiffCSP", "DiffCSPpp", "MatterGen", "MiAD", "SymmCD", "CrystalFormer", "WyFormer_DiffCSPpp"]
NAMES = {"DiffCSP": "DiffCSP", "DiffCSPpp": "DiffCSP++", "MatterGen": "MatterGen (MP-20)", "MiAD": "MiAD",
         "SymmCD": "SymmCD", "CrystalFormer": "CrystalFormer", "WyFormer_DiffCSPpp": "WyFormer + DiffCSP++"}
RULES = [("R1", "rules_all_crystals", "R1"), ("L1", "rules_ionic_strict", "L1"), ("L2", "rules_ionic_strict", "L2"),
         ("L3", "rules_ionic_strict", "L3"), ("L1-L3", "rules_ionic_strict", "all_local")]


def viol(summ, group, rule):
    d = summ[group][rule]
    return d["n"] - d["satisfied"], d["n"]


def ratio(k1, n1, k0, n0):
    p1, p0 = (k1 + 0.5) / (n1 + 1), (k0 + 0.5) / (n0 + 1)
    r = p1 / p0
    se = math.sqrt((1 - p1) / ((k1 + 0.5)) + (1 - p0) / ((k0 + 0.5)))
    return r, r * math.exp(-1.96 * se), r * math.exp(1.96 * se)


S = {m: json.load(open(os.path.join(root, m, "summary.json"))) for m in [REF] + MODELS
     if os.path.exists(os.path.join(root, m, "summary.json"))}
out = {"reference": REF, "models": {}}
ref = S[REF]
print(f"{'model':22s} n   " + "  ".join(f"{r[0]:>22s}" for r in RULES) + "   ionic%  headroom")
for m in MODELS:
    if m not in S:
        continue
    s = S[m]
    row = {"n": s["n_parsed"], "ionic_share": s["class_counts_strict"].get("ionic", 0) / s["n_parsed"],
           "R0_viol": s["n_parsed"] - s["rules_all_crystals"]["R0"]["satisfied"], "rules": {}}
    for name, grp, rule in RULES:
        k1, n1 = viol(s, grp, rule)
        k0, n0 = viol(ref, grp, rule)
        r, lo, hi = ratio(k1, n1, k0, n0)
        row["rules"][name] = {"gen_viol": k1 / n1 if n1 else None, "real_viol": k0 / n0, "n_gen": n1,
                              "ratio": r, "ci95": [lo, hi]}
    row["little_headroom"] = all(v["ratio"] <= 1.2 for v in row["rules"].values())
    out["models"][m] = row
    print(f"{NAMES[m]:22s}{row['n']:5d} " + "  ".join(
        f"{100*v['gen_viol']:5.1f}% vs {100*v['real_viol']:4.1f}% x{v['ratio']:4.2f}" for v in row["rules"].values())
        + f"   {100*row['ionic_share']:4.1f}   {'little' if row['little_headroom'] else 'some'}")
out["reference_ionic_share"] = ref["class_counts_strict"].get("ionic", 0) / ref["n_parsed"]
json.dump(out, open(os.path.join(root, "compare.json"), "w"), indent=1)

# figure: ratio per rule per model, log axis, reference line at 1 and at the 1.2 decision bar
SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT, TEXT2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
plt.rcParams.update({"font.size": 9, "text.color": TEXT, "axes.labelcolor": TEXT, "xtick.color": TEXT2,
                     "ytick.color": TEXT, "axes.edgecolor": GRID})
models = [m for m in MODELS if m in out["models"]]
fig, axes = plt.subplots(1, len(RULES), figsize=(13, 3.6), dpi=150, sharey=True)
for ax, (name, _, _) in zip(axes, RULES):
    for y, m in enumerate(models[::-1]):
        v = out["models"][m]["rules"][name]
        ax.plot(v["ci95"], [y, y], color=SERIES[0], lw=2, solid_capstyle="round", zorder=3)
        ax.plot(v["ratio"], y, "o", ms=6, color=SERIES[0], mec=SURF, mew=1.4, zorder=4)
    ax.set_xscale("log")
    ax.set_xlim(0.25, 16)
    ax.set_xticks([0.25, 0.5, 1, 2, 4, 8, 16], ["¼", "½", "1", "2", "4", "8", "16"])
    ax.minorticks_off()
    ax.axvline(1, color=TEXT2, lw=1.5, ls=(0, (6, 4)), zorder=1)
    ax.axvline(1.2, color=TEXT2, lw=1, ls=(0, (2, 3)), zorder=1)
    ax.grid(axis="x", color=GRID, lw=1, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    rv = out["models"][models[0]]["rules"][name]["real_viol"]
    ax.set_title(f"{name}\n(real test set breaks it: {100*rv:.1f}%)", fontsize=8.5, loc="left")
axes[0].set_yticks(range(len(models)), [NAMES[m] for m in models[::-1]])
fig.supxlabel("violation rate of generated crystals ÷ violation rate of real MP-20 test crystals (log scale; dashed = 1, dotted = 1.2 decision bar)",
              fontsize=8, color=TEXT2)
fig.tight_layout()
fig.savefig(os.path.join(root, "fig_m0b.png"), bbox_inches="tight", facecolor=SURF)
print("wrote", os.path.join(root, "fig_m0b.png"))
