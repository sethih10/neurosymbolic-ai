# Candidate directions (draft, before the per-idea prior-art check)

This is my draft, written on 2026-12-23 from the papers, M0 and the verified references. Each idea gets a prior-art check before it goes into the report.

- **I1. A requirements benchmark for crystal generators (the materials ROAD-R).**
  - Rules over crystals: charge balance, the local ionic rules L1-L3, Wyckoff and multiplicity consistency, and other rules from PRIS and the literature.
  - Each rule gets a weight or condition set by its measured base rate in real data (M0). Example: "oxides: no O-O bond" is hard; "pnictides: no anion-anion bond" is soft.
  - Reported per generator: the violation rate and the *false-alarm rate on real crystals*.
  - Uses P1's metric (share of outputs breaking at least one requirement) and its requirement format (clauses, WCNF).

- **I2. A MOD-ECL-style rule loss on a crystal generator, for soft local rules.**
  - Add t-norm clause penalties on the discrete outputs (element per site, Wyckoff letter) of DiffCSP, MatterGen or a Wyckoff autoregressive model. Charge neutrality is left out, since OxiGen already enforces it exactly.
  - The rules are the family-conditioned ones from I1.
  - Adaptive t-norm choice by bandit, with the reward changed to "crisp violation gap to the rate in real data" instead of "drop in t-norm loss". The latter is biased towards t-norms that are easy to shrink.
  - Lambda schedule over training, and possibly over diffusion time.
  - Success means a better S.U.N. rate, not only fewer violations.

- **I3. Constrained output: a weighted partial MaxSAT repair or decode step after generation.**
  - Hard clauses: composition counts, multiplicities, charge balance (cardinality or pseudo-Boolean encoding).
  - Soft clauses: the generator's per-site probabilities as unit clauses, plus the weighted rules from I1.
  - An exact solver (RC2) is enough at MP-20 sizes; SGAT is the drop-in for large cells.
  - This is ROAD-R's constrained output, carried over to crystals.

- **I4. SGAT with hard clauses, on materials MaxSAT instances.**
  - P2's stated future work (partial MaxSAT), tested on a new problem family:
    - cluster-expansion ground states (Huang 2016 encoding);
    - ion placement on a grid (Gusev IPCSP);
    - decoration of large supercells.
  - Baselines: GNT-CSP (a GNN solver with a Sinkhorn feasibility layer), Ising-machine crystal structure prediction (CRYSIM), simulated annealing and tabu search, and exact solvers.
  - Deliverable: a benchmark plus a method that advances P2 itself.

- **I5. MAP decoding of pairwise site models as weighted MaxSAT (link to info-geom).**
  - The user's pairwise Potts model on Wyckoff sites is a weighted MaxSAT instance.
  - The most likely decoration under hard composition constraints is a partial-MaxSAT solve, by RC2 or SGAT. Perturb-and-MAP gives samples.
  - Rule weights could be learned as Potts parameters, which is the Markov-logic view.
  - This joins Sugiyama's log-linear many-body models and Inoue's MaxSAT; both are in CREST JPMJCR22D3.

- **I6. Learning family-conditional crystal-chemistry rules from data.**
  - Use ILP, LFIT-style learning (an Inoue-group method) or association rules to learn clause rules with conditions, such as "if the anion family is oxide then no anion-anion bond".
  - Score the rules by support and confidence on MP or ICSD (M0 is a hand-made first version).
  - The learned rules then feed I1, I2 and I3.
