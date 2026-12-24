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
- **M1, exploratory: when does exact MaxSAT get hard for crystal decoration?** (`experiments/m1_maxsat_scaling.py`, `m1b_cpsat.py`, `results/m1/`)
  - Problem: binary fcc decoration at a fixed 50/50 composition. Nearest-neighbour like pairs cost 2 and second-neighbour unlike pairs cost 1, which makes it frustrated. The composition is a hard cardinality constraint.
  - RC2 (core-guided MaxSAT, python-sat): 4 sites in 1 ms; **32 sites timed out at 120 s**.
  - OR-Tools CP-SAT (4 workers): 32 sites optimal in 1.3 s. 108 sites not proven in 120 s (best 432, bound 424). 256 sites: best 1024, bound 968.
  - Swap annealing (best of 5): matches the optimum at 32 sites and the best known at 108. Worse at 256 sites (1048 vs 1024).
  - **Reading**:
    - Exact solving is fine for MP-20-sized cells (at most 20 atoms), if the right solver is used: RC2 is a poor choice for frustrated instances with a cardinality constraint.
    - *Certified* optimality gets hard at about 100 sites or more (supercells, ordering of disordered structures, cluster-expansion ground states). That is where a learned solver such as SGAT could add value, against strong baselines (CP-SAT, annealing, simulated bifurcation).
- 2026-12-23 afternoon: the user asked to "make a try" (A1) and for more thorough research.
  - Pre-registered M0d, A1 and C0.
  - mace-torch 0.3.17 installed in `env/`; model copied to `data/mace/` (sha256 75428afe...).
  - Downloaded from figshare: MatterGen_CHGNet (65498775), MatterGen_DFT10k (65498808), MiAD_DFT (65498820), SymmCD_DFT (65498634), DiffCSP_DFT (65498652).
  - M0d run.
  - A1 prepare: 800 crystals (DiffCSP 56, DiffCSP++ 50, CrystalFormer 94, SymmCD 300 of 893, MatterGen 300 of 508), 2,503 tasks, 1,114 s on 4 login-node cores. RC2 solved 742; CP-SAT the other 58 after RC2's 60 s limit.
  - Bugs fixed before the full run: numpy indices in clauses; CP-SAT variable count; per-process hash seeds replaced by crc32.
  - GPU jobs: gputest allows one running job and two submitted per user.
- A1 relaxations: 2,503 done over gputest jobs 4313750, 4313987, 4316059, 4316349, 4319600 and 4319947 (one running job per user; short 8-min jobs were backfilled sooner). 16 processes per GPU was GPU-bound at about 90 steps/s; no MPS on the nodes. Analysis, CHGNet cross-check (chgnet 0.4.2 installed in env/), exploratory breakdown.
- C0: trained twice (mis-configured, then the authors' settings); added exact 0/1 scoring of LS-SGAT candidates (`c0_sgat.py exact`).
- Deep-research workflow wf_812bcd13-160: 5 readers, 4 sweeps, critic, 2 follow-ups (resumed after a session restart). 193 + 55 candidate references checked; 172 new verified works appended to refs/REFERENCES.md (395 verified in total). Raw output in refs/deep_research_raw.json.

## 2026-12-24

- The user asked to continue and look for potential applications. Work moved to the user's MacBook (M2, 8 cores, 16 GB); environment in `~/.venvs/neurosymbolic-ai`.
- Round 2 pre-registered and committed (0f4a353) before any run: G1, Q1, R1. Deviations are listed in `notes/PREREG.md`.
- Data: JARVIS-DFT 3D (figshare file 38521619, 41 MB). SGAT-MS at commit c1efa16, CPU, 300 epochs on 80 instances.
- Runs: Q1 with 10 splits at n = 2,000 and 10,000; harder baselines with 10 splits at n = 2,000 and 5 at n = 10,000; R1 with 5 seeds at each size; G1 on 21 instances.
- Prior art: about 10 web searches; 6 references verified (`refs/round2_verification.json`). arXiv keyword searches were rate-limited (HTTP 429) and not completed.
