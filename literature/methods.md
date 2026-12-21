# Search and screening record

The [search plan](protocol.md) and [query groups](queries.json) were committed locally in `92c7107` before the database searches. The six prior records include the previously known benchmark papers and a preliminary OpenFOAM lookup. The plan is a local timestamp. There was no independent public registration, second reviewer or adjudication. OpenAI Codex performed the search, screening, charting and synthesis. The [PRISMA extension for scoping reviews](https://www.prisma-statement.org/scoping) informed the flow and methods reporting. No claim of formal PRISMA compliance is intended.

## Discovery and access

The period is 1 January 2018 through retrieval on 19 December 2026 UTC. The two databases use different tokenization and coverage. The retrieved set reflects the actual services on that date. Some dates are year-only fields and some are indexing defaults. The Semantic Scholar request filters by year. The final check screens dates again. arXiv dates in the chart use the first version where verified.

| Phrase groups in the pre-search plan | OpenAlex | Semantic Scholar | Combined occurrences |
|---|---:|---:|---:|
| Q1 · language models × computations × testing | 111 | 64 | 175 |
| Q2 · language models × science × repair | 363 | 213 | 576 |
| Q3 · language models × existing work × diagnosis | 100 | 56 | 156 |
| Q4 · language models × advice × agency | 26 | 14 | 40 |
| Q5 · language models × tool access × scope × testing | 77 | 63 | 140 |
| Total | **677** | **410** | **1,087** |

Each cell in a phrase group expands to the OR of quoted terms. Combine groups using AND. [search.py](search.py) translates the groups to each service's syntax. The 16 logged API responses include two HTTP 401 cursor failures on OpenAlex. Numbered pages supplied all remaining results. Rejected continuation strings have been removed from the log. Semantic Scholar Q2 reported an estimated 214 records, returned 213 and supplied no continuation. We counted the 213 delivered. [Semantic Scholar describes this field as an estimate](https://www.semanticscholar.org/product/api/tutorial). The 14 successful pages are identified by retrieval time and SHA-256. Response hashes identify the original deliveries, including mutable metadata. Requerying cannot guarantee identical indexing.

Six complementary queries through the arXiv literature search tool produced 72 identifiable ranked positions, with duplicates retained in [supplement.json](supplement.json). Those were single long responses. Their rank is the position returned to this review. The ranking service and its index can change. Six known accessions add another route. The [route file](routes.csv) contains all 1,165 occurrences, including these 78. No third-party abstract corpus is distributed. All chart notes are original summaries.

Normalize titles to lowercase alphanumeric strings after Unicode decomposition. Merge connected occurrences that share an accession, DOI, stable source ID or normalized title. Check near matches and likely preprint-to-article links. The remaining companions are preserved as separate candidate rows and point to the retained or primary entry. Examples include slides, code or a renamed preprint. The resulting 722 candidate rows include those seven secondary records. They are not a count of independent research groups.

### Judgment calls and amendments

* The first pass advanced 216 of 704. A second pass revisited 39 borderline records and 24 others with gaps in abstract indexing. Chapter, publisher, preprint and repository summaries were sought when needed. Twenty exclusions were reconsidered in detail. Across both passes, 23 of the 44 records originally missing an indexed abstract were assessed in detail. The remaining 21 were outside the review at screening or secondary records. An inaccessible English empirical report remains marked separately.
* Targeted discovery used cited works and named competitors in the nearest articles. [referrals.csv](referrals.csv) records every targeted candidate, the starting point, query and match. It includes an additional GEOS name search motivated by the GEOS comparison and a paper encountered while checking functional mock-up units. An origin is a route into the search. It does not establish a direct citation. This was selective follow-up, with no snowball-saturation claim.
* The eligible evidence threshold was operationalized to include substantive author descriptions in research deposits. Twelve included reports rely on those descriptions. Detail in a deposit can support the existence of a design feature. It deserves less weight than a full methods account. The primary interpretation does not depend on the deposits. A further 54 entries rely on abstracts or short summaries, and one uses a partial article. The remaining 161 used selected paper or preprint passages. Full-text searches used relevant sections and tables. They were not independent replications or end-to-end reviews of all publications.
* Version reconciliation changed a decision. The [v2 SimBench comparison](https://arxiv.org/html/2408.11987v2) includes functional checks and an analysis of their association with model-based scores. Its earlier version had left the eligibility of the execution test unclear. R0486 points to the [accessible preprint](https://arxiv.org/abs/2604.22777v1) and retains the journal DOI. Its chart concerns the preprint. The arXiv title and author fields take precedence over abbreviated discovery metadata where available. Primary titles can contain punctuation and manuscript terminology from the authors.
* [R0653](https://arxiv.org/abs/2603.25780) was withdrawn. Its author reports that the prospective evaluation was never carried out. [R0376](https://doi.org/10.1016/j.jss.2026.113214) had a bibliographic entry and companion implementation. I could not establish eligibility from an accessible English empirical report. Both remain visible under U, and neither contributes evidence. The [earlier review package R0168](https://doi.org/10.5281/zenodo.24461520) documents a broad assurance review and computational records. It is context for the paper, excluded as a secondary review. Counts in that package and this study use different criteria.
* A **core** study evaluates a physical calculation or engineering workflow, including diagnosis with supplied or simulated measurements. **Adjacent** studies are retained for comparison of the methods used to verify code, scientific workflows, harmful feedback and unnecessary edits. Some boundaries are judgment calls. A study of simulation-based diagnosis can belong in the core while a classifier evaluated only on prediction accuracy remains excluded.

## Reading the chart

Codes in `first_screen` preserve the initial decision. F advanced to assessment. The `referral` value identifies a later named candidate. The final `decision` is authoritative. The reason column supplies the expansion of each exclusion. R indicates scope, M no eligible empirical test, T prediction or optimization alone, V no distinct validity check, Q QA or narrative without tested computation, L language, D a companion and U inaccessible or withdrawn evidence. The `assessment` count is the sum of `chart`. The `location` column gives a section, figure, table or the relevant part of an abstract or deposit. The public search service sometimes supplied only a snippet of an abstract. The URLs identify primary records or the version actually inspected.

| Positive chart field | Minimum meaning |
|---|---|
| reference | A separate numerical target, invariant, observation or implementation checks results. The source can still share assumptions or errors. |
| existing | An existing computational artifact, trajectory or program is supplied or reused as the object of inspection or repair. This can include failed programs and a model's own earlier work. |
| control | A known-good example, a no-fault condition or evaluator control was documented. Check the note for who saw it. |
| restraint | A false alarm, rejection of sound work or needless edit is explicitly examined. |
| one_change | A specific experiment caps revisions at one. A single successful repair within a larger budget does not qualify. |
| advice | An experiment varies scientific checks, reported warnings, feedback or guidance. |
| workflow | An experiment compares programming and specialist or structured workflows. |
| time | A timing measure is documented. This includes solver, interaction, CPU and wall time in different studies. |

A plus records a feature established from the inspected material. A blank leaves that feature uncertain. Fields are for finding comparisons. Their sums are **lower bounds on documented features in this map**. They do not estimate prevalence. For the contribution claim, read the comparison text and sources. For example, the known-valid controls in the Modelica study test the evaluator and the GEOS controls exercise the repair workflow. Those conditions are substantively different. The review did not assign a numerical study-quality score, infer unavailable results, pool effect sizes or test publication bias.

## Reproduction

From the repository root, `python -m literature.check` verifies the archived tables, groups all 1,165 occurrences, reconciles page counts and identifiers, checks assessment links and prints the flow. It needs only the standard library. It cannot adjudicate a screening decision or verify the content of a mutable external link. The unit tests in this directory cover grouping, failed requests, missing candidates and feature labels.

To refresh external metadata in an empty working directory, use `python -m literature.search /path/to/new-cache` followed by `python -m literature.deduplicate /path/to/new-cache /path/to/new-output`. These two commands make network requests only during the search step. Supply an optional local `arxiv.json` mapping accessions to title, author, date and abstract to enrich ranked and prior metadata. Otherwise the deduplicator uses saved ranked titles and accessions. For the exact historical grouping use the archived routes with the offline checker. In a future update rerun the six ranked queries separately, reconcile by stable identifiers, inspect changed and withdrawn versions, rescreen unrecognized candidates and recheck the closest records with an independent domain reviewer. The old row numbers identify only this snapshot.
