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
