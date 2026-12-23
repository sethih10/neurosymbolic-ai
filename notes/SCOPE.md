# Scope and search protocol

Set on 2026-12-23 from the user's request: "explore if we can use these methods in some way for AI for materials, especially the generation part ... do a systematic search and thinking". I set the scope myself; the user has not confirmed it yet.

**Kind of review.** This is an exploratory, documented search (closest to an integrative or scoping review), not a PRISMA systematic review. Say if a formal systematic or scoping review is wanted.

## Research question

Can the two NeurIPS 2025 methods from Inoue's group (P1: t-norm rule losses with adaptive t-norm selection and lambda scheduling; P2: graph-attention networks that solve weighted MaxSAT) improve AI for materials science, in particular **generative models of inorganic crystals**? If so, where, and what would be new?

Sub-questions:
1. Which materials knowledge can be written as clauses or pseudo-Boolean constraints over a generator's outputs, and how often do real crystals obey it: hard or soft? (Measured: M0.)
2. Where in today's crystal generators would a rule loss, a constrained decoder or a solver fit, and what has already been done there?
3. Which materials problems are (weighted, partial) MaxSAT problems that are big enough for a learned solver to matter?
4. What would be new, feasible within weeks to months, and testable, and what argues against doing it at all?

## In and out of scope

**In:**
- inorganic crystal generation, including crystal structure prediction, decoration and ordering;
- molecules, as the nearest analogue;
- neurosymbolic constraint methods;
- SAT, MaxSAT, ILP, constraint programming and QUBO in materials.

**Out:** property prediction without generation (mentioned only in passing), robotic synthesis, wet-lab work.

## Search protocol

**Angles.** Seven search agents, run in parallel, each on one angle:
1. how crystal generators handle validity;
2. general neurosymbolic constraint methods;
3. solvers used in materials;
4. crystal-chemistry rules and how often they hold;
5. neurosymbolic chemistry for molecules;
6. the papers' lineage and code;
7. benchmarks, metrics and downloadable generated sets.

**Critic and follow-up.** A completeness critic then read the union of results and asked for at most two follow-up searches.

**Sources.** Web search, the arXiv API, Crossref, the GitHub API, and OpenAlex and Semantic Scholar sparingly (both are rate-limited from this machine). No API keys were used, and no personal data were sent.

**Inclusion.** Any paper, preprint or code base an agent actually saw in a search result or API record during the run. Anything remembered but not found was kept apart and is not cited.

**Verification.** Every reference was checked with `refs/verify_refs.py`. Its identifier, or failing that its title, is looked up on arXiv or Crossref, and the title and first author must match.
- *Confirmed* references can be cited.
- *Unconfirmed* references are dropped. A grey zone counts as a fail.

**Labels in the write-up.** Each claim is labelled:
- **checked**: read in the paper, or verified in an API record;
- **agent-reported**: a search agent's summary, not read by me;
- **measured**: from our own analysis;
- **open**: not known.

**Dates.** Searches ran on 2026-12-23. Literature after that date is not covered.
