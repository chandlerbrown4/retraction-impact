# Search and evidence

Use only identifiers authorized for public lookup. All commands below follow python3 scripts/impact.py.

~~~sh
scan bibliography.txt
scan manuscript.pdf
screen public-ids.txt --cache work/cache --out work/status
lookup 32450107 --cache work/cache
discover 32450107 --cache work/cache --limit 100 --depth 1 --out work/screen
discover PMID --references --cache work/cache --out work/bibliography
~~~

Only lookup, screen and discover contact [Europe PMC](https://europepmc.org/RestfulWebService). Accept a DOI, a DOI resolver or PubMed URL, a PMID, a PMCID or a unique exact public title. Extract the DOI from other journal pages locally. Disambiguate title matches manually. Follow reference lists upstream with --references. Default discovery follows citing papers downstream. Use --budget 1–30 and --depth 1–3. Search is serial, with a one-second pause per uncached call and a 24-hour local cache. Use --refresh to replace stale metadata. Coverage varies by source. Sparse citing records require a separate lookup. An empty result cannot prove absence.

For screen, create a separate file of approved public identifiers, one per line. Only explicit identifiers are allowed. Never supply a raw document to screen. The first resolved record anchors navigation. There are no implied edges. Inspect status, flags and updates together.

For a bibliography or local collection run scan on each authorized file and deduplicate candidates. Use a sandbox with resource limits for trusted PDF extraction. No OCR. Inspect scanned plots visually. Extracted fragments are leads. Protect private manuscripts even when their references are public. On a notice, inspect updates, locate the original, and pivot to that record before following citations. Record dates separately and avoid attributing knowledge to authors.

Cross-check [PubMed publication types](https://pubmed.ncbi.nlm.nih.gov/help/) and [Crossref Retraction Watch](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/). Follow the update-to relationship from notice to article. Preserve errata, expressions of concern, reinstatements and the publisher's controlling version. [Cochrane's editorial process](https://www.cochrane.org/about-us/news/cochrane-strengthens-systems-manage-retracted-publications-its-published-reviews) distinguishes affected reviews from changes in conclusions. Keep selection decisions auditable using [PRISMA 2020](https://www.prisma-statement.org/prisma-2020-statement).

## Evidence hierarchy

- Confirmed inclusion requires an identified row, positive contribution and an exact study-to-report mapping in this analysis. Check arm, outcome, population, registry, model version and time point. Compare study tables, figures, supplements and deposited data.
- Probable inclusion requires converging identifiers with a remaining gap. Possible inclusion has a weaker association. Citation only records a bibliographic link.
- Explicitly excluded requires the exclusion locator. Contradicted records conflicting sources. Unresolved covers missing or ambiguous evidence. Preserve alternative explanations and a discriminating next check.

Treat a shared registration as a prompt to inspect duplicate populations. A replacement report may supply unaffected evidence. Check which numbers actually entered the fit. Resolve ambiguous row labels against arm sizes and follow-up. If counts disagree, retain both source locations and stop. Recalculate each endpoint separately. Keep a log of access gaps and use only lawfully available sources.
