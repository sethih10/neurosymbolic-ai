# Handoff for the next Claude session

Read this first. **Update the "State" and "Next steps" sections whenever you make progress, and commit and push** (see "Git").

## The task

The user (Harshit Sethi, GitHub `sethih10`) works on AI for materials and geometric deep learning and is not a computer scientist. At a group meeting they introduced two NeurIPS 2025 papers from Katsumi Inoue's group (NII, Tokyo); links are in `papers/README.md`:

- **P1, MOD-ECL**: symbolic reasoning helps machine learning. Logical clauses become a t-norm loss, the t-norm is chosen by a bandit, and lambda is scheduled.
- **P2, SGAT**: machine learning helps symbolic reasoning. A graph-attention network solves weighted MaxSAT differentiably.

Their request, 2026-12-23:
- "explore if we can use these methods in some way for AI for materials, especially generation ... do a systematic search and thinking";
- "also check if someone has already used these ideas of neurosymbolic AI";
- keep notes and code here so another Claude can continue, commit as sethih10 (not Claude).

## How the user wants work done

- British English, plain language, short bullet points.
- Label every claim **checked** (read in the paper or verified in an API record), **agent-reported** (a search agent's summary), **measured** (our own analysis) or **open**.
- Do not claim novelty. Say "we found no work that ...".
- **Measure rather than argue**: if something can be tested with data in reasonable time, test it.
- Before each experiment, write predictions and a decision rule in `notes/PREREG.md`. Record changes afterwards as numbered "Deviations"; never edit the text written beforehand.
- Every result needs a figure, with consistent colours (reference palette: blue `#257de0`, orange `#f47230`, aqua `#00b894`).
- Ask before changing the plan, before using shared GPU partitions other than `gputest`/`gpuinteractive`, and before downloads above 1 GB.
- Cite only references with `final` = verified in `refs/*verification.json`.

## Git

- Remote: `git@github.com:sethih10/neurosymbolic-ai.git` (SSH works on this machine; HTTPS has no credentials).
- Commits are authored by the user's git identity (Harshit Sethi <sethih10@gmail.com>, already in the global git config). **Do not add a Claude "Co-Authored-By" line.** The user asked for this explicitly.
- Do not commit `env/`, `data/` (the figshare samples have no licence), the papers' PDFs or text (copyright), or large `per_crystal.jsonl` files. `.gitignore` covers all of these.

## Environment (Roihu, CSC)

- `source env.sh`: `python-pytorch/2.13` module plus the venv `env/` (pymatgen, smact 4.0.0, python-sat, ortools). If `env/` is missing, recreate it:
  `module load python-pytorch/2.13 && python3 -m venv --system-site-packages env && source env/bin/activate && pip install pymatgen smact python-sat ortools`
  - Do not install `pindakaas`: it breaks `pysat.pb`.
- MP-20 is read from `../info-geom/data/mp_20/` (a sibling project; read only).
- Generated sets (M0b): figshare 10.6084/m9.figshare.29145101.v6. The `folder_structure` field of the figshare API maps file ids to model paths. Download commands are in `notes/LOG.md`. Files go into `data/wyformer_figshare/<model>/`.
- Run analysis on the login node (4 threads) or on `gputest`. GPU and login nodes are ARM (aarch64).
- **Search caveat**: a search agent on *molecular* neurosymbolic chemistry was stopped twice by Anthropic safeguards. Molecules are therefore covered only through the broad prior-art search. Keep agent prompts to inorganic materials and solvers.

## Environment (the user's MacBook, since 2026-12-24)

- `source ~/.venvs/neurosymbolic-ai/bin/activate` (Python 3.11, torch 2.8.0, torch_geometric 2.8.1, pymatgen, ortools, python-sat, numba). It is outside OneDrive on purpose. Do not upgrade torch: newer versions break torch_geometric.
- The repository is inside OneDrive, and syncing stalled a training run. Keep heavy or temporary data elsewhere (`NS_G1_DATA` for G1).
- JARVIS table: download figshare file 38521619, then `python experiments/q_table.py <zip> data/jarvis/table.npz` (licence field empty, so local only).
- No access to Roihu data from here (`data/wyformer_figshare/`, `../info-geom`).

## Layout

| Path | What |
|---|---|
| `notes/PAPERS.md` | what P1 and P2 actually do, with page numbers, and what transfers |
| `notes/SCOPE.md` | research question, scope, search protocol |
| `notes/PREREG.md` | M0 and M0b: predictions, decision rules, deviations, outcomes |
| `notes/IDEAS_DRAFT.md` | six candidate directions, I1-I6 |
| `notes/LOG.md` | what was run and when |
| `notes/APPLICATIONS.md` | round 2: which materials problems fit the methods, results, best lead |
| `experiments/{g1_grand_canonical,q1_specs,q1_controls,r1_exact_rules,round2_report}.py` | round 2 tests and figure; `q_specs.py` holds the specifications |
| `experiments/m0_rule_audit.py` | rule audit (R0 distances, R1 SMACT charge balance, L1-L3 local ionic rules) on MP-20 or generated sets |
| `experiments/m0_subsets.py`, `m0_figure.py` | breakdown by anion family; figure |
| `experiments/m0b_compare.py` | generated vs real violation rates, figure |
| `experiments/m1_maxsat_scaling.py` | exact MaxSAT (RC2) time vs cell size, fcc decoration |
| `refs/verify_refs.py` | reference checker (arXiv, Crossref, OpenReview) |
| `refs/REFERENCES.md`, `refs/references_verified.json` | 257 verified works with agent summaries |
| `refs/sweep_raw.json` | raw output of the 6 search angles, including depth notes and gaps |
| `refs/prior_art_broad.json` | broad prior-art search (54 works, 46 verified) |
| `results/m0/`, `results/m0b/`, `results/m1/` | summaries and figures |

## State (update this)

**Round 2, 2026-12-24: applications chosen to fit the methods. Read `notes/APPLICATIONS.md` first.** The user asked to look for potential applications. All three tests were pre-registered and ran on the user's MacBook.

| Test | Result |
|---|---|
| Q1: design specification (AND/OR/NOT over properties) as a t-norm score, JARVIS-DFT, 8 specifications | **Best lead.** Product score beats every baseline in average precision on 8 of 8 (3.3x a filter on predicted values, 1.19x a plain average). Those are with 2,000 training materials. In the top 100 the gain over the average is only 3% (1% with 10,000). Choosing the t-norm adds nothing |
| R1: MOD-ECL rule loss with rules that are 100% true (19 labels, 33 clauses) | Not needed: no gain, strong losses do harm. Exact decoding raises "all labels right" from 9.0% to 14.4% |
| G1: SGAT with no hard clauses (fixed chemical potential, collinear magnets) | Valid answers but poor: 14.8% residual energy vs 0% for annealing. Dropped |

Prior art for the lead: AND for crystals exists (FK-ReMask 2610.24828); AND/OR/NOT exists for images and ligands (LOGDIFF 2602.05549). We found no OR/NOT specifications for crystal generation, after a short search only.

**Round 1**, as of 2026-12-23 (end of day). **Read `REPORT.md` (v2)**; this is its summary. Details and every prediction vs outcome are in `notes/PREREG.md`; commands and job ids are in `notes/LOG.md`.

**Answer to the user's questions.**
- *Has anyone done it?* No.
  - Nobody uses a t-norm rule loss (P1) or MaxSAT repair/decoding (P2) for crystal generation. Checked by keyword search, by the citation graphs of 26 seeds (about 2,200 works) and by Japanese sources (agent-reported).
  - MOD-ECL and SGAT have 2-3 and 4-6 citing works, none in materials.
  - The SGAT authors are adding hard constraints themselves: KAKEN 26KJ1228, and the SGAT-NuWLS-c hybrid in the MaxSAT Evaluation 2026.
- *Can the methods be used?* Not as they are; P1's idea can, in a changed form. See the table below and REPORT.md sections 4-5.

**Measurements** (all pre-registered):

| Test | Result |
|---|---|
| M0 (45,229 MP-20 crystals) | Rules are soft: charge balance 90.6%, local ionic rules L1-L3 96-98%. Near-hard only for oxides (99.3%) and halides; chalcogenides 88.6%, pnictides 76% |
| M0b (7 generators, figshare samples) | They break charge balance 1.6-2.1x and the local rules 1.3-8.5x as often as real crystals (SymmCD and CrystalFormer about 8x). This holds within families and after relaxation |
| M0c (CHGNet) / M0d (DFT, about 10,000 MatterGen and MiAD samples) | Rule-breakers are far less often metastable. DFT: MatterGen 24% vs 50%; MiAD 52% vs 80%; MatterGen oxides 9% vs 43% (p = 1e-27) |
| M1 | Exact CP-SAT is instant at MP-20 sizes; no proof at about 100+ sites for frustrated fcc ordering (it depends on symmetry and density) |
| A1 (exact MaxSAT minimal-change re-decoration of 800 rule-breakers, MACE relaxation, controls) | Only 32.5% fully repairable. Pooled median ΔE +0.004 eV/atom: a symptom, not a lever. It beats random (p = 1e-5). It helps Wyckoff-first models (−0.025) and harms diffusion models (+0.022). CHGNet agrees |
| C0 (the authors' SGAT trained on 560 of our instances) | 0 of 240 feasible (exact 0/1 scoring of every candidate). It breaks composition on fcc. Cause: no hard-clause support |

**Corrections to REPORT v1 that the next session must not repeat.**
- OxiGen's training arm was an exact structured likelihood, not a penalty loss, with no training-only arm and one rule, so it is not strong evidence against rule losses.
- Szymanski & Bartel: random prototypes match generators only on the strict on-hull rate.
- Liu 2611.15091 is a big-M loss without guarantees.
- SGAT's appendices are in the proceedings PDF.

**Research assets.**
- `refs/REFERENCES.md`: 395 verified works.
- `refs/deep_research_raw.json`: full-text reads with claim checks, 4 angles, critic, follow-ups.
- Key theory for rule placement: Wang et al. 2307.03886; Nishino et al. ICML 2024 (Nishino is a co-researcher in Sugiyama's CREST project JPMJCR22D3 with Inoue); posterior regularisation. Our rules are soft, so a **rate-matched per-family** target (dual ascent on the gap to the data rate) replaces MOD-ECL's bandit and growing lambda.

**Local-only data** (gitignored):
- `data/wyformer_figshare/`: figshare 29145101 v6, licence field empty, so do not redistribute.
- `data/c0/`: SGAT training runs.
- `results/a1/{tasks.jsonl, relax/, wcnf/}`.
- `third_party/SGAT-MS` (commit c1efa16).

**Environment.**
- `source env.sh` gives mace-torch 0.3.17 (model in `data/mace/`), chgnet 0.4.2, python-sat, ortools, pymatgen, smact 4.0.0.
- gputest allows one running job and two submitted per user; 8-minute jobs get backfilled sooner.
- Do not run SGAT's code with `python -I` (its modules import each other); its parser reads 'h' as weight 1.

## Next steps

0. **Proposed, waiting for the user** (round 2): steer a released crystal generator with a logical design specification; compare product logic, weighted average and AND only; include one OR and one NOT specification. Needs a GPU. Before that, do a fuller prior-art check on OR/NOT specifications for crystals. Plan and stopping rule: `notes/APPLICATIONS.md`.
1. **Waiting for the user** to choose from `REPORT.md` section 5 (round 1).
   - Rank 1: rate-matched, family-conditioned rule terms during generation (needs GPU training; ask first).
   - Rank 2: exact rule-aware decoding with generator log-probabilities (training-free).
2. Open checks:
   - rule base rates on an experimental subset of MP;
   - a DFT spot check of A1;
   - the molecular neurosymbolic search (safeguards stopped it twice).
3. Do not start training runs without asking. Ask before sharing the A1 WCNF instances (derived from unlicensed figshare data).
