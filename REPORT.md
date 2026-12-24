# Can MOD-ECL and SGAT help materials generation? Report v2, 2026-12-23

> **Round 2 (2026-12-24)** looked for applications that fit the methods: see `notes/APPLICATIONS.md`. Best lead: design specifications written as logic. SGAT without hard clauses, and rule losses with exact rules, were also tested and did not help.

**Labels.**
- **measured**: our analysis;
- **checked**: read in the source, or verified in an API record;
- **agent-reported**: a research agent read the source; the identifier is verified, the text not by me;
- **open**: not known.

**Sources.** Details are in `notes/PREREG.md` (M0-M0d, A1, C0, with predictions and deviations), `notes/PAPERS.md`, `notes/LOG.md` and `refs/REFERENCES.md` (395 verified works). v1 of this report is commit 812941b.

## Short answer

1. **Nobody has used these ideas for crystal generation.** I checked by keyword search, by the citation graphs of 26 seed papers (about 2,200 citing works) and by Japanese sources (J-STAGE, KAKEN, CiNii, JST reports) (agent-reported).
   - MOD-ECL has 2-3 citing works and SGAT 4-6; none is in materials.
   - Nobody trains a crystal generator with a t-norm rule loss.
   - Nobody repairs or decodes generated crystals with MaxSAT.
   - Each building block does exist separately (section 3).
2. **The signal is real.** Generated crystals that break simple ionic rules are much less often stable *by DFT* (measured, about 10,000 MatterGen and MiAD samples):

   | | Obey the rules | Break them |
   |---|---|---|
   | MatterGen, ionic crystals | 50% metastable | 24% |
   | MiAD, ionic crystals | 80% | 52% |
   | MatterGen, oxides only | 43% | 9% |

3. **The two methods do not work "as is".**
   - **SGAT (P2) fails on materials problems** (measured, C0). Trained with the authors' settings on our instances, it finds no feasible solution on 240 held-out repair problems or 3 decoration problems: one species per site and a fixed composition are hard constraints, which SGAT does not support. Exact solvers (RC2, CP-SAT) solve the repair problems in milliseconds.
   - **Repairing finished crystals with rules does not help on average** (measured, A1). Re-decorating 532 rule-breaking generated crystals with an exact MaxSAT repair gives a pooled median energy change of +0.004 eV/atom after relaxation. It *helps* Wyckoff-first generators (SymmCD, CrystalFormer: −0.025) and *harms* diffusion models (DiffCSP, MatterGen: +0.022). A second potential (CHGNet) agrees.
4. **My view.** The useful transfer is P1's *idea*, rules during training or sampling, but not its machinery:
   - rule targets should match the rate in real data per chemical family, not zero violations;
   - rules should act during generation, not on the final crystal;
   - they should be aimed at generators that break them far more often than real crystals do.

   P2 is useful for materials only with exact solvers, or after SGAT gains hard constraints (which its authors now plan). Section 5 has the ranked plan.

## 1. What we tried and what happened

| Test | What | Result | Verdict vs prediction |
|---|---|---|---|
| **M0** | How often do 45,229 real MP-20 crystals obey charge balance and three local ionic rules? | 90.6%; 96-98%. Near-hard only for oxides (99.3%) and halides | Rules are soft overall |
| **M0b** | Do 7 generators break them more often? | 1.6-2.1x (charge), 1.3-8.5x (local); also within families and after relaxation | Room for improvement in every model |
| **M0c** | CHGNet E_hull of rule-breakers (4 models) | Strong gap for SymmCD and CrystalFormer; weak for DiffCSP | Held (3 of 4) |
| **M0d** | **DFT** E_hull, MatterGen and MiAD, about 10,000 each | Gap of 27-28 points, p = 1e-27 | Held |
| **A1** | Exact MaxSAT repair of 800 rule-breakers (fixed lattice, positions and composition), then MACE relaxation; controls: random re-decoration of the same size, lowest-Ewald decoration | Fully repairable 32.5%. Pooled median ΔE +0.004 eV/atom (repair is a symptom, not a lever). Repair beats random by 0.008 (p = 1e-5). Ewald no better | Mostly failed (my predictions were too optimistic) |
| **C0** | The authors' SGAT, trained on 560 of our instances and tested on 240, plus fcc ordering at 32-256 sites | 0 feasible of 240 (exact scoring of every candidate); 12-125 broken composition clauses on fcc | (a) failed, (b) held |
| **M1** | When does exact solving get hard? (fcc ordering) | CP-SAT optimal at 32 sites in 1.3 s; no proof at 108 or 256 sites in 120 s | — |

**Lessons from A1**:
- Most rule violations cannot be fixed by swapping atoms on a fixed skeleton; the geometry itself is wrong.
- Where swapping helps, it is in generators that break rules about 8x more often than real crystals, and in near-hard families.
- The minimal-change repair raises the Ewald energy more often than it lowers it, so the rules and electrostatics disagree.

## 2. Corrections to v1 (found by full-text reading, checked against the sources by agents)

- **OxiGen is a weaker argument against training-time rules than v1 said.** Its "training-time" arm is an exact structured likelihood, not a penalty loss. There is no training-only arm, and only one global rule (charge). It says nothing about t-norm losses or local rules.
- **Szymanski & Bartel.** Random charge-balanced prototypes match generators only on the strict on-hull rate (1.4% vs 1.8-3.0%). Within 100 meV/atom they are clearly worse.
- **Liu et al. 2611.15091** is a single big-M loss, not "hard clauses first", and does not guarantee feasibility.
- **M1's threshold depends on symmetry and interaction density, not raw size.** With symmetry imposed, Gurobi proves optima up to 124 unique positions (Gusev et al.).
- **SGAT appendices** C, E and F are in the proceedings PDF (my note said they were not).
- **My first C0 run did not use the paper's model** (hidden size 1, no normalisation). The rerun with the authors' settings is the one reported above.
- **MOD-ECL (agent-reported, reader-inferred).** Its regret bound cannot hold as stated (forced exploration makes selections grow linearly), and its bandit reward is confounded by training progress.

## 3. Has it been done? Closest work (checked identifiers; content agent-reported)

| Idea | Closest work | What is still missing |
|---|---|---|
| Rules as a training loss on crystal generators (P1) | None with t-norm or semantic losses. Rules enter generators through construction (Wyckoff tokens), sampling (OxiGen's charge layer 2610.08296, guidance, filters) or RL rewards (Mastej 2607.17910, ANCHOR, CrystalReasoner) | A soft, rate-matched rule term during training |
| MaxSAT or solver repair / decoding of generated crystals (P2 role) | ALM 2606.21395 (Hungarian assignment to fix composition only); IILS 2611.39316 (re-decoration from the generator's own states); NextCrystal 2602.17176 (beam search for Wyckoff assignments) | Rule-aware exact decoding with the generator's probabilities |
| Learned MaxSAT solvers for materials | GNT-CSP 2604.23921 (GNN with Sinkhorn feasibility); Ichikawa 2609.10310 (simulated bifurcation, 2,048 atoms); Huang 2016 (exact MaxSAT for cluster expansions) | A learned solver that respects hard constraints |
| The authors' own next steps | SGAT-NuWLS-c in MaxSAT Evaluation 2026 (Zenodo 10.5281/zenodo.21358014: SGAT guides a classical solver that handles hard clauses); Moriyama's JSPS project KAKEN 26KJ1228 (hard constraints, learning constraints from data); NDProp (IJCAI 2026) | No materials application |
| Theory of where to put soft rules | Wang et al. 2307.03886; Nishino et al. ICML 2024 (Nishino is a co-researcher in Sugiyama's CREST project with Inoue); posterior regularisation (Ganchev 2010) | Not applied to crystals |

**Counter-evidence to keep in mind** (agent-reported):
- **ANCHOR.** RL with a charge-neutrality gate raised validity from 47% to 97% but not stability; uniqueness fell from 99% to 41% (memorisation).
- **Composition, not decoration, is the main lever** (ANCHOR: structure model at fixed composition moves S.U.N. by 1 point or less; compositions move it by 32-36 points).
- **Rules used as optimisation targets get gamed**: all-metal drift, low-density "gas" structures.
- **MACE misranks orderings** about 12 meV/atom apart (FP-DeErr). Our A1 conclusion survived a CHGNet check, but DFT was not run.

## 4. What I think

- **The papers' methods do not transfer as they are; their ideas do, in a changed form.**
  1. **MOD-ECL's machinery is built for hard rules, and ours are soft.** Its t-norm loss, bandit and ever-growing lambda assume the rules always hold in the data. Ours hold 76-99%, depending on chemical family. The literature found (Wang 2023; posterior and expectation constraints) says the principled version is a **rate-matched target per family**. Push the generator's violation rate towards the data's rate, for example by dual ascent on the gap, which stops pushing once matched. That replaces both the bandit and the lambda schedule.
  2. **Repair after generation is the weakest place for rules.**
     - A1 shows this for minimal-change repair.
     - Agent-reported: neurosymbolic diffusion work shows end-only projection is worse than projection during sampling.
     - In-the-loop use (rule terms on the predicted clean crystal during sampling or training) is untested for crystals.
  3. **SGAT needs hard constraints before it can help materials.**
     - Every materials decoration problem has them.
     - At MP-20 sizes, exact solvers are instant anyway.
     - The authors are working on hard constraints (KAKEN 26KJ1228; the SGAT-NuWLS-c hybrid). That is a collaboration opening: we can supply materials MaxSAT benchmarks that their method must eventually solve.
- **Where the signal is strongest:**
  - Wyckoff-first generators: about 30% of their ionic outputs break the rules, about 8x the data rate. Rule-breakers are about half as often stable, and repair helped there.
  - Oxide and halide families, where the rules are near-hard.
- **Simplest working use today** (measured, derived from M0d): drop rule-breakers as a filter. For MatterGen this raises the DFT-metastable share of ionic outputs from 46.5% to 50.4%, losing 7.4% of the metastable ones; for MiAD from 77.9% to 80.2%. It is useful, but modest.

## 5. Ranked directions (revised)

| Rank | Direction | Uses | Why | First test | Risk |
|---|---|---|---|---|---|
| 1 | **Rate-matched, family-conditioned rule terms during generation**: dual ascent per anion family; rule terms on the predicted clean crystal; weight rising as noise falls | P1's idea (replaces t-norm bandit and lambda schedule) | Rules strongly predict DFT instability (M0d); nobody has done it; theory favours rate-matching for soft rules | Fine-tune a released Wyckoff-first generator (CrystalFormer is Apache-2.0; SymmCD is MIT). Measure per-family S.U.N., uniqueness, novelty and MP-20 overlap | Gains may be small (ANCHOR, GEODE); memorisation; **needs GPU training: your call** |
| 2 | **Exact rule-aware decoding in symmetry-aware generators**: replace NextCrystal's beam search, or the final species decode, with weighted partial MaxSAT using the generator's log-probabilities as soft clauses and composition, multiplicity and charge as hard | P2's role (constrained output), exact solver | Truly hard constraints; training-free; tests the likelihood-weighted repair that A1 could not | Run a released model's sampler, swap the decoder, compare S.U.N. | Needs per-site probabilities from the generator code |
| 3 | **Rule filter or ranker** with calibrated per-family weights | Both, lightweight | Works now (+2 to +4 points of metastable share) | Report as a baseline in any paper | Small effect |
| 4 | **Materials MaxSAT benchmark plus SGAT with hard constraints**, with Inoue's group | P2 | Our C0 shows exactly what is missing; the authors already plan it | Share fcc and cluster-expansion instances; GNT-CSP and Huang codes are public | The A1 instances derive from unlicensed figshare data: ask the depositors first |
| — | Post-hoc minimal-change MaxSAT repair | P2 | **Dropped**: no gain on average (A1) | — | — |

## 6. Limitations of this work

- **Search.** The search on molecular neurosymbolic generation was stopped twice by Anthropic safeguards, so molecules are covered only through the broad and citation-graph searches.
- **Rule base rates.** M0 uses MP-20, which mixes experimental and computed entries. Base rates should be redone on an experimental subset.
- **Stability.** A1 stability is measured with MLIPs (MACE, CHGNet), not DFT. M0d uses the depositors' DFT.
- **A1 scope.** A1 used only minimal-change repair (the public samples carry no per-site probabilities) and repaired only finished crystals.
- **Data licence.** The figshare record (Kazeev et al.) has an empty licence field, so the generated structures and derived instances stay local.
