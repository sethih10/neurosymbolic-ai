"""Figure for M0 (rule audit on MP-20): share of real crystals that BREAK each rule, log scale.
Reads results/m0/summary.json and subsets_by_anion_family.json.
Usage: python -I experiments/m0_figure.py results/m0"""
import json
import sys

import matplotlib
matplotlib.use("agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

root = sys.argv[1]
S = json.load(open(f"{root}/summary.json"))
F = json.load(open(f"{root}/subsets_by_anion_family.json"))

# reference palette (dataviz skill): first three categorical slots validate all-pairs in light mode
SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT, TEXT2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
plt.rcParams.update({"font.size": 9, "text.color": TEXT, "axes.labelcolor": TEXT,
                     "xtick.color": TEXT2, "ytick.color": TEXT, "axes.edgecolor": GRID})
XMIN, XMAX = 0.08, 70.0

def broken(d):
    """violation share (%) and its 95% interval from a satisfaction record"""
    return 100 * (1 - d["share"]), 100 * (1 - d["ci95"][1]), 100 * (1 - d["ci95"][0])

def frame(ax, label_refs):
    ax.set_xscale("log")
    ax.set_xlim(XMIN, XMAX)
    ticks = [0.1, 0.3, 1, 3, 10, 30]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
    for x, name, side in ((1, "near-hard below 1%", "right"), (3, "soft above 3%", "left")):
        ax.axvline(x, color=TEXT2, lw=1.5, ls=(0, (6, 4)), zorder=1)
        if label_refs:
            ax.text(x / 1.06 if side == "right" else x * 1.06, 1.005, name, transform=ax.get_xaxis_transform(),
                    va="bottom", ha=side, color=TEXT2, fontsize=7.5)
    ax.grid(axis="x", color=GRID, lw=1, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("share of real crystals that break the rule (log scale), with 95% interval")

rows_a = [
    ("R1  charge balance (SMACT)\nall crystals", S["rules_all_crystals"]["R1"]),
    ("R1  charge balance (SMACT)\ncompositions with a non-metal", S["rules_non_metal_compositions"]["R1"]),
    ("L1  no anion-anion bond\nionic crystals", S["rules_ionic_strict"]["L1"]),
    ("L2  cation's nearest atom is an anion\nionic crystals", S["rules_ionic_strict"]["L2"]),
    ("L3  anion's nearest atom is a cation\nionic crystals", S["rules_ionic_strict"]["L3"]),
    ("L1, L2 and L3 all hold\nionic crystals", S["rules_ionic_strict"]["all_local"]),
]

fig, (axa, axb) = plt.subplots(1, 2, figsize=(12.5, 5.0), dpi=150, gridspec_kw={"wspace": 0.85})

ya = list(range(len(rows_a)))[::-1]
for y, (name, d) in zip(ya, rows_a):
    m, lo, hi = broken(d)
    axa.plot([lo, hi], [y, y], color=SERIES[0], lw=2, solid_capstyle="round", zorder=3)
    axa.plot(m, y, "o", ms=6.5, color=SERIES[0], mec=SURF, mew=1.6, zorder=4)
    axa.text(hi * 1.12, y, f"{m:.1f}%", ha="left", va="center", fontsize=7.5, color=TEXT)
axa.set_yticks(ya, [r[0] for r in rows_a], fontsize=8)
axa.set_ylim(-0.6, len(rows_a) - 0.4)
frame(axa, label_refs=True)
axa.set_title("A. All MP-20 crystals (n = 45,229)", loc="left", fontsize=10, color=TEXT, pad=16)

fams = list(F.keys())
yb = list(range(len(fams)))[::-1]
offs = {"L1": 0.22, "L2": 0.0, "L3": -0.22}
labels = {"L1": "L1  no anion-anion bond", "L2": "L2  cation's nearest atom is an anion",
          "L3": "L3  anion's nearest atom is a cation"}
for rule, c in zip(("L1", "L2", "L3"), SERIES):
    for y, fam in zip(yb, fams):
        m, lo, hi = broken(F[fam][rule])
        lo_plot = max(lo, XMIN)
        yy = y + offs[rule]
        if m <= 0:   # no violations: show the interval only, with an open marker at the axis edge
            axb.plot([lo_plot, hi], [yy, yy], color=c, lw=2, solid_capstyle="round", zorder=3)
            axb.plot(XMIN * 1.04, yy, "<", ms=5, color=c, zorder=4)
        else:
            axb.plot([lo_plot, hi], [yy, yy], color=c, lw=2, solid_capstyle="round", zorder=3)
            axb.plot(m, yy, "o", ms=6, color=c, mec=SURF, mew=1.4, zorder=4,
                     label=labels[rule] if y == yb[0] else None)
axb.set_yticks(yb, [f"{f}\n(n = {F[f]['n']:,})" for f in fams], fontsize=8)
axb.set_ylim(-0.6, len(fams) - 0.4)
frame(axb, label_refs=True)
axb.set_title("B. Ionic crystals, by anion family (exploratory)", loc="left", fontsize=10, color=TEXT, pad=16)
leg = axb.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False, fontsize=8,
                 handletextpad=0.4, borderaxespad=0)
for t in leg.get_texts():
    t.set_color(TEXT)

fig.text(0.01, -0.03,
         "MP-20 train + val + test. R0 (no atoms closer than 0.5 Å) is broken by 0 of 45,229 and is not drawn. "
         "'Ionic' = strict class: one consistent sign per element over all charge-balanced ICSD-2024 oxidation-state\n"
         "assignments, anions only N, P, As, O, S, Se, Te, F, Cl, Br, I, H. Panel B: a left-pointing marker means no "
         "crystal in the group breaks the rule (bar = 95% upper bound). Panel B was not pre-registered.",
         fontsize=7, color=TEXT2)
fig.savefig(f"{root}/fig_m0.png", bbox_inches="tight", facecolor=SURF)
print("wrote", f"{root}/fig_m0.png")
