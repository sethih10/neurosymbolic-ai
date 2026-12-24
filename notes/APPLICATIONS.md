# Where could MOD-ECL and SGAT help in materials? (2026-12-24)

Round 1 asked "can we use these methods for crystal generation?" and tested them where their assumptions fail. Round 2 starts from what each method needs, and looks for materials problems that provide it. Numbers are in `notes/PREREG.md`; figure: `results/round2/fig_round2.png`.

**What each method needs**
- MOD-ECL (P1): rules that are always true, and a network that outputs yes/no probabilities.
- SGAT (P2): yes/no variables, no hard constraints, problems too large for exact solvers.

## Candidates

| Materials problem | Fits? | Result | Verdict |
|---|---|---|---|
| **Design specification** ("stable AND gap 1-1.8 eV AND no Pb"), used to rank or steer | P1's logic: the user sets the rules, so they hold by definition | Logic score beats every baseline in average precision on 8 of 8 specifications with 2,000 training materials (measured) | **Best lead** |
| Consistent multi-property prediction with exact rules | P1's loss: rules 100% true (measured) | Rule loss does not help. Exact decoding raises "all labels right" from 9.0% to 14.4% (measured) | Decode, do not train with rules |
| Ordering at fixed chemical potential (Li/vacancy, alloys, adsorbates), collinear magnets | P2: no hard clauses | SGAT 14.8% above the best known, annealing 0% (measured) | Drop |
| Decoration at fixed composition | P2: no, hard clauses | 0 of 240 feasible (measured, C0) | Drop |
| Crystal generation with chemistry rules | P1: no, rules are soft | See `REPORT.md` | Only with rate-matched targets |
| Phase mapping from X-ray diffraction | Rules are hard | Already done: DRNets (2019, 2021), SMT (2012) (verified references) | Crowded |
| Multi-label defect detection in microscopy | P1: closest to the original task | Not searched, not tested | Open |

## Best lead: the design brief as a logical formula

**Idea.** The user writes a requirement with AND, OR and NOT. Each property has its own model, trained on whatever data exist for it. Known facts (elements, space group) enter as exact true/false. The formula turns these into one score, which ranks candidates or steers a generator.

**Why it fits**
- It avoids round 1's main obstacle: a specification is never "soft".
- A new specification needs no retraining, and works when few or no known materials meet all of it.

**What is already done**
- AND for crystals: FK-ReMask (2610.24828) steers MatterGen with a product over properties (agent-reported). CRYSTAL and Guo et al. (AI-for-materials workshops at ICML and ICLR 2026) also combine objectives; only their abstracts were read.
- AND/OR/NOT for diffusion models: LOGDIFF (2602.05549), on images and ligands. Its AND and OR rules are the product t-norm and its dual.
- User goals as filter programs for choosing experiments: Chitturi et al. (2312.16078).
- **We found no work that uses OR and NOT specifications for crystal generation.** The search was short (about 10 queries), so this needs a fuller check.

**What we do not know**
- Whether better ranking means better *generation*. Q1 ranks known materials; it generates nothing.
- Whether the gain over a plain weighted average is worth it: 19% in average precision but only 3% in the top 100 with 2,000 training materials; 16% and 1% with 10,000.
- Labels are JARVIS-DFT (OptB88vdW gaps, which are too small), not experiment.

**Next test (needs a GPU, so ask first).** Steer a released crystal generator with three scores (product logic, weighted average, AND only) on 3 or 4 specifications, including one OR and one NOT. Count generated crystals that meet the whole specification, judged by models not used for steering, plus uniqueness and novelty. Stop if logic does not beat the weighted average.

## Findings about the two methods
- SGAT without hard clauses gives valid answers on lattice problems, but simple annealing is far better. That supports their hybrid route (SGAT guiding a classical solver).
- On our data, choosing the t-norm does not matter for ranking, and the rule loss does not help even with exact rules. Exact decoding does.
