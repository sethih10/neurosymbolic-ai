"""Shared definitions for Q1/R1: JARVIS-DFT property predicates and design specifications (logical formulas).

Predicates marked crisp are known exactly from the formula or space group, so their truth value is 0/1 and is never
predicted. All others are predicted by a classifier. A specification is an AND of ORs of (possibly negated) literals.
"""
import numpy as np

TOXIC = {"Pb", "Cd", "Hg", "As", "Tl", "Be", "Tc", "Pm", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu"}
CENTRO = set([2] + list(range(10, 16)) + list(range(47, 75)) + list(range(83, 89)) + list(range(123, 143)) + [147, 148]
             + list(range(162, 168)) + [175, 176] + list(range(191, 195)) + list(range(200, 207)) + list(range(221, 231)))
assert len(CENTRO) == 92   # 92 of the 230 space groups are centrosymmetric

# name -> (columns needed, function of the table giving a boolean array)
PRED = {
    "metastable": (["ehull"], lambda t: t["ehull"] <= 0.1),
    "gap_solar": (["gap"], lambda t: (t["gap"] >= 1.0) & (t["gap"] <= 1.8)),
    "gap_wide": (["gap"], lambda t: t["gap"] >= 2.5),
    "gap_2": (["gap"], lambda t: t["gap"] >= 2.0),
    "semicond": (["gap"], lambda t: t["gap"] >= 0.3),
    "metal": (["gap"], lambda t: t["gap"] <= 0.01),
    "magnetic": (["mag"], lambda t: t["mag"] >= 1.0),
    "K150": (["K"], lambda t: t["K"] >= 150),
    "K180": (["K"], lambda t: t["K"] >= 180),
    "K200": (["K"], lambda t: t["K"] >= 200),
    "G110": (["G"], lambda t: t["G"] >= 110),
    "G120": (["G"], lambda t: t["G"] >= 120),
    "eps5": (["eps"], lambda t: t["eps"] >= 5.0),
    "spillage": (["spill"], lambda t: t["spill"] >= 0.5),
    "no_toxic": (None, lambda t: ~t["toxic"]),
    "noncentro": (None, lambda t: ~t["centro"]),
}
CRISP = {"no_toxic", "noncentro"}
SPECS = {   # AND over inner lists (OR); '!' = NOT
    "S1 solar absorber": [["metastable"], ["gap_solar"], ["no_toxic"]],
    "S2 hard transparent": [["metastable"], ["gap_wide"], ["K150"]],
    "S3 magnetic semiconductor": [["metastable"], ["magnetic"], ["semicond"]],
    "S4 stiff metal": [["metastable"], ["metal"], ["K200"], ["G120"]],
    "S5 transparent, high index": [["metastable"], ["gap_2"], ["eps5"]],
    "S6 magnetic, polarisable": [["metastable"], ["magnetic"], ["semicond"], ["noncentro"]],
    "S7 stiff non-metal (OR)": [["metastable"], ["!metal"], ["K180", "G110"]],
    "S8 topological, not magnetic": [["metastable"], ["spillage"], ["!magnetic"], ["no_toxic"]],
}


def spec_cols(spec):
    return sorted({c for cl in SPECS[spec] for l in cl for c in (PRED[l.lstrip("!")][0] or [])})


def lit_truth(t, lit):
    v = PRED[lit.lstrip("!")][1](t)
    return ~v if lit.startswith("!") else v


def spec_truth(t, spec):
    return np.logical_and.reduce([np.logical_or.reduce([lit_truth(t, l) for l in cl]) for cl in SPECS[spec]])
