# Can MOD-ECL and SGAT help materials generation? Report, 2026-12-23

Labels: **checked** = read in the paper or verified in an API record; **agent-reported** = a search agent's summary, with the identifier verified but the text not read by me; **measured** = our analysis; **open** = not known.
Details are in `notes/PAPERS.md`, `notes/PREREG.md` (M0, M0b, M0c), `notes/LOG.md` (M1) and `refs/REFERENCES.md` (257 verified works).

## Short answer

- **Yes, in a specific form.** The two papers fit materials generation the way they fit ROAD-R:
  - P1 (rule loss) trains the generator;
  - P2 (MaxSAT) repairs or decodes its output under rules.
- **The rules must be weighted, or conditioned on chemistry.** On real crystals they are not hard requirements (measured).
- **Generators break these rules much more often than real crystals do, and rule-breakers are less stable** (measured). So there is real room for improvement.
- **Nobody has used MOD-ECL or SGAT in materials or chemistry** (agent-reported, forward citations checked). But each part of every idea below exists somewhere. The closest work is **OxiGen** (arXiv:2610.08296, from the ROAD-R authors' group): an exact charge-neutrality layer for crystal generation.

## 1. What the two papers do (checked)

- **P1, MOD-ECL**:
  - Propositional clauses over a network's label probabilities become a loss: `L = L_task + lambda * mean T(violated clause)`.
  - Twelve t-norms. The t-norm is picked during training by an epsilon-greedy bandit; lambda grows each epoch after a warm-up.
  - On driving data, violations fall from about 40% to below 1%, for a cost of 3-6 mAP points.
  - The choice of t-norm matters a lot.
- **P2, SGAT**:
  - A graph-attention network over the variable-clause graph that acts as learned, parallel greedy local search for **weighted MaxSAT**. Unsupervised, with tiny models.
  - Best among continuous MaxSAT solvers on MaxSAT Evaluations 2020-2024, and useful as a starting point for strong solvers.
  - **Hard clauses are not supported yet**; the authors list partial MaxSAT as future work.
- **Together**: ROAD-R used both a constrained loss and a constrained output (a MaxSAT repair). P1 improves the first; P2 offers a learned, differentiable second.

## 2. Has someone already done this? (agent-reported, identifiers verified)

- **Direct reuse of MOD-ECL or SGAT**: none found. MOD-ECL has 2 citing works and SGAT 4; none is in chemistry or materials. The code repositories have no forks.
- **Close work in materials**:
  - **OxiGen** (2610.08296): a constraint layer on a MatterGen-style generator; 100% charge neutrality; S.U.N. 26.4% vs 24.5%. *It found that also enforcing the rule as a training loss gave no consistent gain over enforcing it at sampling.*
  - **Mastej et al.** (2607.17910): a chemical-validity reward for reinforcement learning. A binary validity reward saturates (0.83 to 0.94) while stability stays flat; a graded reward helps.
  - **PRIS** (2609.01209): data-derived plausibility laws for inorganic structures, held by 82-99% of experimental structures.
  - **GNT-CSP** (2604.23921): a GNN used as the solver for ion placement in crystal structure prediction.
  - **Huang et al.** (PRB 2016): cluster-expansion ground states as MaxSAT.
  - **Ichikawa et al.** (2609.10310): cluster-expansion optimisation up to 2048 atoms by simulated bifurcation.
  - **Deep Reasoning Networks** (Nature Machine Intelligence 2021): logic rules inside a network, for X-ray phase mapping.
- **Close work in molecules and graphs**: semantic-loss GANs, NSGGM (neural proposals plus Max-SMT), SensDiff (rule energies in diffusion), neurosymbolic diffusion.
- **Not found anywhere**:
  - a t-norm clause loss on a crystal generator;
  - a weighted partial MaxSAT decode or repair of generated crystals;
  - a GNN or differentiable MaxSAT solver for crystal decoration or ordering;
  - ILP or LFIT rule learning on inorganic crystals.
- **Gap in the search**: the systematic search of *molecular* neurosymbolic generation was stopped twice by Anthropic safeguards. Molecules are covered only by the broad prior-art search.

## 3. What we measured

- **M0: how often real crystals obey candidate rules (MP-20, 45,229 crystals).**

  | Rule | Share obeying it |
  |---|---|
  | No atoms closer than 0.5 Å | 100% |
  | Charge balance (SMACT) | 90.6% |
  | L1, no anion-anion bond (ionic crystals) | 96.1% |
  | L2, cation's nearest atom is an anion | 98.2% |
  | L3, anion's nearest atom is a cation | 96.7% |

  - **By anion family**: the local rules hold for 99.3% of oxides but only 88.6% of chalcogenides and 76% of pnictides (polyanions are real chemistry).
  - So rules are near-hard only *within* families. Across all chemistry they must be weighted.
- **M0b: generators vs real crystals** (7 models trained on MP-20, raw samples from Kazeev et al.'s figshare record).
  - Charge balance is broken 1.6-2.1x as often as in real crystals.
  - The local rules are broken 1.3-2.6x as often (DiffCSP, DiffCSP++, MatterGen, MiAD, WyFormer) and 7.5-8.5x (SymmCD, CrystalFormer).
  - The excess is **not** a composition-mix effect. Among oxides, real crystals break the local rules 0.8% of the time; DiffCSP and MatterGen 3.8%, DiffCSP++ 6.1%.
  - It survives CHGNet relaxation.
- **M0c: are rule-breakers less stable?** (relaxed samples, CHGNet E_hull)

  | Model | Metastable, obeys L1-L3 | Metastable, breaks L1-L3 |
  |---|---|---|
  | SymmCD | 55% | 26% |
  | CrystalFormer | 63% | 36% |
  | DiffCSP | 70% | 59% |
  | DiffCSP++ | 57% | 52% |

  - SymmCD and CrystalFormer gaps are highly significant; DiffCSP and DiffCSP++ are not significant at n of about 300.
  - This is correlation only. Whether *enforcing* the rules raises S.U.N. is **open**.
- **M1: when does exact MaxSAT get hard?** (frustrated fcc decoration at fixed composition)
  - CP-SAT proves the optimum for 32 sites in 1.3 s.
  - At 108 and 256 sites it gives no proof within 120 s.
  - RC2 already fails at 32 sites, so the choice of solver matters.
  - So at MP-20 sizes exact solvers suffice. A learned solver (SGAT) is relevant only for supercells of about 100 sites or more (ordering, cluster expansion), against strong baselines.

## 4. Candidate directions, ranked

| # | Direction | Uses | Prior art (verdict) | Feasibility | Case against |
|---|---|---|---|---|---|
| **A** | **Weighted requirements plus a MaxSAT repair step for generated crystals.** Family-conditioned rule set with weights from base rates (I1). Weighted partial MaxSAT decode of a generator's site probabilities, with hard composition and charge clauses (I3). Tested on the public samples, scored by CHGNet/DFT stability, not violations. | P1's requirement format; P2's constrained output (exact solver first) | Partly done: OxiGen (charge only), PRIS (rules, no repair), NextCrystal | **High**: no training; all data are local; weeks | Exact sampling-time layers may already capture the gain. The repair might only move positions, not raise stability. |
| **B** | **MOD-ECL-style rule loss on a generator** for the soft local rules OxiGen does not cover. Bandit reward = gap to the real-data violation rate, not the drop in t-norm loss (the MOD-ECL code's reward favours easy-to-shrink t-norms). Success = S.U.N., not violations. | P1 directly | Partly done: Mastej (RL reward), de Lambilly (guidance at sampling); no t-norm loss found | Medium: needs retraining (GPU) | OxiGen found a training loss adds nothing over enforcement at sampling, for neutrality. Validity metrics saturate; stability is the bottleneck. |
| **C** | **SGAT with hard clauses on materials MaxSAT**: supercell ordering, cluster-expansion ground states, ion placement. A benchmark plus a method that advances P2 itself. | P2 directly | Partly done: Huang 2016, GNT-CSP, Ichikawa (simulated bifurcation), Liu 2611.15091 (hard-clause loss) | Medium: M1 shows where it is hard (100 sites or more) | Strong baselines (CP-SAT, annealing, simulated bifurcation) may win. It is far from "generation". |
| D | MAP decoding of the info-geom pairwise site model as weighted MaxSAT, with perturb-and-MAP sampling (Sugiyama + Inoue, CREST JPMJCR22D3) | P2 | Core step done (Huang 2016) | High, small | Mostly engineering; novelty thin |
| E | Learning family-conditional rules with ILP / LFIT | Inoue-group method | Partly: PRIS (LLM-found laws), SISSO | Medium | Hand-made rules (M0) may be enough |

**Recommendation.**
- Start with **A**, because it is fast, needs no training, and answers the open question from M0c with the data already on disk.
  1. Measure whether repairing rule-breaking samples (MaxSAT over decorations at fixed lattice, then CHGNet relaxation) raises the metastable share for DiffCSP, MatterGen and SymmCD.
  2. If it does, **B** (training-time loss vs sampling-time repair, the OxiGen question) is the paper.
  3. If it does not, these rules are a weak lever, and **C** (P2 as a solver for large ordering problems) is the better use of Inoue's methods.
- Collaboration: Inoue is a main co-researcher in Sugiyama's CREST project, JPMJCR22D3 "Machine Learning That Connects to Symbolic Reasoning" (agent-reported, from the project report). All of A-D sit inside that project's theme.

## 5. Strongest arguments against the whole direction

- **Rules are a weak proxy for stability.** FTCP is 100% composition-valid and 0% stable (agent-reported), and random charge-balanced prototypes match generators on stability (Szymanski & Bartel). M0c answers this only partly: the link is strong where violations are frequent and weak where they are rare.
- **Exact enforcement may dominate soft losses.** OxiGen's result (agent-reported) is the main threat to direction B.
- **Small cells make learned solvers unnecessary.** M1: exact solving takes seconds at MP-20 sizes.
- **Our rules are hand-made and simple.** L1-L3 are geometric proxies, and the SMACT versions differ (91-95% agreement with the dataset's own flags).

## 6. Proposed next step

Run "A1": a repair-and-measure test on existing samples. Pre-registration in `notes/PREREG.md` first. It needs CPU, and perhaps 1-2 `gputest` jobs for CHGNet; no training runs.
