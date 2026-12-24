"""Summaries, tests and figure for G1, Q1 and R1. Usage: python experiments/round2_report.py  (writes results/round2/)"""
import glob
import json
import os

import matplotlib
matplotlib.use("agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import wilcoxon

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); R = os.path.join(ROOT, "results"); O = os.path.join(R, "round2"); os.makedirs(O, exist_ok=True)
BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#8a8f98"
load = lambda p: [json.load(open(f)) for f in sorted(glob.glob(os.path.join(R, p)))]
S = {}


def g1():
    B = {r["name"]: r for r in load("g1/base_*.json")}; G = {r["name"]: r for r in load("g1/sgat_*.json")}; rows = []
    for k in sorted(set(B) & set(G), key=lambda k: (k[:3], B[k]["N"], k)):
        b, g = B[k], G[k]; best = min(b["sa"]["cost"], b["sa_long"]["cost"], b["greedy"]["cost"], b["cpsat"]["cost"], g["soft_cost"]); den = b["random"] - best; r = lambda c: (c - best) / den
        rows.append({"name": k, "N": b["N"], "hard_viol": g["hard_viol"], "sgat": r(g["soft_cost"]), "sa": r(b["sa"]["cost"]), "greedy": r(b["greedy"]["cost"]), "cpsat": r(b["cpsat"]["cost"]),
                     "cpsat_status": b["cpsat"]["status"], "sa_time_to_best_s": b["sa"]["time_to_best_s"], "warm": r(g["warm_median"]), "rand_greedy": r(g["rand_greedy_median"]), "forward": r(g["forward_median"])})
    a = lambda k: np.array([x[k] for x in rows]); big = a("N") >= 200
    S["G1"] = {"n": len(rows), "median_r": {k: float(np.median(a(k))) for k in ("sgat", "sa", "greedy", "cpsat", "forward", "warm", "rand_greedy")}, "max_r_sgat": float(a("sgat").max()),
               "median_r_sgat_fcc": float(np.median([x["sgat"] for x in rows if x["name"][:3] == "fcc"])), "median_r_sgat_cub": float(np.median([x["sgat"] for x in rows if x["name"][:3] == "cub"])),
               "sgat_hits_best": int((a("sgat") == 0).sum()), "sa_hits_best": int((a("sa") == 0).sum()), "sa_at_least_as_good": int((a("sa") <= a("sgat")).sum()), "n_big": int(big.sum()),
               "sgat_ties_or_beats_sa_big": int((a("sgat") <= a("sa"))[big].sum()), "warm_beats_random_start": int((a("warm") < a("rand_greedy")).sum()), "rows": rows}
    return rows


def q1():
    rows = [r for f in load("q1/n*_s*.json") for r in f]; specs = sorted({r["spec"] for r in rows}); A = ["product", "godel", "luk", "frank", "crisp", "direct", "random"]; S["Q1"] = {}
    for n in sorted({r["n"] for r in rows}):
        T = {s: {a: float(np.mean([r["ap_" + a] for r in rows if r["n"] == n and r["spec"] == s])) for a in A} for s in specs}
        H = {s: {a: float(np.mean([r["hit_" + a] for r in rows if r["n"] == n and r["spec"] == s])) for a in A} for s in specs}
        col = lambda a: np.array([T[s][a] for s in specs]); cmp = lambda a, b: {"median_ratio": float(np.median(col(a) / col(b))), "wins": int((col(a) > col(b)).sum()), "p": float(wilcoxon(col(a), col(b)).pvalue)}
        S["Q1"][n] = {"splits": len({r["seed"] for r in rows if r["n"] == n}), "base": {s: float(np.mean([r["base"] for r in rows if r["n"] == n and r["spec"] == s])) for s in specs},
                      "train_pos": {s: float(np.mean([r["train_pos"] for r in rows if r["n"] == n and r["spec"] == s])) for s in specs}, "ap": T, "hits100": H, "median_ap": {a: float(np.median(col(a))) for a in A},
                      "product_vs_crisp": cmp("product", "crisp"), "product_vs_direct": cmp("product", "direct"), "frank_vs_product": cmp("frank", "product"), "frank_vs_crisp": cmp("frank", "crisp"),
                      "frank_vs_direct": cmp("frank", "direct"), "godel_vs_product": cmp("godel", "product"), "luk_vs_product": cmp("luk", "product")}


def q1_controls():
    rows = [r for f in load("q1_controls/n*_s*.json") for r in f]; specs = sorted({r["spec"] for r in rows}); A = ["product", "value_filter", "mean", "direct_facts"]; S["Q1_controls"] = {}
    for n in sorted({r["n"] for r in rows}):
        g = lambda m: {s: {a: float(np.mean([r[m + a] for r in rows if r["n"] == n and r["spec"] == s])) for a in A} for s in specs}
        T, H = g("ap_"), g("hit_"); d = {"splits": len({r["seed"] for r in rows if r["n"] == n}), "ap": T, "hits100": H}
        for nm, X in (("ap", T), ("hits", H)):
            c = lambda a: np.array([X[s][a] for s in specs])
            for a in A[1:]: d[f"{nm}_product_vs_{a}"] = {"median_ratio": float(np.median(c("product") / c(a))), "wins": int((c("product") > c(a)).sum()), "p": float(wilcoxon(c("product"), c(a)).pvalue)}
        S["Q1_controls"][n] = d


def r1():
    S["R1"] = {}
    for n in (1000, 10000):
        F = [f for f in load(f"r1/n{n}_s*.json")]; arms = list(F[0]["arms"]); M = list(F[0]["arms"]["bce"])
        S["R1"][n] = {"seeds": len(F)}
        for a in arms:
            v = {m: np.array([f["arms"][a][m] for f in F]) for m in M}; b = {m: np.array([f["arms"]["bce"][m] for f in F]) for m in M}
            S["R1"][n][a] = {m: float(v[m].mean()) for m in M} | {"d_ap_points": float(100 * (v["macro_ap"] - b["macro_ap"]).mean()), "ap_same_sign_up": int((v["macro_ap"] > b["macro_ap"]).sum()),
                             "d_decoded_points": float(100 * (v["all_right_decoded"] - b["all_right_decoded"]).mean()), "decoded_up": int((v["all_right_decoded"] > b["all_right_decoded"]).sum())}


def fig(rows):
    f, ax = plt.subplots(1, 3, figsize=(16.5, 5.4), gridspec_kw={"width_ratios": [1.15, 1.35, 1]})
    a = ax[0]; x = np.arange(len(rows))
    for k, c, m, l in (("greedy", GREY, "s", "Greedy descent"), ("sgat", ORANGE, "o", "SGAT (20 s)"), ("sa", BLUE, "D", "Annealing (5 s)")): a.plot(x, [100 * r[k] for r in rows], m, color=c, ms=6, label=l, alpha=.9)
    a.set_xticks(x[1::3]); a.set_xticklabels([("alloy " if r["name"][:3] == "fcc" else "magnet ") + f"{r['N']}" for r in rows][1::3], rotation=40, ha="right"); a.axhline(5, color=GREY, lw=.8, ls=":")
    a.set_ylabel("Residual energy, % (0 = best known, 100 = random)"); a.set_xlabel("Problem and number of sites (3 instances each)"); a.set_title("G1. SGAT when there are no hard clauses", loc="left", fontsize=11, pad=38); a.legend(frameon=False, fontsize=8.5, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, borderaxespad=0.1, columnspacing=1, handletextpad=.2)
    a = ax[1]; q = S["Q1_controls"][2000]["hits100"]; sp = list(q); y = np.arange(len(sp))[::-1]
    for k, c, o, l in (("value_filter", GREY, .3, "Filter on predicted values"), ("mean", AQUA, .1, "Average of the scores"), ("direct_facts", ORANGE, -.1, "One classifier for the whole spec"), ("product", BLUE, -.3, "Logic score (product)")): a.barh(y + o, [q[s_][k] for s_ in sp], .19, color=c, label=l)
    a.set_yticks(y); a.set_yticklabels([s_[3:] for s_ in sp], fontsize=9); a.set_xlabel("Materials meeting the whole specification, in the top 100"); a.set_title("Q1. Ranking against a specification (2,000 training materials)", loc="left", fontsize=11, pad=38)
    a.legend(frameon=False, fontsize=8.5, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.1)
    a = ax[2]; arms = [("bce", "No rule loss"), ("luk_1", "Łukasiewicz, weight 1"), ("luk_10", "Łukasiewicz, weight 10"), ("product_1", "Product, weight 1"), ("product_10", "Product, weight 10"), ("godel_1", "Gödel, weight 1"), ("godel_10", "Gödel, weight 10")]; y = np.arange(len(arms))[::-1]
    for k, c, o, l in (("all_right_raw", GREY, .2, "Network output as it is"), ("all_right_decoded", BLUE, -.2, "After exact decoding")): a.barh(y + o, [100 * S["R1"][10000][k2][k] for k2, _ in arms], .37, color=c, label=l)
    a.set_yticks(y); a.set_yticklabels([l for _, l in arms], fontsize=9); a.set_xlabel("Materials with all 19 labels right, %"); a.set_title("R1. Rule loss with exact rules (10,000 materials)", loc="left", fontsize=11, pad=38)
    a.legend(frameon=False, fontsize=8.5, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.1)
    for a in ax: a.spines[["top", "right"]].set_visible(False)
    f.tight_layout(); f.savefig(os.path.join(O, "fig_round2.png"), dpi=150)


if __name__ == "__main__":
    q1(); q1_controls(); r1(); rows = g1(); fig(rows); json.dump(S, open(os.path.join(O, "summary.json"), "w"), indent=1)
    s = json.loads(json.dumps(S)); s["G1"].pop("rows"); print(json.dumps(s, indent=1))
