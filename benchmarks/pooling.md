# Numerical verification

Run `python3 tests/test_pooling.py` for seven offline unit tests. To replay the independent numerical comparisons, use Python 3.12 with NumPy 1.26.4, SciPy 1.14.1 and statsmodels 0.14.5 in a separate test environment. Run `python3 benchmarks/verify_pooling.py` and compare the output with [recorded results](pooling-results.json). These packages are optional for verification. The runtime uses Python's standard library.

Seed 20261216 generates 300 independent synthetic estimate arrays and 120 synthetic binary-count arrays. Several models use each array. All **1,800 fitted comparisons** passed the stated checks.

| Implementation | Fits | Comparator |
| --- | ---: | --- |
| Fixed | 660 | statsmodels effectsize_2proportions for counts and combine_effects |
| DL | 300 | statsmodels with fixed fallback when raw tau² is negative |
| PM | 300 | statsmodels iterative fit with convergence tolerance 1e−7 |
| REML | 300 | SciPy bounded minimization of the restricted objective, statsmodels Q |
| MH odds ratio | 120 | statsmodels StratifiedTable point estimate, SE and both limits |
| MH risk ratio | 120 | statsmodels StratifiedTable point estimate only |

Inverse-variance tests compare pooled estimate, SE, both 95% limits, Q, truncated I², tau² and percentage weights. Statsmodels supplies Q and I² for all inverse-variance fits. Weights are reconstructed separately in NumPy. The REML test uses a different optimization algorithm. The comparison uses NumPy allclose with absolute and relative tolerances of 1e−8 for fixed and DL, 2e−6 for PM and REML, and 1e−9 for MH. Maximum absolute point estimate error was below 2e−9. See the output for discrepancies by metric.

The random count generator uses positive cells. Sparse data, inversion of arm order, MH single-study reduction, invalid data and zero between-study variance have separate unit tests. Multi-study MH risk difference and MH risk-ratio uncertainty have no third-party package comparison here. This benchmark checks arithmetic on synthetic data. It does not validate source extraction, study eligibility, pooling choices, real-world applicability or the effect of a retraction.
