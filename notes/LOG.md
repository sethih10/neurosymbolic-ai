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
- The first sweep workflow was interrupted at the critic step. Six of seven angles were cached and extracted to `refs/sweep_raw.json`. The `nesy_chemistry` angle failed: a rerun as a separate agent was stopped by Anthropic safeguards. A broad prior-art agent ran instead: `refs/prior_art_broad.json`.
- Verification: 319 sweep records, 313 verified (5 code repositories via the GitHub API, 3 by arXiv id where the journal title differs). Prior-art works: 46 of 54 verified. Deduplicated list of 257 works: `refs/REFERENCES.md`.
- M0b: figshare downloads with `experiments/fetch_m0b_data.sh`, plus the relaxed files (ids 65498610, 65498757, 65498661, 65498712, 65498805). A run on DiffCSP++ hung on one composition, so a 20 s per-crystal limit was added (deviation 2); no crystal hit it.
- M0c: `experiments/m0c_rules_vs_stability.py`.
- Git: the repository was initialised and pushed to `sethih10/neurosymbolic-ai` over SSH; commits are authored by the user.
