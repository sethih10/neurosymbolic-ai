"""Build data/jarvis/table.npz from the JARVIS-DFT 3D zip (figshare 10.6084/m9.figshare.6815699, file 38521619).
Features: composition statistics of 12 elemental properties, volume per atom, density, sites, space-group number, crystal
system. Labels: OptB88vdW gap, e_hull, |moment|, Voigt K and G, mean electronic eps, spillage. The licence field of the
record is empty, so the table stays local (gitignored).
Usage: python experiments/q_table.py <zip> data/jarvis/table.npz
"""
import json
import sys
import warnings
import zipfile

import numpy as np
from pymatgen.core import Composition, Element

from q_specs import CENTRO, SPECS, TOXIC, spec_cols, spec_truth

warnings.filterwarnings("ignore")
CRYS = ["triclinic", "monoclinic", "orthorhombic", "tetragonal", "trigonal", "hexagonal", "cubic"]


def el_vec(sym):
    e = Element(sym)
    def f(x):
        try:
            x = float(x)
            return x if np.isfinite(x) else 0.0
        except Exception:
            return 0.0
    val = e.full_electronic_structure
    occ = {k: sum(n for _, l, n in val[-4:] if l == k) for k in "spdf"}
    return [e.Z, e.group, e.row, f(e.X), f(e.atomic_radius), f(e.atomic_mass), f(e.mendeleev_no), f(e.melting_point),
            occ["s"], occ["p"], occ["d"], occ["f"]]


def main():
    z = zipfile.ZipFile(sys.argv[1])
    d = json.load(z.open(z.namelist()[0]))
    cache, X, lab, chem, tox, cen, jid = {}, [], [], [], [], [], []
    num = lambda v: float(v) if isinstance(v, (int, float)) or (isinstance(v, str) and v not in ("na", "")) else np.nan
    for r in d:
        c = Composition(r["formula"]).fractional_composition
        els = [e.symbol for e in c]
        for s in els:
            if s not in cache:
                cache[s] = el_vec(s)
        P = np.array([cache[s] for s in els]); w = np.array([c[s] for s in els])[:, None]
        mu = (P * w).sum(0)
        L = np.array(r["atoms"]["lattice_mat"]); vol = abs(np.linalg.det(L)); n = len(r["atoms"]["elements"])
        X.append(np.concatenate([mu, np.sqrt((w * (P - mu) ** 2).sum(0)), P.min(0), P.max(0),
                                 [len(els), w.max(), vol / n, num(r["density"]), n, int(r["spg_number"]),
                                  CRYS.index(r["crys"]) if r["crys"] in CRYS else -1]]))
        eps = np.mean([num(r[k]) for k in ("epsx", "epsy", "epsz")])
        lab.append([num(r["ehull"]), num(r["optb88vdw_bandgap"]), abs(num(r["magmom_oszicar"])), num(r["bulk_modulus_kv"]),
                    num(r["shear_modulus_gv"]), eps, num(r["spillage"])])
        chem.append("-".join(sorted(els))); tox.append(bool(set(els) & TOXIC)); cen.append(int(r["spg_number"]) in CENTRO)
        jid.append(r["jid"])
    lab = np.array(lab)
    t = dict(zip(["ehull", "gap", "mag", "K", "G", "eps", "spill"], lab.T))
    t.update(toxic=np.array(tox), centro=np.array(cen), chem=np.array(chem), jid=np.array(jid), X=np.array(X, dtype=np.float32))
    np.savez_compressed(sys.argv[2], **t)
    print("rows", len(jid), "features", t["X"].shape[1], "chemical systems", len(set(chem)))
    for s in SPECS:
        ok = np.all([np.isfinite(t[c]) for c in spec_cols(s)], axis=0)
        y = spec_truth(t, s)[ok]
        print(f"{s:32s} labelled {ok.sum():6d}  positives {y.sum():5d}  base rate {100*y.mean():.2f}%")


main()
