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

## Layout

| Path | What |
|---|---|
| `notes/PAPERS.md` | what P1 and P2 actually do, with page numbers, and what transfers |
| `notes/SCOPE.md` | research question, scope, search protocol |
| `notes/PREREG.md` | M0 and M0b: predictions, decision rules, deviations, outcomes |
| `notes/IDEAS_DRAFT.md` | six candidate directions, I1-I6 |
| `notes/LOG.md` | what was run and when |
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

As of 2026-12-23:

**Literature sweep**: 6 of 7 angles done, 319 records, of which 313 verified. The molecular-chemistry angle failed twice (safeguards).

**Prior art** (agent-reported; identifiers verified):
- Nobody has reused MOD-ECL or SGAT outside their own domains (MOD-ECL has 2 citing works, SGAT 4, none in chemistry or materials).
- No t-norm clause loss on a crystal generator was found, and no differentiable or GNN MaxSAT solver for crystal decoration or ordering.
- Closest works:
  - OxiGen (arXiv:2610.08296, Giunchiglia's group, the ROAD-R authors): exact charge-neutrality layer in crystal generation. It found a training-time loss gave no consistent gain over enforcing the rule at sampling time.
  - GNT-CSP (arXiv:2604.23921): GNN as a solver for crystal structure prediction.
  - NSGGM (arXiv:2602.16954): neural proposals plus Max-SMT, for graphs and molecules.
  - Deep Reasoning Networks (Nature Machine Intelligence 2021): rules inside a network for X-ray phase mapping.
  - Huang et al. PRB 2016: MaxSAT for cluster-expansion ground states.

**M0, measured on 45,229 MP-20 crystals**: no chemistry rule except minimum distance is near-hard (at least 99%).

| Rule | Share of real crystals that obey it |
|---|---|
| R1, charge balance (SMACT) | 90.6% |
| L1, no anion-anion bond (strict ionic class) | 96.1% |
| L2, cation's nearest atom is an anion | 98.2% |
| L3, anion's nearest atom is a cation | 96.7% |

- The local rules are near-hard for oxides (99.3%) and oxide-halides (99.2%), but soft for chalcogenides (88.6%) and pnictides (76.0%).
- So rules must be **weighted or family-conditioned**, not ROAD-R-style hard requirements.

**M0b (measured; 7 generators trained on MP-20, raw samples from figshare, vs the MP-20 test split).**
- Every generator breaks charge balance 1.6-2.1x as often as real crystals (real 9.0%).
- The local rules are broken 1.3-2.6x as often (DiffCSP, DiffCSP++, MatterGen-MP20, MiAD, WyFormer+DiffCSP++) and 7.5-8.5x (SymmCD, CrystalFormer).
- The excess holds *within* anion families. Among oxides, real crystals break the local rules 0.8% of the time; DiffCSP and MatterGen 3.8%, DiffCSP++ 6.1%, SymmCD and CrystalFormer 46-52%.
- After CHGNet relaxation the excess remains (SymmCD and CrystalFormer about 28% vs 5.7% real).

**M0c (measured; relaxed samples, CHGNet E_hull).**
- Crystals that break the local rules are less often metastable: SymmCD 26% vs 55%, CrystalFormer 36% vs 63% (both highly significant).
- For DiffCSP (+10.8 points) and DiffCSP++ (+5.0) the gap is small and not significant at n of about 300.
- It is correlation only. Whether *enforcing* the rules raises S.U.N. is **open**, and is the experiment to run.

**M1 (measured).** Frustrated fcc decoration at fixed composition:
- CP-SAT proves the optimum at 32 sites in 1.3 s, but not at 108 or 256 sites within 120 s.
- RC2 fails already at 32 sites.
- So learned solvers matter only for supercells of about 100 sites or more.

**Per-idea prior art** (`refs/prior_art_ideas.json`, identifiers verified in `refs/prior_art_ideas_verification.json`): all six ideas are "partly done"; none is fully covered.

**`REPORT.md` is written**: short answer, prior art, measurements, ranked directions A-E, the case against, the proposed next step.

**M0d (measured, DFT; MatterGen and MiAD, about 10,000 samples each).**
- Ionic crystals that break L1-L3 are far less often DFT-metastable:
  - MatterGen 23.6% vs 50.4% (n = 479 / 2,817, p = 1e-27);
  - MiAD 52.0% vs 80.2% (p = 5e-27);
  - MatterGen, oxides only: 8.8% vs 42.9%.
- The weak DiffCSP result in M0c was low power.

**Session of 2026-12-23 (afternoon); the user said "make a try ... and do a more thorough research".**
- *A1* (MaxSAT repair test): pre-registered.
  - `experiments/a1_prepare.py` done: 800 crystals, 2,503 structures to relax.
  - Fully repairable at fixed composition: only 32.5% (prediction of at least 70% missed).
  - MaxSAT repair raises the Ewald energy more often than it lowers it.
  - Relaxations: `experiments/a1_relax.sbatch` on gputest (one running job per user, two submitted at most; resumable). Analysis: `experiments/a1_analyse.py results/a1`.
- *C0* (SGAT on materials MaxSAT): `experiments/c0_sgat.py` (convert, dataset, train, solve).
  - The authors' code is in `third_party/SGAT-MS` (gitignored), with no pretrained weights, so SGAT is trained on 560 A1 instances and tested on 240 plus the 3 fcc instances.
  - Our WCNF files use 'h' for hard clauses, which SGAT's parser reads as weight 1; `c0_sgat.py convert` rewrites them with explicit top weights.
- *Deeper research*: workflow `nesy-materials-deep-research` (5 full-text readers with claim checks, 4 new angles, critic, follow-ups). Corrections so far:
  - OxiGen's training-time arm was an exact structured likelihood, not a penalty loss, with no training-only arm and one global rule, so it is a weaker threat to direction B than REPORT.md said.
  - Szymanski & Bartel: random prototypes match generators only on the strict on-hull rate.

**C0 done (measured).**
- SGAT, trained with the authors' settings on 560 materials repair instances, finds **0 feasible** assignments on 240 held-out instances, judged by exact 0/1 scoring of every candidate LS-SGAT visits (median 6 broken hard clauses).
- On the fcc decoration instances it breaks 12 / 51 / 125 hard clauses at 32 / 108 / 256 sites; CP-SAT is feasible and near-optimal.
- Cause: hard clauses (one species per site, fixed composition) are only heavy weights for SGAT, which is the authors' stated limitation.
- Agent-reported: the authors' MaxSAT Evaluation 2026 entry, SGAT-NuWLS-c, uses SGAT only to guide a classical solver that handles feasibility.
- A first, mis-configured C0 run (hidden size 1, no normalisation) is kept as `results/c0/*_misconfigured_model1.json`.

**A1 done (measured).**
- Exact MaxSAT minimal-change repair of 532 repairable rule-breaking generated crystals gives a pooled median ΔE of +0.004 eV/atom after MACE relaxation: "symptom, not lever" by the pre-registered rule.
- Repair beats random re-decoration (p = 1e-5).
- It helps Wyckoff-first models (−0.025) and harms diffusion models (+0.022). Oxides and halides gain slightly.
- The CHGNet cross-check agrees (93% sign agreement).

**Research done.** 395 verified works in `refs/REFERENCES.md`. Nobody has used a t-norm loss or MaxSAT repair/decoding for crystal generation (keyword, citation-graph and Japanese searches).

**`REPORT.md` v2 is written**: ranked directions, corrections to v1, my opinion.

## Next steps

1. **Waiting for the user** to choose from `REPORT.md` section 5.
   - Rank 1: rate-matched, family-conditioned rule terms during generation (needs GPU training; ask first).
   - Rank 2: exact rule-aware decoding with generator log-probabilities (training-free).
2. Open checks:
   - rule base rates on an experimental subset of MP;
   - a DFT spot check of A1;
   - the molecular neurosymbolic search (safeguards stopped it twice).
3. Do not start training runs without asking. Ask before sharing the A1 WCNF instances (derived from unlicensed figshare data).
