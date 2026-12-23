# neurosymbolic-ai

Can neurosymbolic methods help **AI for materials, especially crystal generation**? This repository explores two NeurIPS 2025 papers from Inoue's group at NII:
- **MOD-ECL**: t-norm logical-constraint losses with adaptive t-norm selection;
- **SGAT**: differentiable weighted MaxSAT with graph attention.

It also checks whether these ideas have already been used in materials science.

- Start with `CLAUDE.md`: task, state, next steps, conventions.
- Paper summaries: `notes/PAPERS.md`. Measurements: `notes/PREREG.md` and `results/`. Verified literature: `refs/REFERENCES.md`.

```bash
source env.sh                                            # Roihu: python-pytorch module + venv (see CLAUDE.md)
python -I experiments/m0_rule_audit.py --mp20 ../info-geom/data/mp_20 --out results/m0   # rule audit, MP-20
python -I experiments/m0_subsets.py results/m0 && python -I experiments/m0_figure.py results/m0
python -I experiments/m0b_compare.py results/m0b         # generators vs real (needs results/m0b/<model>/)
python -I experiments/m1_maxsat_scaling.py results/m1    # exact MaxSAT scaling
```
