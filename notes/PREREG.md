# Pre-registration

Written before the analysis is run. Changes after seeing data go in a "Deviations" list at the end of each entry, never by editing the text above it.

---

## M0. How hard are candidate chemistry rules on real crystals? (written 2026-12-23, before running)

**Why.** MOD-ECL (P1) and a MaxSAT decoder (P2) treat rules as *requirements*: things that are true for every real example. Before proposing either for crystal generation, we need to know which crystal-chemistry rules real crystals actually obey.
- A rule that real crystals break often can only be a weighted preference, not a requirement.
- The same audit, applied later to generated crystals, shows whether generators break the rules *more* than the data do. That is the headroom a rule loss could remove.

**Data.** MP-20 as stored in `info-geom/data/mp_20/{train,val,test}.csv` (45,229 crystals, CIFs in P1), read only. Structures are parsed with pymatgen.

**Classes** (by composition):
- *single element*;
- *all-metal* (every element in `smact.metals`; CDVAE counts these as valid automatically);
- *ionic*: at least one charge-neutral, Pauling-ordered oxidation-state assignment exists, and every element has the same sign in all such assignments;
- *ambiguous sign*: charge-balanced, but some element is positive in one assignment and negative in another;
- *not balanced*: no such assignment exists.

**Rules.**
- **R0, structural**: every pair of atoms is more than 0.5 Å apart (the CDVAE structural-validity rule).
- **R1, charge balance (SMACT)**: exactly the CDVAE / DiffCSP `smact_validity` logic.
  - Inputs: the reduced composition and the `smact14` oxidation-state list; neutral ratio with threshold = max count; Pauling electronegativity test.
  - Single-element and all-metal compositions count as valid.
  - Also reported with smact 4.0's default ICSD-2024 list, as a sensitivity check.
- **Local rules**, on *ionic* crystals only, with cation/anion given by the sign of the oxidation state:
  - **L1, no anion-anion bond**: no anion pair closer than 1.25 x (sum of Cordero covalent radii). This catches O-O in peroxides, S-S in disulfides, N-N in azides and so on.
  - **L2, cation's nearest neighbour is an anion**: for every cation site, the closest atom is an anion. Ties within 0.001 Å count as satisfied.
  - **L3, anion's nearest neighbour is a cation**: the same test for every anion site.
- **All-local**: L1, L2 and L3 all hold.

**Outputs.**
- For each rule: the share of applicable crystals that satisfy it (count, share, Wilson 95% interval), per class and per split.
- The element pairs most often behind L1 violations, and the top cation-cation pairs behind L2 violations.
- Run time.
- Saved to `results/m0/`.

**Decision rule (fixed now).**
- *Near-hard*: at least 99.0% of applicable real crystals satisfy the rule. Usable as a requirement (P1-style loss, or a hard clause for a solver).
- *Borderline*: 97.0-99.0%.
- *Soft*: below 97.0%. Usable only as a weighted preference, e.g. with weight from the log-odds of the base rate, or as a guidance term.

**My predictions (before running).**
- R0 satisfied by at least 99.9% (the data are relaxed DFT structures).
- Class shares: all-metal 25-40%; ionic 45-65%; not balanced 3-12%; ambiguous sign 1-8%.
- R1 (`smact14`) satisfied by 85-93% of all crystals, so **soft** overall. It will be clearly stricter with the ICSD-2024 list (lower by at least 3 points).
- L1 satisfied by 94-98.5% of ionic crystals (peroxides, polychalcogenides and pnictide dimers break it): **soft or borderline**.
- L2 satisfied by 90-98%: **soft** (metal-metal bonding in reduced compounds).
- L3 satisfied by 94-99%: **soft or borderline**.
- So **no** candidate chemistry rule except R0 will be near-hard on all of MP-20. The practical consequence would be that the rules must be weighted (Markov-logic style), or applied only to a well-defined subset, not used as ROAD-R-style hard requirements.

**M0b (only if a public set of generated MP-20 crystals of 50 MB or less is found).** Run the identical audit on the generated set.
- Prediction: generated crystals break L1-L3 at least 1.5x as often as real crystals, and R1 slightly more often (by 2-8 points).
- If, for every rule, the generated violation rate is at most 1.2x the real rate, I will conclude that for that model these rules leave **little headroom** for a rule loss.

**Deviations** (filled in after running):
1. *After a 300-crystal smoke test, before the full run* (2026-12-23):
   - **Problem.** The `smact14` list lets transition metals take negative oxidation states. So intermetallics such as CeSi2Ir3 (Ir as anion), PrBPt2 (Pt) and Zr4NiP (Ni) were classed "ionic". The local rules L1-L3 are not meant for those.
   - **Change.** I added a *strict* ionic class: signs from the ICSD-2024 list (`oxidation_states_icsd24`), and every negative element must be one of N, P, As, O, S, Se, Te, F, Cl, Br, I, H. B, C and Si are left out because borides, carbides and silicides normally have B-B, C-C and Si-Si bonds.
   - **Both definitions are reported**: "as pre-registered" (`smact14` signs) and "strict". R1 is unchanged (`smact14`, CDVAE logic).
   - The smoke test also showed that L1 flags real dimers as intended: S2 in NaS, Te2 in FeTe2, N2 in OsN2, C2 in Ce4UC10.

**Outcome** (run 2026-12-23; `results/m0/summary.json`, `results/m0/fig_m0.png`; 45,229 of 45,229 parsed; 52 s on 4 login-node cores):

| Rule | Share of real crystals that obey it (95% interval) | Prediction | Held? |
|---|---|---|---|
| R0, structural | 100.00% (0 of 45,229 break it) | at least 99.9% | yes |
| R1, SMACT `smact14`, all crystals | 90.57% (90.30-90.84): soft | 85-93%, soft | yes |
| R1, ICSD-2024 list | 92.16% (91.90-92.40) | at least 3 points *below* `smact14` | **no**: 1.6 points *above* |
| R1, compositions with a non-metal | 85.38% (84.97-85.78) | (none) | |
| L1, pre-registered ionic class | 89.79% (89.36-90.21) | 94-98.5% | **no**: lower |
| L1, strict ionic class | 96.07% (95.78-96.34): soft | 94-98.5% | yes |
| L2, pre-registered / strict | 96.13% / 98.22%: soft / borderline | 90-98% | yes / just above |
| L3, pre-registered / strict | 93.22% / 96.67%: soft / soft | 94-99% | **no** (pre-registered, just below) / yes |
| All three local rules, strict | 94.01% (93.66-94.35): soft | (none) | |

- **Class shares**: all-metal 34.7% (predicted 25-40%; held). Ionic 43.7% (predicted 45-65%; missed). Not balanced 9.4% (predicted 3-12%; held). Ambiguous sign 11.4% (predicted 1-8%; missed).
- **Main prediction held**: no chemistry rule except R0 is near-hard on MP-20 as a whole, under either definition. The results agree across train, val and test (within 0.6 points).
- **Who breaks L1** (strict class), as counts of crystals per element pair: As-As 161, Te-Te 149, P-P 146, Se-Se 104, S-S 91, N-N 33, O-O 26. These are polyanions (Zintl-type pnictides, polychalcogenides, peroxides): real chemistry, not noise.
- **Exploratory, not pre-registered** (`experiments/m0_subsets.py`, `results/m0/subsets_by_anion_family.json`). The strict local rules are near-hard for some anion families and soft for others:

  | Anion family (n) | L1-L3 all hold | Verdict |
  |---|---|---|
  | oxides only (7,039) | 99.33% (each rule 99.6-99.7%) | near-hard |
  | oxide + halide (1,114) | 99.19% | near-hard |
  | halides only (4,209) | 97.84% (L2 98.67%) | borderline |
  | chalcogenides (4,062) | 88.60% | soft |
  | pnictides (1,730) | 75.95% | soft |

- **What this means for P1/P2.** ROAD-R-style hard requirements carry over only to chemically defined subsets, for example "oxides: no O-O bond". Across all chemistry the rules have to be weighted: weighted MaxSAT or Markov-logic style, with weights estimated from data, or conditional on the anion family.

**Deviations for M0b** (2026-12-23, during the run):
2. *Time limit per crystal.* Some generated compositions (many elements, large counts) make the CDVAE-style charge-balance enumeration run for minutes. One DiffCSP++ crystal ran for more than 10 minutes. I added a 20 s limit per crystal. Crystals that hit it count as "not parsed" and are reported as `n_timeout`. This applies to real and generated sets alike. MP-20 needed no limit (all 45,229 finished in 52 s), so M0 is unaffected.
3. *Source of generated sets.* The figshare record of Kazeev et al. (10.6084/m9.figshare.29145101.v6). It has raw (unrelaxed) samples from seven models trained on MP-20, each file at most 10 MB. The **reference set is the MP-20 test split from the same record**, run through the same code path, so that format and parsing are identical. Its licence field is empty, so the files are used locally only and not redistributed.
4. *Agreement check (added).* The figshare files carry their own `smact_validity` flag. Agreement with my R1 is reported.

**M0b outcome** (2026-12-23; `results/m0b/compare.json`, `results/m0b/fig_m0b.png`, `results/m0b/family_matched.json`):
- **Data**: raw (unrelaxed) samples from 7 models trained on MP-20 (1,000 to 10,000 each), against the MP-20 test split (9,046) from the same record and code path. No crystal hit the time limit.
- **R1 agreement**: my R1 agrees with the record's own `smact_validity` flag on 91-95% of crystals (95.0% on real test crystals). The two SMACT versions differ, so absolute R1 rates are only comparable within this table, not with published numbers.

Violation rates (generated vs real) and their ratio:

| Model | R1 charge balance | L1-L3 all hold (strict ionic) |
|---|---|---|
| DiffCSP | 16.8% vs 9.0% (x1.88) | 10.9% vs 5.7% (x1.91) |
| DiffCSP++ | 15.1% (x1.68) | 14.6% (x2.56) |
| MatterGen-MP20 | 16.7% (x1.87) | 13.2% (x2.31) |
| MiAD | 15.1% (x1.69) | 7.3% (x1.27) |
| SymmCD | 13.9% (x1.55) | 42.9% (x7.5) |
| CrystalFormer | 15.0% (x1.68) | 48.5% (x8.5) |
| WyFormer + DiffCSP++ | 18.6% (x2.08) | 14.2% (x2.51) |

- **Decision rule**: no model has every ratio at or below 1.2, so **every model leaves headroom** for a rule loss or a repair step.
- **Prediction "local rules broken at least 1.5x as often"**: held for 6 of 7 models on L1-L3. It failed for MiAD (x1.27; L1 x0.82 and L3 x0.90 are below 1).
- **Prediction "R1 worse by 2-8 points"**: held for 6 of 7 (+4.9 to +7.8 points). It failed for WyFormer + DiffCSP++ (+9.6).

**Exploratory (not pre-registered).**
- *Same anion family, generated vs real.* The excess violation is **not** caused by a different composition mix. L1-L3 violations among oxides only (real 0.8%, where the rules are near-hard in data):
  - DiffCSP 3.8%, MatterGen 3.8%, DiffCSP++ 6.1%;
  - MiAD 1.3%;
  - SymmCD 45.9%, CrystalFormer 51.9%.
  Standardised to the real family mix: real 5.4%, generators 6.5-48%.
- *After CHGNet relaxation* (the record's relaxed files: `*_CHGNet`, `MiAD_CHGNetfree`), L1-L3 violations are still well above real:

  | Model | All ionic | Oxides |
  |---|---|---|
  | SymmCD | 27.7% | 26.0% |
  | CrystalFormer | 29.0% | 26.9% |
  | DiffCSP++ | 15.9% | 6.6% |
  | DiffCSP | 17.8% | 9.0% |
  | MiAD | 7.6% | 1.5% |

  The DiffCSP and DiffCSP++ relaxed files are 1,000-crystal subsets, not the same crystals. Relaxation cannot change R1.
- **Caveats.**
  - Local rules depend on raw coordinates, and SymmCD and CrystalFormer are Wyckoff-first models whose raw positions may be meant only as a starting point.
  - The rules are proxies for chemistry, not for stability. Whether fixing them raises S.U.N. is **open**: the relaxed and DFT files in the same record could test it, by comparing E_hull for rule-breaking and rule-obeying samples.

---

## M0c. Are rule-breaking generated crystals less stable? (written 2026-12-23, before running)

**Why.** A rule loss or repair step is worth building only if breaking the rules goes with lower stability. FTCP, for example, is 100% composition-valid and 0% stable (agent-reported, MatterGen benchmark).

**Data.** The relaxed generated sets from the figshare record that carry `chgnet_e_above_hull_corrected` (CHGNet energy above the MP hull, eV/atom, as computed by Kazeev et al.). Rules are evaluated on the **relaxed** structures (`results/m0b/*_CHGNet*`).

**Test.** Within the strict ionic class of each model, compare crystals that obey all of L1-L3 with those that break at least one:
- the share with E_hull <= 0.1 eV/atom ("metastable"), with a two-proportion z-test;
- the median E_hull.

R1 (charge balance) is tested the same way, on all crystals.

**Predictions.**
- Rule-breakers have a **lower** metastable share, by at least 5 percentage points, in at least 3 of the models with at least 200 ionic crystals.
- R1 shows the same direction, with a smaller gap.

**Decision rule.**
- If the gap is under 5 points or goes the other way in most models, rules are a weak proxy for stability. In that case a rule loss is **not** justified as a route to better S.U.N., only as chemical plausibility.
- CHGNet E_hull is a model estimate, not DFT; the DFT subsets are too small (about 100) to settle it.

**M0c outcome** (2026-12-23; `results/m0b/m0c_rules_vs_stability.json`, `results/m0b/fig_m0c.png`). Metastable share (CHGNet E_hull at most 0.1 eV/atom), rule obeyed vs broken.

L1-L3 (ionic crystals; all four models have at least 200):

| Model | Obey | Break | Gap |
|---|---|---|---|
| SymmCD | 54.9% (n=2,333) | 26.1% (n=893) | +28.8 pts, p = 1e-48 |
| CrystalFormer | 63.5% | 36.2% | +27.3 pts, p = 7e-6 |
| DiffCSP | 69.8% | 58.9% | +10.8 pts, p = 0.12 |
| DiffCSP++ | 57.0% | 52.0% | +5.0 pts, p = 0.51 |

- Median E_hull, obey vs break:
  - SymmCD 0.085 vs 0.281;
  - CrystalFormer 0.034 vs 0.164;
  - DiffCSP 0.058 vs 0.076;
  - DiffCSP++ 0.080 vs 0.085.
- R1 gaps: DiffCSP +8.2 (p = 0.02), DiffCSP++ +3.2 (p = 0.47), SymmCD +8.5 (p = 6e-9), CrystalFormer +16.4 (p = 1e-4).
- **Prediction 1** (gap of at least 5 points in at least 3 models): **held**, 3 of 4. DiffCSP++ is at 4.98.
- **Prediction 2** (R1 gap smaller than the L1-L3 gap): **held** in all 4.
- **Reading.** Breaking the local rules goes with much lower stability where models break them often (Wyckoff-first models, about 30% of ionic outputs). Where violations are rare (DiffCSP, DiffCSP++, about 16%), the link is weak and not significant at n of about 300.
- **Caveats.**
  - The data are correlational. Rule-breakers may sit in chemistries that are harder anyway; this is not checked by family.
  - CHGNet E_hull is a model estimate.
  - This shows the rules *flag* unstable outputs. It does not show that *enforcing* them during training raises S.U.N.: that is **open**, and is the actual experiment to run.

---

## M0d. Rules vs DFT stability for MatterGen and MiAD (written 2026-12-23, before running)

**Why.** M0c used CHGNet E_hull with about 300 ionic crystals per diffusion model and found a weak, non-significant link for DiffCSP and DiffCSP++. The figshare record has **DFT** E_hull (MP-compatible PBE/PBE+U, corrected) for about 10,000 MatterGen and about 10,000 MiAD samples, which removes both weaknesses.

**Data.** `MatterGen_DFT10k` (9,798 rows) and `MiAD_DFT` (9,855 rows), with the DFT-relaxed structures in those files. Same rule audit (strict ionic class), same test as M0c: the share with `dft_e_above_hull_corrected` at most 0.1 eV/atom, obey vs break, plus median E_hull.

**Predictions.**
- L1-L3: rule-breakers have a lower metastable share for both models, with a gap of at least 5 points and p < 0.01.
- R1: same direction, with a smaller gap than L1-L3.

**Exploratory addition, written now.** The same gap within the oxide family only. This checks whether the link survives inside one family, which addresses the confound noted in M0c.

**Decision rule.** If the L1-L3 gap is under 5 points or not significant for both models, the rules are a weak stability signal for diffusion models, and A/B lose their main motivation for that model class.

---

## A1. Does a MaxSAT repair of rule-breaking generated crystals make them more stable? (written 2026-12-23, before running)

**Question.** Is breaking the local rules a *lever* (fixing it lowers the energy) or only a *symptom* of a bad structure? M0c is correlational; A1 intervenes.

**Population.**
- Strict-ionic crystals that break at least one of L1-L3, in the CHGNet-relaxed generated sets that have E_hull: DiffCSP, DiffCSP++, CrystalFormer, SymmCD and MatterGen-MP20 (`*_CHGNet`, figshare).
- At most 300 per model, drawn at random with seed 0; all of them where fewer exist.
- The rules are evaluated on those relaxed structures (as in M0c).

**Arms.** Every arm keeps the lattice, the positions and the composition. Only the species-to-site assignment changes.
1. **orig**: unchanged.
2. **maxsat**: weighted partial MaxSAT re-decoration.
   - Variables: x(site, species).
   - Hard clauses: exactly one species per site; species counts equal the original counts (cardinality encodings).
   - Soft clauses with weight N+1 (N = number of sites):
     - L1: for every site pair (including periodic images) closer than 1.25 x the sum of covalent radii for an anion pair (a, b), the clause (not x(i,a) or not x(j,b));
     - L2/L3: for every site i and each species s at i, "some site in i's nearest-neighbour shell (within 0.001 Å of its nearest distance, images included) has the opposite sign".
   - Soft unit clauses with weight 1: keep the original species. So the repair fixes as many rule clauses as possible, then changes as few sites as possible (ROAD-R's minimal-change repair).
   - Solver: RC2 with a 60 s limit; CP-SAT on the same clauses if RC2 times out.
   - The instances are saved as WCNF for C0.
3. **random**: a random re-decoration that changes the same number of sites as maxsat (seed fixed per crystal). This controls for "any re-decoration plus relaxation".
4. **ewald**: the re-decoration with the lowest Ewald energy.
   - Charges: formal oxidation states from pymatgen's most likely `oxi_state_guesses` for the composition.
   - Search: exhaustive when there are at most 200,000 distinct decorations, otherwise the best of 8 swap-annealing runs.
   - This is a physics baseline: is logic any better than electrostatics?

**Relaxation.**
- Every arm is relaxed with MACE-MPA-0 (medium; `data/mace/`, sha256 75428afe...) in float64.
- ASE FIRE with FrechetCellFilter (positions and cell), fmax 0.05 eV/Å, at most 500 steps.
- The same protocol is used for all arms, including orig (a re-relaxation of the CHGNet-relaxed structure).

**Outcomes.** The composition is unchanged, so the E_hull difference equals the energy difference per atom. Hence:
- *Primary*: paired ΔE_maxsat = E(maxsat) − E(orig), in eV/atom after relaxation, over **repairable** crystals (maxsat changed at least one site). The count of unrepairable crystals is reported separately.
- *Secondary*:
  - ΔE_maxsat − ΔE_random (paired);
  - ΔE_ewald and ΔE_maxsat − ΔE_ewald (paired);
  - the share with ΔE < −0.01 eV/atom;
  - L1-L3 satisfied after relaxation, maxsat arm;
  - an approximate metastable share: figshare CHGNet E_hull of orig + ΔE (it mixes potentials, so labelled approximate);
  - per-model results;
  - solver time.
- *Statistics*: medians with bootstrap 95% intervals (10,000 resamples, seed 0); Wilcoxon signed-rank tests.

**Decision rules.**
- **Repair is a lever**: pooled median ΔE_maxsat ≤ −0.010 eV/atom with the upper end of its 95% interval below 0, **and** maxsat beats random (paired median difference < 0, Wilcoxon p < 0.01).
- **Rules are a symptom only**: pooled median ΔE_maxsat > −0.005 eV/atom.
- **Physics beats logic**: the paired median of ΔE_ewald − ΔE_maxsat ≤ −0.010 eV/atom with p < 0.01.

**My predictions.**
- Repair is feasible (all rule clauses satisfied at fixed composition) for at least 70% of rule-breakers.
- Pooled median ΔE_maxsat ≤ −0.010 eV/atom: clearly negative for SymmCD and CrystalFormer (−0.02 to −0.10); near zero (between −0.01 and 0) for DiffCSP, DiffCSP++ and MatterGen.
- Random re-decoration raises the energy: median ΔE_random ≥ +0.02 eV/atom.
- Ewald does at least as well as maxsat (median ΔE_ewald ≤ median ΔE_maxsat), and better by at least 0.01 eV/atom for at least half of the models.
- At least 80% of maxsat-repaired crystals still satisfy L1-L3 after relaxation.

---

## C0. Can SGAT itself solve these materials MaxSAT instances? (exploratory, written 2026-12-23, before running)

**What.** Run the authors' SGAT local-search solver (github.com/sotam2369/SGAT-MS, Apache-2.0) on:
- (a) the A1 repair instances (WCNF; hard clauses passed as soft clauses of weight 1 + the total soft weight, because SGAT does not support hard clauses);
- (b) the M1 fcc decoration instances (32, 108 and 256 sites; hard cardinality clauses treated the same way).

Compare with RC2/CP-SAT optima or bounds and with swap annealing.

**Measures.**
- the share of instances where SGAT's final assignment satisfies every hard clause;
- the share where it reaches the exact optimum (a);
- the energy gap to CP-SAT's best (b);
- the time taken.

**Predictions.**
- (a) Tiny instances: SGAT satisfies all hard clauses in at least 90% and reaches the optimum in at least 70%.
- (b) SGAT either breaks the composition constraint, or ends at least 2% above the best known energy, on the 108- and 256-site instances. Hard cardinality constraints are the weakness its authors name.

**M0d outcome** (2026-12-23; `results/m0b/m0d_rules_vs_dft.json`, `results/m0b/fig_m0d.png`). Rules evaluated on the DFT-relaxed structures. Metastable = DFT E_hull (corrected) at most 0.1 eV/atom.

| Set | Rule | Obey | Break | Gap |
|---|---|---|---|---|
| MatterGen | L1-L3 (n = 2,817 / 479 ionic) | 50.4% | 23.6% | +26.8 pts, p = 1e-27 |
| MatterGen | median E_hull, L1-L3 | 0.099 | 0.198 eV/atom | |
| MiAD | L1-L3 (n = 3,210 / 273) | 80.2% | 52.0% | +28.1 pts, p = 5e-27 |
| MiAD | median E_hull, L1-L3 | 0.031 | 0.095 eV/atom | |
| MatterGen | R1 | 46.5% | 34.3% | +12.2 pts, p = 9e-20 |
| MiAD | R1 | 78.3% | 56.2% | +22.1 pts, p = 3e-73 |
| MatterGen, oxides only (exploratory) | L1-L3 (n = 1,249 / 68) | 42.9% | 8.8% | +34.1 pts, p = 3e-8 |

- **Prediction 1** (L1-L3 gap of at least 5 points with p < 0.01 for both models): **held**.
- **Prediction 2** (R1 gap smaller than L1-L3): **held** for both.
- **Reading.**
  - With DFT and about 3,300 ionic crystals per model, rule-breaking is a strong instability signal for diffusion models too. The weak DiffCSP and DiffCSP++ result in M0c (n of about 300, CHGNet) was low power, not absence.
  - Within oxides alone the gap is even larger, so a composition-family confound does not explain it for MatterGen.
  - This is still correlational; A1 tests the intervention.

**C0 outcome** (2026-12-23; `results/c0/sgat_a1.json`, `results/c0/sgat_m1.json`, training log `data/c0/plots/train_1/`):
- **Setup.**
  - The authors' code has no pretrained weights, so SGAT (6 layers, 2 heads, Gödel t-norm, Adam lr 2e-3, batch 4: the paper's settings) was trained without labels on 560 A1 repair instances for 100 epochs (7.7 min on CPU).
  - Training metric (the share of clause weight satisfied in one forward pass, hard clauses at the top weight): 0.975 on the 240 held-out instances.
  - Then the authors' LS-SGAT ran per instance (5 s for A1, 120 s for fcc).
- **(a) A1 repair instances (n = 240 held out).**
  - All hard clauses satisfied: 1 of 240 by SGAT's own cost. The other 239 break hard clauses (median cost of about 10 x the hard weight, i.e. about 10 broken hard clauses).
  - The one "success" reports cost 0, below the proven optimum of 2. SGAT's cost is computed from rounded *fuzzy* clause values, not from a 0/1 assignment; a variable at 0.5 counts as satisfying both polarities. That cost can only under-state the Boolean cost, so the infeasibility of the other 239 is certain, and the one success is not certified.
  - Exact optimum reached: 0 of 240. RC2 or CP-SAT solve all 240 exactly in milliseconds to seconds.
  - **Prediction (all hard clauses satisfied in at least 90%, optimum in at least 70%): failed** by a wide margin.
- **(b) fcc decoration (32, 108 and 256 sites).** SGAT breaks the composition constraint at every size: cost 13,138 / 172,509 / 977,101 against hard weights 865 / 3,241 / 7,681. CP-SAT and annealing reach 128 / 432 / 1,024. **Prediction (b) held.**
- **Reading.**
  - As published, SGAT cannot handle the hard constraints that every materials decoration problem has (one species per site, fixed composition). This is the limitation its authors state.
  - Two features make it worse: the auxiliary variables of CNF cardinality encodings, and soft weights (the instance's own preferences) being tiny next to the hard weights.
  - Direction C therefore needs a method change first, not just an application: native one-hot or cardinality handling (e.g. a Sinkhorn or one-hot head as in GNT-CSP) or hard-before-soft training (Liu et al. 2611.15091).

**C0 deviation and rerun** (2026-12-23):
- **Problem.** A reading agent (deep-research workflow) found that the first C0 training run did **not** use the paper's model. It used hidden size 1 (the code default) instead of the paper's 4 channels, the normalisation layer off instead of on, and input randomisation 0.1 instead of the authors' 1. The trained model had 128 parameters.
- **Rerun.** C0 is rerun with the authors' own `script/experiments/experiment1-2.sh` settings (hidden 4, normalisation, trans-prob 1, edge dimension 4, layers 6, heads 2, Gödel, Adam lr 2e-3, batch 4), except 300 epochs instead of 2,500 (CPU time).
- **Reporting.** The first run's results above are kept and labelled "mis-configured run". The rerun is the one to judge SGAT by.

**C0 rerun outcome, correctly configured model** (2026-12-23; `data/c0/plots/train_2`; results in `results/c0/sgat_a1.json`, `sgat_m1.json`, `sgat_exact_a1.json`, `sgat_exact_m1.json`; the first run's files are renamed `*_misconfigured_model1.json`):
- **Training.** Authors' settings, 300 epochs, 41 min on CPU. Best held-out training metric 0.988 (0.975 for the mis-configured model).
- **Exact scoring** (added; it does not change the pre-registered measures, it makes them exact). LS-SGAT reports only a fuzzy cost, so every candidate assignment it visits is rounded to 0/1 and scored exactly against the WCNF, and the best one is kept. This is generous: SGAT is credited with any point on its path.
- **(a) A1 repair instances, 240 held out, 5 s each.**
  - SGAT's own cost: 13 of 240 look feasible, but all 13 report a cost below the proven optimum.
  - Exact scoring of about 200 candidates per instance: **0 of 240 feasible**. The best candidate breaks a median of 6 hard clauses (minimum 1).
  - RC2 or CP-SAT solve all 240 exactly.
  - **Prediction (a): failed.**
- **(b) fcc decoration, 120 s each.**
  - Best SGAT candidate breaks 12 / 51 / 125 hard clauses at 32 / 108 / 256 sites; its soft cost is 159 / 576 / 1,572.
  - CP-SAT: 128 / 432 / 1,024 (proven optimal at 32). Annealing: 128 / 432 / 1,048.
  - **Prediction (b): held.**
- **Conclusion.**
  - As published, SGAT does not solve materials decoration problems. Their defining constraints (one species per site, fixed composition) are hard clauses, and SGAT handles them only as heavy weights.
  - Agent-reported: the authors' own MaxSAT Evaluation 2026 entry, SGAT-NuWLS-c, avoids the problem by letting a classical solver (NuWLS) handle feasibility, with SGAT only guiding its choices.

**A1 addition: cross-check with a second potential** (written 2026-12-23, after an interim look at 286 of the crystals for debugging the analysis script, before the final run).
- **Why.** The research workflow found (agent-reported, FP-DeErr) that MACE misranks orderings of one structure fairly often, with misranked pairs about 12 meV/atom apart. That is close to A1's −0.010 eV/atom threshold.
- **Check.** Single-point CHGNet (v0.3.0 weights, chgnet 0.4.2) energies of the MACE-relaxed structures of every arm. Report:
  - the paired ΔE by CHGNet;
  - the sign agreement with MACE for |ΔE_MACE| > 0.02 eV/atom;
  - whether the pooled median ΔE_maxsat has the same sign under both potentials.
- **Prediction.** Sign agreement of at least 70% where |ΔE_MACE| > 0.02, and the same sign for the pooled median.
- **Rule.** If the pooled median's sign differs between potentials, A1's energy conclusion is reported as potential-dependent (not settled).

**A1 outcome** (2026-12-23; `results/a1/analysis.json`, `fig_a1.png`, `crosscheck_chgnet.json`, `exploratory_breakdown.json`):
- **Data.** 800 rule-breaking crystals → 532 repairable (MaxSAT changed at least one site). 2,503 MACE relaxations with no errors. The GPU jobs ran as resumable gputest chunks (15 or 8 min).

**Pre-registered decision: "rules are a symptom only".**
- Pooled median ΔE_maxsat = **+0.004 eV/atom** (95% interval 0.000 to +0.012; Wilcoxon p = 0.84; mean −0.014, heavy left tail).
- The "lever" rule is not met. The "physics beats logic" rule is not met: Ewald minus maxsat has median 0.000, p = 0.78.

**Secondary.**
- Maxsat beats random: paired median −0.008 eV/atom, p = 1e-5. Random alone: median **+0.026**, p = 8e-6.
- Lowest-Ewald re-decoration: median 0.000. In many crystals the original decoration already *is* the Ewald minimum.
- Per model, median ΔE_maxsat:

  | Model | n | ΔE_maxsat (eV/atom) |
  |---|---|---|
  | CrystalFormer | 70 | −0.050 |
  | DiffCSP++ | 29 | −0.050 |
  | SymmCD | 212 | −0.015 |
  | MatterGen | 187 | +0.022 |
  | DiffCSP | 34 | +0.030 |

- **CHGNet cross-check: passed.** Sign agreement 93% where |ΔE_MACE| > 0.02 (r = 0.92). Pooled median by CHGNet +0.012, the same sign. The conclusion does not depend on the potential.

**Predictions.**

| Prediction | Result | Held? |
|---|---|---|
| At least 70% fully repairable | 32.5% | **failed** |
| Pooled median ≤ −0.010 | +0.004 | **failed** |
| SymmCD and CrystalFormer between −0.02 and −0.10 | −0.015 and −0.050 | partly |
| DiffCSP, DiffCSP++, MatterGen near zero | +0.030, −0.050, +0.022 | **failed** |
| Random ≥ +0.02 | +0.026 | held |
| Ewald at least as good as maxsat | 0.000 vs +0.004 | held |
| Ewald better by at least 0.01 for at least half the models | 2 of 5 | **failed** |
| At least 80% of repaired crystals obey L1-L3 after relaxation | 10-34% (all repairable crystals) | **failed** |

**Exploratory (not pre-registered).**
- By generator type: Wyckoff-first models (SymmCD, CrystalFormer; n = 282) **−0.025**; diffusion models (DiffCSP, DiffCSP++, MatterGen; n = 250) **+0.022**.
- By anion family:

  | Family | n | Median ΔE_maxsat | Better by more than 0.01 |
  |---|---|---|---|
  | halide | 22 | −0.032 | 55% |
  | oxide | 167 | −0.006 | 47% |
  | pnictide | 120 | +0.000 | 39% |
  | chalcogenide | 183 | +0.009 | 38% |
  | mixed | 40 | +0.047 | 28% |

- Fully repaired (+0.001) is no better than partly repaired (+0.006).

**Reading.**
- Re-decorating a generated structure at fixed lattice and positions, by minimal-change rule repair, does not lower its energy in general.
- It helps where the generator breaks the rules far more often than real crystals (Wyckoff-first models, about 30% violation, about 8x the data rate) and in families where the rules are near-hard (oxides, halides).
- It harms diffusion models, whose violations are rarer and more often reflect the geometry than the decoration.
- This fits the theory the research workflow found: inference-time correction helps only where the model's violation rate clearly exceeds the data's (Wang et al. 2023, agent-reported).
- **Limits.** A1 tested only *minimal-change* repair (no generator probabilities); ROAD-R found confidence-weighted repair better. It also repairs only the final sample, never during sampling, and positions stay fixed while species change. So a negative pooled result does **not** rule out likelihood-weighted or in-the-loop decoding.

---

# Second round: applications chosen to fit what each method needs (written 2026-12-24, before running)

**Why.** The first round tested both methods on problems that break their own assumptions: MOD-ECL (P1) needs rules that are always true, but our chemistry rules are soft (M0); SGAT (P2) has no hard clauses, but fixed-composition decoration is mostly hard clauses (C0). Here the search is reversed: take materials problems that *do* meet the assumptions, and test whether the methods help there.
- **G1** (P2): ordering at a fixed *chemical potential* instead of a fixed composition. Binary site variables plus a field term give a weighted MaxSAT with **no hard clauses**. Physical cases: Li/vacancy order at a given voltage, alloy hulls, adsorbate coverage, collinear magnetic order.
- **Q1** (P1's logic layer): the rules are a *design specification* set by the user (AND/OR/NOT over properties), so they hold by definition.
- **R1** (P1's rule loss): multi-label property prediction where the rules between labels are exact (definitions and group theory).

Data for Q1/R1: JARVIS-DFT 3D, figshare 10.6084/m9.figshare.6815699 file 38521619 (75,993 materials; licence field empty, so local only). I looked at label coverage and at the base rates of the eight specifications before writing this, but at no model result.

## G1. Is SGAT a usable solver when there are no hard clauses?

**Instances** (3 seeds each; integer weights).
- *Ordering*: fcc cells with 32, 108, 256 and 500 sites; pair interactions J1 to J3 drawn from a normal distribution with widths 1, 0.5, 0.25; uniform field h in [-3, 3].
- *Disordered collinear magnet*: simple cubic, L = 4, 6, 8 (64, 216, 512 sites), nearest-neighbour J from a normal distribution, no field. This is the harder family.

**Methods.** LS-SGAT (authors' code and settings, trained without labels on 96 other small instances; every candidate it visits is rounded to 0/1 and scored exactly, which is generous to SGAT), 20 s per instance; simulated annealing with restarts, 1 thread, **at most the same time**; greedy descent from random starts, same time. Reference: the best of CP-SAT (20 s) and a longer annealing run.
**Warm start.** Greedy descent from one SGAT forward pass vs from a random start (50 starts each).
**Measure.** Residual energy r = (cost - best known) / (mean random cost - best known): 0 = best known, 1 = random.

**Predictions.**
- SGAT median r at most 0.05 over all instances (so, unlike C0, it gives usable answers).
- Annealing reaches r at most SGAT's on at least 90% of instances, and the best known on at least 80%.
- SGAT warm starts beat random starts after greedy descent on the median.

**Decision rule.**
- *Competitive*: SGAT ties or beats annealing on at least half of the instances with 200 or more sites.
- *Works but not needed*: median r at most 0.05, but not competitive.
- *Does not work*: median r above 0.05.

## Q1. Can t-norm logic rank materials against a multi-property specification?

**Setting.** Eight specifications (`experiments/q_specs.py`), base rates 0.65-21%. One classifier per property (extra trees). A candidate's score is the specification evaluated with a t-norm (AND), its dual (OR) and 1-p (NOT). Known facts (elements, space group) enter as exact 0/1. Split by chemical system, 10 splits, training size 2,000 and 10,000 materials; the rest, with all labels known, is the pool.

**Arms.** (a) crisp filter: count the clauses met at p >= 0.5, ties in random order (current practice); (b) product; (c) Goedel (min); (d) Lukasiewicz; (e) Frank family with its parameter chosen on out-of-fold training predictions (P1's idea of choosing the t-norm from data); (f) a direct classifier trained on "meets the whole specification"; (g) random.
**Measures.** Average precision (AP) on the pool; hits in the top 100.

**Predictions.**
- Product beats the crisp filter in mean AP on at least 6 of 8 specifications, at both sizes.
- Choosing the t-norm hardly matters: Frank vs product differs by less than 5% in median AP. Lukasiewicz is the worst of the t-norms.
- Product beats the direct classifier at n = 2,000 on at least 5 of 8 specifications.

**Decision rules.**
- *Useful application*: at n = 2,000, product or Frank has median AP ratio of at least 1.10 to the crisp filter **and** at least 0.95 to the direct classifier, and beats the filter on at least 6 of 8.
- *P1's t-norm choice adds value*: Frank improves AP over product by at least 5% (median over specifications), Wilcoxon p < 0.05 over the 8 specifications. Otherwise: just use the product.

## R1. Does a rule loss help when the rules are exact?

**Setting.** Predict 19 yes/no labels from composition only: gap (metal; at least 0.3, 1, 2, 3 eV), e_hull (at most 0.02, 0.1, 0.3), |moment| (at least 1, 3), seven crystal systems, non-centrosymmetric, polar. The rules are exact: threshold chains, exactly one crystal system, polar implies non-centrosymmetric, cubic implies not polar, triclinic or monoclinic non-centrosymmetric implies polar. I will first check that 100% of the labels obey them.
**Arms.** MLP with BCE only; plus the MOD-ECL loss (product, Goedel, Lukasiewicz; lambda 1 or 10); product with lambda 1 also applied to unlabelled materials. Training size 1,000 and 10,000; 5 seeds; split by chemical system.
**Exact decode.** The most likely label set among all valid ones, by enumeration.
**Measures.** Share of materials breaking at least one rule at threshold 0.5; macro AP; share with every label right after exact decode.

**Predictions.**
- BCE alone breaks at least one rule on 10-60% of materials; the best rule loss halves that.
- Macro AP changes by less than 1 point. Exact decode gives 0 violations for free, so the rule loss adds less than 1 point after decode.

**Decision rule.** *Useful*: macro AP or decoded all-right share improves by at least 1 point over BCE at either size, with the same sign in at least 4 of 5 seeds. *Not needed*: only the violation rate falls.

**Round 2 deviations.**
1. *Q1, harder baselines added after seeing the Q1 results at n = 2,000 (all splits) and 5 of 10 splits at n = 10,000* (2026-12-24). The pre-registered crisp filter (p >= 0.5) is weak for rare properties, and the direct classifier was not given the exact facts. So a large win over them could come from weak baselines. Added, on the same splits:
   - *value filter* (closer to real practice): a regressor per property, the specification checked on the predicted values, candidates ranked by the number of clauses met, ties broken by the lowest predicted e_hull;
   - *mean score*: the average of the clause probabilities (the usual weighted-sum reward), times the exact facts;
   - *direct + facts*: the direct classifier times the exact facts.
   Rule: the claim "logic helps" stands only if product beats **each** of these in AP on at least 6 of 8 specifications.
2. *G1, data location.* Instances and the trained model are kept outside OneDrive (`NS_G1_DATA`), because training stalled while OneDrive was syncing the folder. Instances are regenerated from fixed seeds.
3. *G1, small departures.* CP-SAT had 10 s and 2 threads (planned: 20 s). SGAT was trained on 80 of the 96 instances; the other 16 were its validation set. Annealing had 5 s, SGAT 20 s. Other jobs were running on the laptop during both. The baselines ran under the heavier load, which can only hurt annealing.

**Round 2 outcomes** (2026-12-24, MacBook M2; `results/round2/summary.json`, `results/round2/fig_round2.png`).

**G1: decision "does not work".** Residual energy: 0% = best known, 100% = random.

| | SGAT (20 s) | Annealing (5 s) | Greedy (5 s) |
|---|---|---|---|
| Median, 21 instances | 14.8% | 0.0% | 0.0% |
| Worst | 47% | 0.4% | 17.8% |
| Reaches the best known answer | 7 of 21 | 17 of 21 | |

- With no hard clauses SGAT's answers are all valid and its own cost equals the exact cost, so C0's failure really was about hard clauses. The answers are still poor.
- SGAT ties annealing on 3 of 12 instances with 200 or more sites, and never beats it.
- Predictions: SGAT median at most 5%: **failed** (14.8%). Annealing at least as good on 90%: held (21 of 21). Annealing reaches the best known on 80%: held (17 of 21, 81%). SGAT starts beat random starts: held on the median (8.9% vs 14.5%), but only 10 better, 4 worse, 7 tied.
- Limits: small training set, CPU only. "Best known" is not proven optimal, because CP-SAT proved none in 10 s. A stronger SGAT run would still have to beat an annealer that usually needs well under a second.

**Q1: decision "useful application"; "P1's t-norm choice adds value": no.** Mean over 10 splits, then median over the 8 specifications.

| Product score compared with | AP ratio, n = 2,000 | Specs won | Top-100 ratio |
|---|---|---|---|
| Crisp filter (pre-registered) | 2.18 | 8 of 8 | 1.46 |
| Direct classifier (pre-registered) | 1.34 | 8 of 8 | 1.18 |
| Filter on predicted values (deviation 1) | 3.26 | 8 of 8 | 2.61 |
| Average of the scores (deviation 1) | 1.19 | 8 of 8 | **1.03** (6 of 8, p = 0.08) |
| Direct classifier + exact facts (deviation 1) | 1.25 | 8 of 8 | 1.18 |

- With more training data (n = 10,000; 5 splits for the harder baselines) the lead shrinks: AP ratio 1.16 to the average and 1.11 to the direct classifier with facts (7 of 8). In the top 100 it equals the average (1.01, 5 of 8).
- Choosing the t-norm from data (Frank) does not help: AP ratio 0.99 to the product, p = 0.31. Goedel 0.93, Lukasiewicz 0.57.
- Predictions: all three **held**.
- The deviation-1 rule is met (at least 6 of 8 against each harder baseline).
- **Reading.** What helps is a graded AND/OR/NOT score instead of cut-offs. The product is ordinary probability under independence, so P1's own ingredient (t-norm selection) is not needed. Against a plain average, the gain in the top 100 is small overall, and sits mostly in two specifications: hard transparent (38 vs 23) and the OR specification (23 vs 12).

**R1: decision "not needed".** All 71,320 materials obey the 33 exact rules.

| | Breaks a rule | Macro AP | All 19 labels right | ... after exact decode |
|---|---|---|---|---|
| No rule loss, n = 1,000 | 80% | 0.455 | 3.3% | 8.1% |
| No rule loss, n = 10,000 | 71% | 0.596 | 9.0% | 14.4% |
| Best AP: Lukasiewicz, weight 10, n = 1,000 | 72% | 0.462 | 4.6% | 8.3% |
| Fewest violations: Goedel, weight 10, n = 10,000 | 1.6% | 0.551 | 3.3% | 3.4% |

- No arm gains 1 point in macro AP or in decoded accuracy. The best is +0.67 AP points (5 of 5 seeds). Strong product and Goedel losses cut violations but lose 2 to 15 AP points.
- Predictions: violations of 10-60% without rules: **failed** (71-80%). Best rule loss halves them: held at n = 10,000 only. Macro AP changes by less than 1 point: **failed** for strong losses, which do harm. Decode makes the rule loss unnecessary: held.
- **Open**: part of the decoding gain is trivial, since a threshold of 0.5 often picks no crystal system at all. A "pick the likeliest crystal system" baseline was not run.
