# Supported numerical methods • 2026-12-16

Reconstruct the published analysis using its declared method and the matching outcome, time, subgroup, data version and unit of analysis. Record the source for those choices before fitting. If one is unclear, withhold inference. Never search methods until one happens to reproduce a rounded estimate.

## Input conventions

Each row represents one independent study contrast. Use either effect estimates for every row or event counts for every row. Do not combine scales. Derive estimates and standard errors only from documented, verifiable inputs.

| Measure | Supplied `effect` | Supplied `se` | Null |
| --- | --- | --- | --- |
| RR, OR, HR | Positive ratio on natural scale | Standard error of the **natural logarithm** of the ratio | 1 |
| RD | Risk difference as a fraction between −1 and 1 | Standard error on the difference scale | 0 |
| MD, SMD | Mean difference or already standardized mean difference | Standard error on that same scale | 0 |
| IV | Generic additive contrast | Standard error on the supplied scale | 0 |

For example, a risk ratio of 0.80 with SE of log RR equal to 0.12 uses `effect=0.8` and `se=0.12`. Neither the log estimate nor the ratio-scale SE belongs in these fields. The kernel never chooses direction, adjusts a standardized estimate, corrects for repeated patients, or converts adjusted HRs into risks.

For independent binary comparisons use treatment events `a` among `n1` and comparator events `c` among `n0`. Verify the event definition and denominator on both sides. RR, OR and RD count inputs assume independent binomial sampling. MH requires raw counts. Counts must be whole, nonnegative and bounded by a positive denominator.

## Models

All pooled intervals are two-sided 95% normal intervals. Calculations for ratios use natural log estimates and transform the estimate and both limits back to the ratio scale. The returned SE stays on the analysis scale. The two-sided p-value uses the standard normal distribution. Endpoints are never truncated to a plausible range.

- **fixed** uses inverse within-study variance. A precision weight is the reciprocal of sampling variance.
- **DL** estimates between-study variance with the DerSimonian–Laird moment estimator and truncates negative values to zero.
- **PM** uses the nonnegative Paule–Mandel solution to weighted residual Q equal to k minus one. The estimate is zero if the fixed-effect Q does not exceed its degrees of freedom.
- **REML** fits an intercept-only restricted normal likelihood. For each candidate variance t, calculate weights 1/(v + t), their weighted mean and weighted residual Q(t). Minimize the sum of log(v + t), plus the log of the sum of weights, plus Q(t). The implementation checks zero and positive score crossings found by geometric bracketing and bisection. It may miss very narrow competing modes. Verify ill-conditioned fits independently.
- **MH** uses the fixed Mantel–Haenszel formulas for RR, OR or RD. OR uncertainty follows Robins et al. and RD follows Sato, Greenland and Robins as implemented in [metafor](https://raw.githubusercontent.com/wviechtb/metafor/master/R/rma.mh.r). MH ratio weights are denominator contributions. A sparse row may have zero displayed weight while contributing to the numerator. RD weights are n1 × n0 divided by total participants.

DL, PM and REML refit precision weights using sampling variance plus estimated between-study variance. Each sensitivity refit re-estimates variance, weights and uncertainty from remaining rows. A single remaining contrast cannot establish a new pooled result.

## Heterogeneity and limits

Q is the inverse sampling variance residual sum of squares around the fixed estimate, or around the MH estimate for MH. I² is 100 × max(0, 1 − (k − 1)/Q), zero when Q is zero. Some software computes a variance-based I² for random effects. This implementation always reports the Q convention. Fixed and MH tau² values are zero by model convention. No random-effect variance is estimated for those methods.

A single zero cell in MH retains raw counts for the summary and uses a 0.5 increment to all four cells of that study for heterogeneity calculations only. Such studies carry a note. Both arms entirely event-free or entirely events are rejected for every measure. Inverse-variance count inputs require all four cells positive. Do not silently drop studies or change corrections. Withhold comparability if the source used a different convention.

Unsupported analyses include dependent contrasts, unadjusted shared controls, network or multilevel models, meta-regression, prediction intervals, Hartung–Knapp, Peto, imputed sampling variances, non-normal intervals and unspecified corrections. Single-contrast fixed/MH values are available internally for diagnostics only. The analysis gate requires at least two studies. Neither a changed significance threshold nor a shifted estimate determines an editorial or clinical conclusion.

## Verification sources

- [Cochrane Handbook, Chapter 10](https://training.cochrane.org/handbook/current/chapter-10) covers inverse variance, sparse counts and heterogeneity.
- [statsmodels meta-analysis implementation](https://www.statsmodels.org/stable/_modules/statsmodels/stats/meta_analysis.html) supports the fixed, DL and Paule–Mandel comparisons.
- [metafor univariate source](https://raw.githubusercontent.com/wviechtb/metafor/master/R/rma.uni.r) supplies a reference for restricted likelihood and variance estimation.
