"""M0 exploratory (NOT pre-registered): rule satisfaction by anion family, strict ionic class.
Usage: python -I experiments/m0_subsets.py results/m0"""
import json, math, sys
from collections import defaultdict

root = sys.argv[1]
rows = [json.loads(l) for l in open(f"{root}/per_crystal.jsonl")]
strict = [r for r in rows if r.get("cls_strict") == "ionic"]
CHALC, PNICT, HAL = {"S", "Se", "Te"}, {"N", "P", "As"}, {"F", "Cl", "Br", "I"}

def family(an):
    a = set(an)
    if a <= {"O"}: return "oxide only"
    if a <= HAL: return "halide only"
    if a <= {"O"} | HAL: return "oxide + halide"
    if a <= {"O", "H"} | HAL and "H" in a: return "with hydride"
    if a & CHALC and not a & PNICT: return "chalcogenide (S/Se/Te), no pnictide"
    if a & PNICT and not a & CHALC: return "pnictide (N/P/As), no chalcogenide"
    return "mixed chalcogenide + pnictide"

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z*z/n; c = (p + z*z/(2*n)) / d
    h = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return c - h, c + h

groups = defaultdict(list)
for r in strict:
    groups[family(r["anions_strict"])].append(r)
out = {}
for g, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    out[g] = {"n": len(rs)}
    for rule in ("L1", "L2", "L3"):
        k = sum(r[rule + "_strict"] for r in rs)
        lo, hi = wilson(k, len(rs))
        out[g][rule] = {"share": k / len(rs), "ci95": [lo, hi]}
    k = sum(r[f"L1_strict"] and r["L2_strict"] and r["L3_strict"] for r in rs)
    out[g]["all_local"] = {"share": k / len(rs), "ci95": list(wilson(k, len(rs)))}
    out[g]["R1"] = sum(r["R1"] for r in rs) / len(rs)
json.dump(out, open(f"{root}/subsets_by_anion_family.json", "w"), indent=1)
for g, d in out.items():
    print(f"{g:40s} n={d['n']:6d}  " + "  ".join(f"{k}={100*d[k]['share']:.2f}%" for k in ("L1", "L2", "L3", "all_local")))
