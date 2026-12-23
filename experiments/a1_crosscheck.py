"""A1 cross-check (pre-registered addition): CHGNet single-point energies of the MACE-relaxed structures.
Usage: python -I experiments/a1_crosscheck.py results/a1   -> results/a1/crosscheck_chgnet.json
"""
import glob
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
import numpy as np

root = sys.argv[1]
from chgnet.model import CHGNet
from pymatgen.core import Structure

model = CHGNet.load()
relax = {}
for f in glob.glob(os.path.join(root, "relax", "*.jsonl")):
    for line in open(f):
        r = json.loads(line)
        if "error" not in r:
            relax[r["uid"]] = r
reps = [json.loads(l) for l in open(os.path.join(root, "repairs.jsonl"))]
uids, structs = [], []
for rec in reps:
    if rec.get("skip") or rec["maxsat"]["changed"] == 0:
        continue
    for arm in ("orig", "maxsat", "random", "ewald"):
        u = f"{rec['model']}|{rec['id']}|{arm}"
        if u in relax:
            uids.append(u)
            structs.append(Structure.from_dict(relax[u]["final"]))
E = {}
B = 64
for k in range(0, len(structs), B):
    preds = model.predict_structure(structs[k:k + B], task="e", batch_size=B)
    for u, p in zip(uids[k:k + B], preds):
        E[u] = float(np.asarray(p["e"]).reshape(-1)[0])     # eV/atom
rows = []
for rec in reps:
    if rec.get("skip") or rec["maxsat"]["changed"] == 0:
        continue
    o = f"{rec['model']}|{rec['id']}|orig"
    if o not in E:
        continue
    for arm in ("maxsat", "random", "ewald"):
        u = f"{rec['model']}|{rec['id']}|{arm}"
        if u in E:
            rows.append({"model": rec["model"], "id": rec["id"], "arm": arm,
                         "dE_mace": relax[u]["e_per_atom"] - relax[o]["e_per_atom"], "dE_chgnet": E[u] - E[o]})
out = {"n_structures": len(E), "by_arm": {}}
for arm in ("maxsat", "random", "ewald"):
    rs = [r for r in rows if r["arm"] == arm]
    if not rs:
        continue
    m, c = np.array([r["dE_mace"] for r in rs]), np.array([r["dE_chgnet"] for r in rs])
    big = np.abs(m) > 0.02
    out["by_arm"][arm] = {"n": len(rs), "median_dE_mace": float(np.median(m)), "median_dE_chgnet": float(np.median(c)),
                          "same_sign_of_median": bool(np.sign(np.median(m)) == np.sign(np.median(c))),
                          "sign_agreement_where_|dE_mace|>0.02": float(np.mean(np.sign(m[big]) == np.sign(c[big]))) if big.any() else None,
                          "n_|dE_mace|>0.02": int(big.sum()), "pearson_r": float(np.corrcoef(m, c)[0, 1])}
json.dump({"summary": out, "rows": rows}, open(os.path.join(root, "crosscheck_chgnet.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
