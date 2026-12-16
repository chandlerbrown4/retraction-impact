"""Independent numerical checks. Optional scientific stack, never imported at runtime."""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import scipy
import statsmodels
from scipy.optimize import minimize_scalar
from scipy.stats import norm
from statsmodels.stats.contingency_tables import StratifiedTable
from statsmodels.stats.meta_analysis import combine_effects, effectsize_2proportions

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pooling import pool

rng = np.random.default_rng(20261216)
stats = defaultdict(dict)
n = 0


def check(name, measured, expected, tol):
    global n
    row = stats[name]
    errors = {}
    for key, value in expected.items():
        x = np.array(measured[key])
        if not np.allclose(x, value, atol=tol, rtol=tol):
            raise AssertionError((name, key, x, value))
        errors[key] = float(np.max(abs(x - value)))
    n += 1
    row["fits"] = row.get("fits", 0) + 1
    row["tol"] = tol
    for key, err in errors.items():
        row[key] = max(row.get(key, 0), err)


def reml(y, v):
    # Direct bounded scalar optimization of restricted negative log-likelihood.
    def obj(t):
        var = v + t
        sw = np.sum(1 / var)
        mu = np.sum(y / var) / sw
        return np.log(var).sum() + np.log(sw) + np.sum((y - mu) ** 2 / var)

    fit = minimize_scalar(
        obj, bounds=(0, 5 + np.ptp(y) ** 2), method="bounded", options={"xatol": 1e-12}
    )
    assert fit.success
    return 0.0 if obj(0) <= fit.fun else fit.x


def compare_iv(measure, rows, y, v, method):
    actual = pool(rows, measure, method)
    # Statsmodels allows negative DL variances; use fixed estimates at that boundary.
    with np.errstate(invalid="ignore", divide="ignore"):
        sm = combine_effects(
            y,
            v,
            method_re="dl" if method == "DL" else "iterated",
            atol=1e-7,
            maxiter=500,
        )
    t = (
        0
        if method == "fixed"
        else reml(y, v)
        if method == "REML"
        else max(0.0, sm.tau2)
    )
    w = 1 / (v + t)
    avg = np.average(y, weights=w)
    se = 1 / np.sqrt(w.sum())
    if method != "REML":
        avg = sm.mean_effect_re if t else sm.mean_effect_fe
        se = sm.sd_eff_w_re if t else sm.sd_eff_w_fe
    interval = norm.interval(0.95, loc=avg, scale=se)
    convert = np.exp if measure in ("RR", "HR", "OR") else lambda x: x
    expected = {
        "estimate": convert(avg),
        "se": se,
        "low": convert(interval[0]),
        "high": convert(interval[1]),
        "weights": 100 * w / w.sum(),
        "tau2": t,
        "Q": sm.q,
        "I2": max(0, sm.i2) * 100,
    }
    baseline = (
        "SciPy REML and statsmodels Q" if method == "REML" else "statsmodels " + method
    )
    check(baseline, actual, expected, 2e-6 if method in ("REML", "PM") else 1e-8)


def main():
    for i in range(300):
        k = int(rng.integers(3, 20))
        measure = ["RR", "OR", "HR", "MD", "IV", "SMD", "RD"][i % 7]
        y = rng.normal(0.05, 0.25, k)
        if measure == "RD":
            y = np.clip(y, -0.9, 0.9)
        se = rng.uniform(0.13, 0.30, k)
        rows = [
            {"effect": np.exp(x) if measure in ("RR", "OR", "HR") else x, "se": s}
            for x, s in zip(y, se)
        ]
        for method in ("fixed", "DL", "PM", "REML"):
            compare_iv(measure, rows, y, se**2, method)
    for i in range(120):
        k = int(rng.integers(3, 16))
        a, b, c, d = rng.integers(1, 150, size=(4, k))
        n1, n0 = a + b, c + d
        rows = [
            {"a": int(x), "n1": int(y), "c": int(z), "n0": int(w)}
            for x, y, z, w in zip(a, n1, c, n0)
        ]
        for measure in ("RR", "RD", "OR"):
            y, v = effectsize_2proportions(a, n1, c, n0, statistic=measure.lower())
            compare_iv(measure, rows, y, v, "fixed")
        sm = StratifiedTable(np.array([[a, b], [c, d]], dtype=float))
        low, high = sm.oddsratio_pooled_confint()
        check(
            "statsmodels MH OR",
            pool(rows, "OR", "MH"),
            {
                "estimate": sm.oddsratio_pooled,
                "se": sm.logodds_pooled_se,
                "low": low,
                "high": high,
            },
            1e-9,
        )
        check(
            "statsmodels MH RR point",
            pool(rows, "RR", "MH"),
            {"estimate": sm.riskratio_pooled},
            1e-9,
        )
    print(
        json.dumps(
            {
                "seed": 20261216,
                "fits": n,
                "numpy": np.__version__,
                "scipy": scipy.__version__,
                "statsmodels": statsmodels.__version__,
                "max_absolute_errors": stats,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
