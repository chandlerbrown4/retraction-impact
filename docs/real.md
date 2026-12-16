# Public forest plot replay

In 26 selected panels across three published reviews, **16 matched the published point estimate and both 95% confidence limits** at two decimal places. Two of these would leave only one study after exclusion. The gate withheld both. All **14 recalculated** estimates and intervals matched the corresponding [VITALITY Study I](https://www.bmj.com/content/389/bmj-2024-082068) exclusion results within rounding. No recalculation changed which side of the null the point estimate lay on or whether the interval excluded the null in this selected subset.

These are correlated panels, including subgroup and overall rows and multiple outcomes from the same trials. Each review implicates one distinct trial. This exercise tests the numerical gate given manually transcribed data and manually linked trial records. It cannot estimate automated extraction or citation matching accuracy, the prevalence of changed results, or the validity of clinical conclusions.

## Run offline

From the project root, run `python3 evals/real.py --check`. Run `python3 evals/real.py` to inspect results. The [input transcriptions](../evals/real.py) link each contributing row to a plot, record its removal flag, and identify the review citation, affected trial DOI and notice PMID. The [recorded run](../evals/real-results.json) shows every source, baseline, gate outcome, exclusion and external comparison. Values in this log are rounded to nine decimals for portability after the gate compares full-precision results. A successful check means the replay still produces the recorded decisions, including failures.

### Inspect three panels in the full case report

Run this from the project root with a fresh output directory.

```sh
python3 scripts/impact.py run examples/real-input.json --out ni-2013
```

Open `ni-2013/report.html` or inspect `ni-2013/investigation.json`. The [case](../examples/real-input.json) links [Figure 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC3699038/#F4) to four cited publications by printed reference number, including [Cheng’s retraction notice](https://pubmed.ncbi.nlm.nih.gov/19380477/). It supplies nine panel-specific links across five publications. Other publication statuses remain unverified. The example includes bibliographic metadata, numerical facts and links only.

The runnable W4D case also checks three contributing studies, their printed weights (Cheng 71.71%, Morimoto 8.61%, Peng 19.69%), Cochran’s Q of 2.80, I² of 28.6% and the overall effect p-value of 0.0003. Each matches at its printed precision. The rounded weights sum to 100.01%. The check keeps the displayed values. The plot’s separate p-value of 0.25 describes heterogeneity and is outside this check.

Three different outcomes should be visible. W4C fails the published baseline and W4E leaves a single comparator study after removal. Only W4D appears in `impact.csv`. These three panels already count toward the 26 above.

## Evidence chain

The letter identifies the review. The rest of the code identifies the figure, panel and optional subgroup. Clinical labels follow the review and do not assert that the intervention or study is valid.

| Series | Review and plot row | Affected publication | Notice | VITALITY review / trial ID |
|---|---|---|---|---|
| W | [Ablation and chemoembolization, 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC3699038/), Cheng, reference 15 in Figures 2–4 | [Cheng et al.](https://doi.org/10.1001/jama.299.14.1669) | [PMID 19380477](https://pubmed.ncbi.nlm.nih.gov/19380477/) | 595 / 598 |
| B | [Bariatric surgery, 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7014764/), Ruiz-Tovar 2019, reference 14 in the study list and row in Figures 2–5 | [Ruiz-Tovar et al.](https://doi.org/10.1007/s00464-018-6307-9) | [PMID 33452565](https://pubmed.ncbi.nlm.nih.gov/33452565/) | 144 / 120 |
| D | [Dexmedetomidine, 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11025279/), SHI2020 in Figures 3–9, table identifies reference 16 and 53 participants per arm | [Shi et al.](https://doi.org/10.3892/etm.2020.9113) | [PMID 38590558](https://pubmed.ncbi.nlm.nih.gov/38590558/) | 151 / 1214 |

I selected reviews from the [authors’ public OSF project](https://osf.io/7eazq/) for readable plots with repeated affected outcomes and supported methods. I read aggregate estimates from plots and transcribed arm values, checking row totals and revisiting small print where discrepancies appeared. This was a single, unblinded extraction. No downloaded analysis code was run. No article images or workbooks are distributed.

The [aggregate workbook](https://osf.io/download/ukg3j/) sheet `Remove dup` uses `srid` and `maid`. Pair these with the review DOI, number of studies, method and original estimate to locate the corresponding analysis. The JSON `vitality` pair gives those two IDs in order. The `exclude_es`, `exclude_lci`, and `exclude_uci` values supply the external comparisons after the baseline gate. The [trial workbook](https://osf.io/download/8zqf7/) provides trial IDs. Workbook hashes, SHA-256, checked December 2026:

- Aggregate — `8476ee530354b7f071aacded86d4dbfd2b365811b6d765ab4e1f7486942e75a1`
- Trial — `fd0822fc12ebc1608a903f3e743035040595deab7bb00582baec6824ed10e6f2`

The study data informed selection, so the reanalysis comparison is external to this implementation but was never a blinded holdout. Access to Zenodo record 18630545 returned HTTP 403. That dataset contributed no results.

## Worked checks and limits

| Series | Attempted | Baselines matched | Recalculated | External matches |
|---|---:|---:|---:|---:|
| W | 10 | 6 | 4 | 4 |
| B | 7 | 5 | 5 | 5 |
| D | 9 | 5 | 5 | 5 |

For example, [W4D](https://pmc.ncbi.nlm.nih.gov/articles/PMC3699038/#F4) combines Cheng (35/45 vs 29/47), Morimoto (18/19 vs 14/18) and Peng (19/28 vs 5/24). The common-effect Mantel–Haenszel odds ratio is 3.58 [1.79, 7.15]. Without Cheng it is 7.15 [2.34, 21.78], matching VITALITY 595/8. The wider interval matters alongside the shift in the estimate. Figure 4's caption uses inconsistent panel letters, so this test keys to the printed letter on each plot.

The binary panels use Mantel–Haenszel odds ratios (W, B) or risk ratios (D). Counts preserve left-to-right plot order. Two rows explicitly marked non-estimable are documented in the input and omitted from the contributing rows, Shibata in W2A and HU2021 in D7. B2B uses independent-arm mean differences and SE from SD and sample size. DerSimonian–Laird is the assumed interpretation of the random inverse-variance label. Agreement alone does not establish the authors’ software configuration. The 26-panel benchmark gates the point and both limits only. The additional W4D checks belong to the standalone example. No claim is made about independent reproduction of all weights, heterogeneity measures or p-values.

### Withheld cases

- **Four numerical failures** — W2A, W4C, B3B and D5 have single zero cells. The raw-count MH convention did not recover all three printed values. A continuity correction is a possible explanation. No correction was chosen by searching for agreement.
- **Five ambiguous cases** — W2D says fixed in the plot while VITALITY codes random. W3A's Yang denominator appears to be 96, inconsistent with the printed total and odds ratio. W3A has no VITALITY match. B2B's retrospective rows have unresolved small-print SD values. Its RCT subtotal is separately legible. D9 and D9-general include two Mohamed 2014 measurements under reference 17 from apparently the same participants, using different tests.
- **One unsupported case** — D4 specifies random MH, and shares the Mohamed concern. D4 and D9 are different published fits of overlapping observations.
- **Two matched baselines without a revised pool** — W2G and W4E each leave only Peng. W2G's plot upper bound is 3.57 while VITALITY records 3.56. The original plot takes precedence.

Any unresolved transcription warrants independent inspection before use. This historical exercise models removal of a specified trial only. It is neither a current comprehensive retraction screen nor an updated systematic review.
