# The two NeurIPS 2025 papers: what they actually do

Read in full (main text) from the PDFs in `papers/` on 2026-12-23. Page numbers refer to those PDFs.
Labels: **checked** = read in the paper; **agent-reported** = from a search agent, not yet read by me; **open** = not known.

Both papers come from Katsumi Inoue's group at NII (Tokyo); Sota Moriyama (SOKENDAI/NII) is on both.

---

## P1. T-norm selection with logical constraints (symbolic knowledge -> better learning)

Eiter, Higuera Ruiz (TU Wien), Inoue, Moriyama (NII). *T-norm Selection for Object Detection in Autonomous Driving with Logical Constraints.* NeurIPS 2025. DOI 10.52202/085713-2907. Code: github.com/pudumagico/MOD-ECL (p. 1). Framework name: **MOD-ECL**.

What it does (all **checked**):
- **Task** (p. 3): multi-label object detection for driving scenes (YOLOv8n / YOLO11n made multi-label, "MODYOLO", p. 5). Each box has labels (agent, location, action).
- **Knowledge** (p. 3): 243 (ROAD-R) and 251 (ROAD-Waymo-R) *requirements*, each a propositional clause, e.g. `not VehicleLane or not ParkingLot`. Requirements are true for every ground-truth label set by construction.
- **Constrained loss** (Eq. 1-2, p. 4): `L = L_task + lambda * L_cl`, with `L_cl = mean over boxes j and clauses i of T(c_i[1 - b_j])`: the t-norm of the *negated* literals, i.e. the fuzzy degree to which the clause is false for box j. Only boxes with at least one label above 0.5 are scored (p. 6). This is "semantic-based regularisation" on the single most likely world, chosen because semantic loss (model counting) does not scale (p. 3).
- **Twelve t-norms** (Table 2, p. 6): product, Gödel (min), Łukasiewicz, drastic, Hamacher product, nilpotent minimum, and the parameterised Schweizer-Sklar, Hamacher, Frank, Yager, Sugeno-Weber and Aczél-Alsina families.
- **Adaptive t-norm selection** (Alg. 1, p. 7): an epsilon-greedy multi-armed bandit. With probability beta, try a random t-norm; otherwise use the best-scored one. Score = exponentially discounted (delta) *normalised drop in constraint loss*. Regret bound `E[N_T] <= log n / (beta * Delta_T^2)` under stationarity (Theorem 1).
- **Lambda scheduler** (Eq. 3, p. 7): keep lambda_0 for t_w warm-up epochs, then multiply by gamma >= 1 every epoch. Learn the task first, then enforce the rules.
- **Metrics** (p. 8): f-mAP@0.5, and MPBV = share of boxes that violate at least one requirement.
- **Results** (Tables 3-4, pp. 8-9):
  - Without the rule loss, about 40% (ROAD-R) and 46-48% (ROAD-Waymo-R) of boxes break at least one rule.
  - The t-norm matters a lot. On ROAD-R with YOLOv8n: product gives 61.0 mAP with 35.7% violations; Łukasiewicz gives 59.6 mAP with 66.4% violations; Yager (p = 2) gives 53.0 mAP with 29.5% violations.
  - Scheduler: on ROAD-R, gamma 1.5-2.0 brings violations down to 0.005-0.7% for a cost of about 3-6 mAP points.
  - On ROAD-Waymo-R a large gamma backfires: gamma = 2 gives 45% violations with YOLOv8n.
  - Adaptive selection always lowers violations compared with no rule loss, but usually costs some accuracy (Table 4a).
- **Stated limits** (p. 10): one domain only; better bandit scores and other lambda schedules are left for future work. Other domains "remain to be explored".
- **Weak points found by a reading agent** (agent-reported, 2026-12-23; not yet checked by me):
  - Theorem 1's bound cannot hold as stated: forced exploration with probability beta gives E[N_T] >= beta*n/K, which grows linearly in n.
  - The rewards are not stationary: losses fall during training.
  - In the code, an arm's reward compares its loss with its *own last use*, possibly many batches earlier, so it mostly credits general training progress.
  - Loss scales differ between t-norms, so relative drops favour some t-norms.
  - The code's MaxSAT repair weights are p and 1-p, not log-odds, so the repair is not a most-likely-assignment decode.

What transfers to materials, and what does not (my reading, **open** until tested):
- It needs a network whose outputs are **probabilities of discrete statements**. In materials generators these are, for example, the element on each site, the Wyckoff letter, or "atoms i and j are close".
- The rules must be **(nearly) always true in the data**, or the rule loss fights the data. Many chemistry rules are not (see `results/m0/` and LITERATURE.md).
- The rules are **local clauses**: there is no counting or arithmetic. Charge neutrality and composition counts are sums, so they need either a cardinality encoding or a separate penalty.

---

## P2. Graph attention for differentiable MaxSAT (learning -> better symbolic solving)

Moriyama (SOKENDAI), Inoue (NII). *Graph-Based Attention for Differentiable MaxSAT Solving.* NeurIPS 2025. DOI 10.52202/085713-4598. Code: github.com/sotam2369/SGAT-MS (p. 1). Model name: **SGAT**.

What it does (all **checked**):
- **Problem** (p. 3): weighted MaxSAT on CNF formulas, i.e. maximise the total weight of satisfied clauses. It is an *incomplete* solver: it finds good assignments fast but proves nothing optimal.
- **Graph** (p. 4): a bipartite variable-clause graph. Edge features encode polarity, clause length (1/|N+|, 1/|N-|) and normalised clause weight.
- **T-norm layer** (p. 5): clause value `v(C) = 1 - T(negated literal values)`, a fuzzy OR, with the Gödel, product or Łukasiewicz t-norm. Loss = `sum_k w_k (1 - v(C_k))^2 / sum_k w_k`. It is **unsupervised**: no solved instances are needed.
- **SGAT layer** (pp. 5-6): each unsatisfied clause asks each of its variables to move by (1 - v(C)) towards satisfying it. Attention decides which requests each variable follows. Outputs stay in [0, 1] without activation functions; heads are averaged; a sigmoid "normalisation" layer spreads the values. One block is about one step of greedy, parallel local search, and the attention is the learned heuristic.
- **Theory** (p. 6): a 1/2-approximation for unweighted Max-EkSAT with a fixed architecture (proof in Appendix E, p. 27 of this PDF).
- **LS-GNN solver** (Alg. 1, p. 7): start from random values and keep training the network on *this* instance to lower the loss. Keep the best assignment seen; when progress stops, re-randomise a random subset of variables.
- **Results**:
  - SGAT learns from real MaxSAT Evaluation instances, where NeuroSAT and GGNN fail (Fig. 4, p. 8).
  - The t-norm layer is what makes training stable. Gödel and product beat Łukasiewicz, whose gradients vanish (Fig. 5, p. 9).
  - LS-SGAT beats the other continuous solvers (Mixing method, MIXSAT, FourierSAT) on MaxSAT Evaluations 2020-2024. Its average incomplete score is +0.055 (unweighted) and +0.09 (weighted) above the second best (Table 1, p. 10).
  - SGAT outputs used as *starting assignments* help state-of-the-art incomplete solvers (p. 10; Appendix C, p. 23).
- **Stated limits** (p. 10): no hard clauses yet (partial MaxSAT), which is "known to be difficult for Neural Networks"; no optimality guarantee. Appendix F (p. 28) adds: hard clauses are an 'open challenge, particularly due to the soft nature of our t-norm-based loss formulation'; performance depends on training-set diversity; the theory covers only unweighted, non-partial MaxSAT. (Corrected 2026-12-23: an earlier version of this note wrongly said Appendices C, E and F were not in the PDF.)
- **Stated future work** (p. 10): partial MaxSAT; using SGAT in place of the MaxSAT solver inside neurosymbolic systems such as ROAD-R, so the whole system can be trained end to end.

What transfers to materials (my reading, **open** until tested):
- Many materials sub-problems are weighted MaxSAT or pseudo-Boolean problems. Examples: which element goes on which site (decoration or ordering) with pair energies, Wyckoff-position choice, and oxidation-state assignment. These almost always come with **hard** constraints (composition counts, one species per site, charge neutrality), which is exactly the partial-MaxSAT case SGAT does not handle yet.
- For small cells (MP-20 has at most 20 atoms) exact solvers are instant, so a learned solver only pays off for **large** problems (supercells with thousands of sites, high-throughput screening) or where **differentiability** is needed (training through the solver).

---

## How the two papers fit together

- Both build on ROAD-R (Giunchiglia et al., Machine Learning 2023), cited as [12] in P1 and [9] in P2.
- P1, p. 3, says ROAD-R proposed a constrained loss, a "constrained output" step, or both (**checked**). P2, p. 10, calls ROAD-R a system "where MaxSAT solvers are used" (**checked**).
- So P1 improves the *training* half (teach the network the rules) and P2 offers a learned, differentiable replacement for the *correction* half (repair the output with a solver).
- For materials generation the same two-part pattern applies: a rule loss while training the generator, and a solver that decodes or repairs the generated structure under hard rules.
