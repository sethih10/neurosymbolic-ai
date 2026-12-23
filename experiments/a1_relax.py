"""A1, step 2 (GPU): relax every task structure with MACE-MPA-0 (pre-registered protocol, notes/PREREG.md A1).
FIRE + FrechetCellFilter (positions and cell), fmax 0.05 eV/A, at most 500 steps, float64.
Resumable: skips uids already present in any results/a1/relax/*.jsonl; stops cleanly before --budget seconds.
Usage: python -I experiments/a1_relax.py --tasks results/a1/tasks.jsonl --out results/a1/relax --rank R --world W
"""
import argparse
import glob
import json
import os
import time
import warnings

warnings.filterwarnings("ignore")


def done_uids(out_dir):
    done = set()
    for f in glob.glob(os.path.join(out_dir, "*.jsonl")):
        for line in open(f):
            try:
                done.add(json.loads(line)["uid"])
            except Exception:
                pass
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rank", type=int, default=0)
    ap.add_argument("--world", type=int, default=1)
    ap.add_argument("--model", default="data/mace/mace-mpa-0-medium.model")
    ap.add_argument("--fmax", type=float, default=0.05)
    ap.add_argument("--steps", type=int, default=500)
    ap.add_argument("--budget", type=float, default=1e9, help="seconds; stop starting new tasks after this")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    t_start = time.time()
    os.makedirs(a.out, exist_ok=True)

    import torch
    from ase.filters import FrechetCellFilter
    from ase.optimize import FIRE
    from mace.calculators import mace_mp
    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    calc = mace_mp(model=a.model, device=dev, default_dtype="float64")
    done = done_uids(a.out)
    tasks = []
    for k, l in enumerate(open(a.tasks)):
        if k % a.world != a.rank:
            continue
        try:
            tasks.append(json.loads(l))
        except json.JSONDecodeError:   # a partly written last line while step 1 is still writing
            break
    tasks = [t for t in tasks if t["uid"] not in done]
    out = open(os.path.join(a.out, f"shard_{a.tag}{a.rank:03d}_of_{a.world:03d}.jsonl"), "a")
    n = 0
    for t in tasks:
        if time.time() - t_start > a.budget:
            break
        rec = {"uid": t["uid"], "model": t["model"], "id": t["id"], "arm": t["arm"], "device": dev}
        t0 = time.time()
        try:
            atoms = AseAtomsAdaptor.get_atoms(Structure.from_dict(t["structure"]))
            atoms.calc = calc
            rec["e0_per_atom"] = float(atoms.get_potential_energy()) / len(atoms)
            opt = FIRE(FrechetCellFilter(atoms), logfile=None)
            rec["converged"] = bool(opt.run(fmax=a.fmax, steps=a.steps))
            rec["steps"] = int(opt.nsteps)
            rec["e_per_atom"] = float(atoms.get_potential_energy()) / len(atoms)
            rec["final"] = AseAtomsAdaptor.get_structure(atoms).as_dict()
        except Exception as exc:  # recorded, not hidden
            rec["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
        rec["seconds"] = time.time() - t0
        out.write(json.dumps(rec) + "\n")
        out.flush()
        n += 1
    print(json.dumps({"rank": a.rank, "world": a.world, "done_now": n, "remaining_in_shard": len(tasks) - n,
                      "seconds": time.time() - t_start, "device": dev}), flush=True)


if __name__ == "__main__":
    main()
