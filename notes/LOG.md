# Log

## 2026-12-23

- The user introduced two NeurIPS 2025 papers at the group meeting and asked whether they can be used for AI for materials, especially generation. Folder: this one (the name on disk is `neurosymboli-ai`).
- Papers fetched from papers.nips.cc. Text extracted with pypdf in a scratch venv; PDFs and text are in `papers/`. Method summaries are in `notes/PAPERS.md`.
- Environment: `env/` venv on `python-pytorch/2.13` with pymatgen 2026.12.15, smact 4.0.0 and python-sat 1.9.dev27. Set up with `source env.sh`. MP-20 is read from `../info-geom/data/mp_20/` (read only).
- Scope and search protocol: `notes/SCOPE.md`.
- **Literature sweep**: workflow `nesy-materials-lit-sweep` (run wf_cf65991c-5d9). Seven search angles, a completeness critic, and up to two follow-up searches.
- **M0 rule audit**: pre-registered in `notes/PREREG.md`.
  - A 300-crystal smoke test found intermetallics classed as ionic, so the strict class was added (deviation 1).
  - Full run: 45,229 crystals in 52 s on 4 login-node cores. Results in `results/m0/`, figure `results/m0/fig_m0.png`.
  - Exploratory breakdown by anion family: `experiments/m0_subsets.py`.
- **Reference checker**: `refs/verify_refs.py` (arXiv API, Crossref, OpenReview). Tested on four real references and one fake one; all were classified correctly.
