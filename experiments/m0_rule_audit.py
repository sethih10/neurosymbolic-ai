"""M0: how often do real crystals obey candidate chemistry rules? (rules fixed in notes/PREREG.md, M0)

Usage:
    source env.sh
    python -I experiments/m0_rule_audit.py --mp20 ../info-geom/data/mp_20 --out results/m0
    python -I experiments/m0_rule_audit.py --cif-dir <dir of generated CIFs> --out results/m0b --tag <model>

Reads the MP-20 CSVs (train/val/test) read-only, or a directory of CIF files (for generated sets, M0b).
Writes a summary JSON and one JSON line per crystal.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import os
import sys
import time
import warnings
from collections import Counter
from functools import reduce
from math import gcd
from multiprocessing import Pool

warnings.filterwarnings("ignore")

import numpy as np
import smact
from smact import screening
from pymatgen.core import Composition, Structure
from pymatgen.analysis.molecule_structure_comparator import CovalentRadius

COV = CovalentRadius.radius          # Cordero covalent radii, Angstrom
L1_FACTOR = 1.25                     # anion-anion "bond" if d < 1.25 * (r_a + r_b)
TIE = 1e-3                           # Angstrom; ties count as satisfied
NEIGH_R = (5.0, 8.0)                 # neighbour search radii (second used if a site has no neighbour)
COMBO_CAP = 300_000                  # max oxidation-state combinations enumerated per composition


def reduced_counts(comp: dict[str, int]) -> tuple[tuple[str, ...], tuple[int, ...]]:
    # same element order as CDVAE (sorted by atomic number)
    els = sorted(comp, key=lambda e: smact.Element(e).number)
    cnt = [int(round(comp[e])) for e in els]
    g = reduce(gcd, cnt)
    return tuple(els), tuple(c // g for c in cnt)


_charge_cache: dict = {}


CLASSICAL_ANIONS = {"N", "P", "As", "O", "S", "Se", "Te", "F", "Cl", "Br", "I", "H"}


def charge_analysis(els: tuple[str, ...], cnt: tuple[int, ...], oxset: str = "smact14",
                    anion_whitelist: set | None = None) -> dict:
    """CDVAE/DiffCSP smact_validity logic with a given oxidation-state list, plus the sign of each
    element across all valid assignments. Returns {'cls', 'r1', 'signs', 'n_combos', 'capped'}.
    oxset='smact14' + no whitelist = the pre-registered definition; oxset='icsd24' + CLASSICAL_ANIONS
    = the strict definition (deviation 1 in notes/PREREG.md)."""
    key = (els, cnt, oxset, anion_whitelist is not None)
    if key in _charge_cache:
        return _charge_cache[key]
    if len(els) == 1:
        res = {"cls": "single", "r1": True, "signs": None, "n_combos": 0, "capped": False}
    elif all(e in smact.metals for e in els):
        res = {"cls": "all-metal", "r1": True, "signs": None, "n_combos": 0, "capped": False}
    else:
        sm = [smact.Element(e) for e in els]
        ox_lists = [list(getattr(x, f"oxidation_states_{oxset}") or []) for x in sm]
        eneg = [x.pauling_eneg for x in sm]
        n_combos = math.prod(len(x) for x in ox_lists)
        capped = n_combos > COMBO_CAP
        stoichs = [(c,) for c in cnt]
        threshold = max(cnt)
        valid = []
        if n_combos and not capped:
            for ox in itertools.product(*ox_lists):
                if not smact.neutral_ratios(ox, stoichs=stoichs, threshold=threshold):
                    continue
                try:
                    ok = screening.pauling_test(ox, eneg)
                except TypeError:   # missing electronegativity: CDVAE treats as OK
                    ok = True
                if ok:
                    valid.append(ox)
        if not valid:
            res = {"cls": "not-balanced" if not capped else "capped", "r1": False, "signs": None,
                   "n_combos": n_combos, "capped": capped}
        else:
            signs = {e: sorted({int(np.sign(ox[i])) for ox in valid}) for i, e in enumerate(els)}
            amb = any(len(s) != 1 or s == [0] for s in signs.values())
            if not amb and anion_whitelist is not None and any(
                    s == [-1] and e not in anion_whitelist for e, s in signs.items()):
                res = {"cls": "non-classical-anion", "r1": True, "signs": None,
                       "n_combos": n_combos, "capped": False}
                _charge_cache[key] = res
                return res
            res = {"cls": "ambiguous-sign" if amb else "ionic", "r1": True,
                   "signs": {e: s[0] for e, s in signs.items()} if not amb else None,
                   "n_combos": n_combos, "capped": False}
    _charge_cache[key] = res
    return res


def r1_icsd24(comp: dict[str, int]) -> bool | None:
    try:
        return bool(screening.smact_validity(Composition(comp)))
    except Exception:
        return None


def structural_valid(s: Structure) -> bool:
    # CDVAE: min pairwise (minimum-image) distance >= 0.5 A and volume >= 0.1
    if s.volume < 0.1:
        return False
    if len(s) == 1:
        return min(s.lattice.abc) >= 0.5
    d = s.distance_matrix + np.eye(len(s)) * 100.0
    return bool(d.min() >= 0.5)


def local_rules(s: Structure, signs: dict[str, int]) -> dict:
    """L1-L3 on an ionic crystal. signs: element -> +1 (cation) / -1 (anion)."""
    role = [signs[site.specie.symbol] for site in s]
    neigh = s.get_all_neighbors(NEIGH_R[0])
    if any(len(n) == 0 for n in neigh):
        neigh = s.get_all_neighbors(NEIGH_R[1])
    l1_bad, l2_bad, l3_bad = [], [], []
    for i, nb in enumerate(neigh):
        ei = s[i].specie.symbol
        d_same = [(n.nn_distance, n.specie.symbol) for n in nb if signs[n.specie.symbol] == role[i]]
        d_opp = [(n.nn_distance, n.specie.symbol) for n in nb if signs[n.specie.symbol] != role[i]]
        min_same = min(d_same)[0] if d_same else math.inf
        min_opp = min(d_opp)[0] if d_opp else math.inf
        if role[i] < 0:
            for d, ej in d_same:
                if d < L1_FACTOR * (COV.get(ei, 1.5) + COV.get(ej, 1.5)):
                    l1_bad.append("-".join(sorted((ei, ej))))
            if min_same < min_opp - TIE:
                l3_bad.append(f"{ei}->{min(d_same)[1]}")
        else:
            if min_same < min_opp - TIE:
                l2_bad.append(f"{ei}->{min(d_same)[1]}")
    return {"L1": not l1_bad, "L2": not l2_bad, "L3": not l3_bad,
            "L1_pairs": sorted(set(l1_bad)), "L2_pairs": sorted(set(l2_bad)), "L3_pairs": sorted(set(l3_bad))}


PER_CRYSTAL_TIMEOUT_S = 20   # deviation 2 in notes/PREREG.md: pathological generated compositions


class _Timeout(Exception):
    pass


def audit_one(item) -> dict:
    import signal

    def _h(signum, frame):
        raise _Timeout()
    signal.signal(signal.SIGALRM, _h)
    signal.alarm(PER_CRYSTAL_TIMEOUT_S)
    try:
        return _audit_one(item)
    except _Timeout:
        return {"split": item[0], "id": item[1], "parse_ok": False, "timeout": True}
    finally:
        signal.alarm(0)


def _audit_one(item) -> dict:
    split, ident, cif = item[:3]
    out = {"split": split, "id": ident}
    if len(item) > 3:
        out["their_smact"] = item[3]
    try:
        s = (Structure.from_dict(json.loads(cif)) if cif.lstrip().startswith("{")
             else Structure.from_str(cif, fmt="cif"))
    except Exception as exc:  # unparsable CIF counts as structurally invalid
        out.update({"parse_ok": False, "error": str(exc)[:200]})
        return out
    comp = {el.symbol: amt for el, amt in s.composition.items()}
    els, cnt = reduced_counts(comp)
    ch = charge_analysis(els, cnt, "smact14")
    st = charge_analysis(els, cnt, "icsd24", CLASSICAL_ANIONS)
    out.update({"parse_ok": True, "formula": s.composition.reduced_formula, "n_atoms": len(s),
                "cls": ch["cls"], "cls_strict": st["cls"], "R0": structural_valid(s), "R1": ch["r1"],
                "R1_icsd24": r1_icsd24(comp), "n_combos": ch["n_combos"]})
    if ch["cls"] == "ionic":
        out.update(local_rules(s, ch["signs"]))
        out["anions"] = sorted(e for e, sg in ch["signs"].items() if sg < 0)
    if st["cls"] == "ionic":
        out.update({k + "_strict": v for k, v in local_rules(s, st["signs"]).items()})
        out["anions_strict"] = sorted(e for e, sg in st["signs"].items() if sg < 0)
    return out


def iter_mp20(root: str):
    csv.field_size_limit(10**9)
    for split in ("train", "val", "test"):
        with open(os.path.join(root, f"{split}.csv"), newline="") as fh:
            for row in csv.DictReader(fh):
                yield (split, row["material_id"], row["cif"])


def iter_cif_dir(root: str, tag: str):
    for name in sorted(os.listdir(root)):
        if name.lower().endswith(".cif"):
            with open(os.path.join(root, name)) as fh:
                yield (tag, name, fh.read())


def iter_figshare(path: str, tag: str):
    """WyFormer figshare format (Kazeev et al.): gzip CSV, pymatgen Structure JSON in column 'structure'."""
    import gzip
    csv.field_size_limit(10**9)
    with gzip.open(path, "rt", newline="") as fh:
        r = csv.reader(fh)
        h = next(r)
        i_s, i_id, i_v = h.index("structure"), h.index("material_id"), h.index("smact_validity")
        for row in r:
            yield (tag, row[i_id], row[i_s], row[i_v].strip().lower() == "true")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def rate(rows: list[dict], rule: str) -> dict:
    app = [r for r in rows if r.get(rule) is not None]
    k = sum(bool(r[rule]) for r in app)
    lo, hi = wilson(k, len(app))
    return {"n": len(app), "satisfied": k, "share": (k / len(app)) if app else None, "ci95": [lo, hi]}


def verdict(share: float | None) -> str:
    if share is None:
        return "n/a"
    return "near-hard" if share >= 0.99 else ("borderline" if share >= 0.97 else "soft")


def summarise(rows: list[dict]) -> dict:
    ok = [r for r in rows if r.get("parse_ok")]
    ionic = [r for r in ok if r["cls"] == "ionic"]
    for r in ionic:
        r["all_local"] = bool(r["L1"] and r["L2"] and r["L3"])
    strict = [r for r in ok if r.get("cls_strict") == "ionic"]
    for r in strict:
        r["all_local_strict"] = bool(r["L1_strict"] and r["L2_strict"] and r["L3_strict"])
    summ = {
        "n_total": len(rows), "n_parsed": len(ok), "n_timeout": sum(bool(r.get("timeout")) for r in rows),
        "class_counts": dict(Counter(r["cls"] for r in ok)),
        "rules_all_crystals": {k: rate(ok, k) for k in ("R0", "R1", "R1_icsd24")},
        "rules_non_metal_compositions": {k: rate([r for r in ok if r["cls"] not in ("single", "all-metal")], k)
                                          for k in ("R1", "R1_icsd24")},
        "rules_ionic": {k: rate(ionic, k) for k in ("L1", "L2", "L3", "all_local")},
        "class_counts_strict": dict(Counter(r["cls_strict"] for r in ok)),
        "rules_ionic_strict": {k: rate(strict, k + "_strict") for k in ("L1", "L2", "L3", "all_local")},
        "R1_on_strict_ionic_share_of_all": len(strict) / len(ok) if ok else None,
        "top_L1_pairs_strict": Counter(p for r in strict for p in r["L1_pairs_strict"]).most_common(15),
        "top_L2_pairs_strict": Counter(p for r in strict for p in r["L2_pairs_strict"]).most_common(15),
        "top_L3_pairs_strict": Counter(p for r in strict for p in r["L3_pairs_strict"]).most_common(15),
        "by_split": {},
        "top_L1_pairs": Counter(p for r in ionic for p in r["L1_pairs"]).most_common(15),
        "top_L2_pairs": Counter(p for r in ionic for p in r["L2_pairs"]).most_common(15),
        "top_L3_pairs": Counter(p for r in ionic for p in r["L3_pairs"]).most_common(15),
        "n_capped_compositions": sum(r["cls"] == "capped" for r in ok),
    }
    for split in sorted({r["split"] for r in ok}):
        sub = [r for r in ok if r["split"] == split]
        sub_ionic = [r for r in sub if r["cls"] == "ionic"]
        sub_strict = [r for r in sub if r.get("cls_strict") == "ionic"]
        summ["by_split"][split] = {"R1": rate(sub, "R1"), "L1": rate(sub_ionic, "L1"),
                                   "L2": rate(sub_ionic, "L2"), "L3": rate(sub_ionic, "L3"),
                                   "L1_strict": rate(sub_strict, "L1_strict"),
                                   "L2_strict": rate(sub_strict, "L2_strict"),
                                   "L3_strict": rate(sub_strict, "L3_strict")}
    summ["verdicts"] = {
        "R0": verdict(summ["rules_all_crystals"]["R0"]["share"]),
        "R1 (all crystals)": verdict(summ["rules_all_crystals"]["R1"]["share"]),
        "R1 (non-metal compositions)": verdict(summ["rules_non_metal_compositions"]["R1"]["share"]),
        "L1": verdict(summ["rules_ionic"]["L1"]["share"]),
        "L2": verdict(summ["rules_ionic"]["L2"]["share"]),
        "L3": verdict(summ["rules_ionic"]["L3"]["share"]),
        "all_local": verdict(summ["rules_ionic"]["all_local"]["share"]),
        "L1 strict": verdict(summ["rules_ionic_strict"]["L1"]["share"]),
        "L2 strict": verdict(summ["rules_ionic_strict"]["L2"]["share"]),
        "L3 strict": verdict(summ["rules_ionic_strict"]["L3"]["share"]),
        "all_local strict": verdict(summ["rules_ionic_strict"]["all_local"]["share"]),
    }
    return summ


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp20", help="directory with MP-20 train/val/test.csv")
    ap.add_argument("--cif-dir", help="directory of CIF files (generated set)")
    ap.add_argument("--figshare", help="gzip CSV in the WyFormer figshare format (generated set, M0b)")
    ap.add_argument("--tag", default="generated")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="audit only the first N crystals (smoke test)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    items = list(iter_mp20(a.mp20) if a.mp20 else
                 iter_figshare(a.figshare, a.tag) if a.figshare else iter_cif_dir(a.cif_dir, a.tag))
    if a.limit:
        items = items[: a.limit]
    t0 = time.time()
    with Pool(a.workers) as pool:
        rows = pool.map(audit_one, items, chunksize=64)
    elapsed = time.time() - t0
    with open(os.path.join(a.out, "per_crystal.jsonl"), "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    summ = summarise(rows)
    summ.update({"elapsed_s": round(elapsed, 1), "workers": a.workers,
                 "source": a.mp20 or a.figshare or a.cif_dir, "limit": a.limit,
                 "agreement_R1_vs_their_smact": (lambda rr: {"n": len(rr), "agree": sum(r["R1"] == r["their_smact"] for r in rr)})(
                     [r for r in rows if r.get("parse_ok") and "their_smact" in r]),
                 "versions": {"python": sys.version.split()[0], "smact": getattr(smact, "__version__", "?"),
                              "pymatgen": __import__("pymatgen.core").core.__version__,
                              "numpy": np.__version__},
                 "settings": {"L1_factor": L1_FACTOR, "tie_A": TIE, "neigh_r": NEIGH_R,
                              "combo_cap": COMBO_CAP, "ox_list_R1": "smact14",
                              "strict": "icsd24 signs; anions limited to " + ",".join(sorted(CLASSICAL_ANIONS))}})
    with open(os.path.join(a.out, "summary.json"), "w") as fh:
        json.dump(summ, fh, indent=1)
    print(json.dumps({k: summ[k] for k in ("n_total", "n_parsed", "class_counts", "class_counts_strict",
                                           "verdicts", "elapsed_s")}, indent=1))


if __name__ == "__main__":
    main()
