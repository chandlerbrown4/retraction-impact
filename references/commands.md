# Running the investigator

Run commands from a checkout or replace scripts/impact.py with its installed absolute path. Keep case folders private and use new output names.

~~~sh
python3 scripts/impact.py demo --out demo-review
python3 scripts/impact.py resume demo-review
python3 scripts/impact.py trace demo-review A
python3 scripts/impact.py recheck demo-review assets/demo.json
python3 scripts/impact.py run assets/demo.json --out repeat
python3 -B repeat/reproduction/scripts/replay.py
~~~

Use replay only on your own trusted export. Resume uses the installed engine, checks the manifest and recomputes case data without executing exported scripts. A source change requires a fresh investigation. Compare refreshed statuses and identifiers before carrying forward notes. Refresh public metadata with --refresh. A saved snapshot cannot detect external changes by itself.

## Building a case

Start from [demo.json](../assets/demo.json) or a discovery export under reproduction/inputs/case.json. Retain immutable originals. Assign distinct local IDs using letters, digits, hyphens and underscores. Supply title, seed (publication ID), publications, citations and analyses. Each publication needs id, title, source, year, authors, kind and status. Preserve doi, pmid, pmcid and a stable trial key for companion reports. For Retracted status include notice with a specific citation and source for the article. Set conflict or superseded when unresolved.

A citation runs from citing to cited publication. For **every** numerical row supply one edge with exact analysis ID, study ID, included=true, locator and reason. Only encode direct numerical evidence as included. Use excluded, probable, possible or conflict flags for weaker or contrary evidence. Resolve disagreements explicitly. A bare citation supplies no permission to remove a row.

Each analysis needs id, publication, outcome, locator, method, measure, published, decimals and rows. Specify published estimate, low and high as numbers with the original decimal places in decimals (one integer or a dictionary keyed by field). Include available I2, Q, k, weights in percent, tau2, se and p. Supply printed precision for each except k. Mark unresolved dependence with dependent=true, unclear methods with ambiguous=true. See [scale and model conventions](methods.md). Do not add unknown statistical options. If the original methods differ, stop.

Each row needs study, publication, label, locator and affected (a boolean). Supply effect and se, optionally n, or a, n1, c, n0. To append CSV rows to a plan with empty rows arrays use `run plan.json --rows observations.csv --out review`. Use these column names plus analysis and lowercase true/false. CSV supplies no publication identities or methodological assumptions by itself.

## Reviewer annotation

Create a JSON note with exactly four strings, snapshot from resume, target (analysis or publication ID), evidence and reason. Preview with `review CASE note.json --out NEXT`. After approval of that content repeat with `--approve DIGEST`. The digest binds the note, history and snapshot. It does not authenticate a person. The new investigation retains the original calculations.

## Run a published example

The package includes three transcribed panels from [Ni et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC3699038/#F4). For an offline replay run the first command. The next two commands demonstrate an optional public citation lookup followed by a local join.

~~~sh
python3 scripts/impact.py run examples/real-input.json --out ni
python3 scripts/impact.py discover 10.1001/jama.299.14.1669 --cache work/cache --limit 100 --out work/forward
python3 scripts/impact.py run examples/real-input.json --screen work/forward --out work/linked
~~~

The joined case requires the same trial DOI, retraction status, notice PMID and a direct citation by each review PMID within the screening window. If the provider is unavailable or coverage changes, keep the offline replay separate. Recheck original plot letters and time points. W4C fails the baseline. W4D reproduces. W4E would leave only one study. These outcomes are historical checks, with no clinical recommendation.

Use [the schema](../schemas/case.schema.json) as a structure guide. The CLI also enforces cross-record and numerical checks. A baseline must match each supplied statistic within half of its last printed unit, inclusive at ties. Differences up to the smaller of 1e-13 and 1% of that unit count as numerical agreement. Never lower precision to obtain a match. The gate checks only the statistics supplied. It cannot determine whether you omitted a row or a reported diagnostic.

## Updating cases

Rebuild 0.1.0 cases using the original evidence and a fresh output folder. Prior approvals stay in the previous case. The loader compares DOI aliases and retains the indexed status alongside the curated status. A conflicting exclusion without a locator still requires reconciliation. Check warnings and the publication inspector before relying on a linked result.

Use observations.csv with a fresh plan containing empty rows arrays. Preview exports with capitalized booleans and plotting columns are accepted. The importer recomputes plot coordinates. recheck accepts only the current case input and explicitly imported observations. Historical source digests remain in sources.json for inspection.
