"""Single-outcome, independent-study meta-analysis with normal 95% intervals."""

import re
from decimal import Decimal, DecimalException
from math import erfc, exp, fsum, isfinite, log, sqrt
from statistics import NormalDist

Z = NormalDist().inv_cdf(0.975)
RATIOS = {"RR", "OR", "HR"}
COUNTS = ("a", "n1", "c", "n0")
METHODS = {
    "FIXED": "fixed",
    "FE": "fixed",
    "DL": "DL",
    "PM": "PM",
    "REML": "REML",
    "MH": "MH",
}


def _num(r, field, count=False):
    raw = r.get(field)
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str, Decimal)):
        raise ValueError(f"Missing or invalid {field}")  # noqa: TRY004 - validation failures use one ValueError contract
    literal = str(raw).strip()
    if len(literal) > 80 or not re.fullmatch(
        r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,4})?", literal
    ):
        raise ValueError(f"Invalid numeric literal in {field}")
    try:
        d = Decimal(literal)
    except (DecimalException, ValueError) as exc:
        raise ValueError(f"Missing or invalid {field}") from exc
    if (
        not d.is_finite()
        or d.copy_abs() > 10**12
        or (d and d.copy_abs() < Decimal("1e-12"))
    ):
        raise ValueError(f"{field} outside numerical range")
    if count and (d < 0 or d != int(d)):
        raise ValueError(f"Invalid {field} count")
    return float(d)


def _binary(r, measure, mh):
    a, n, c, m = [_num(r, k, True) for k in COUNTS]
    b, d = n - a, m - c
    if n <= 0 or m <= 0 or min(b, d) < 0:
        raise ValueError("Event counts must fit positive arm sizes")
    raw = (a, b, c, d, n, m, n + m)
    if a + c == 0 or b + d == 0:
        raise ValueError(
            "Both arms have no events or all events. Resolve inclusion policy first."
        )
    sparse = min(a, b, c, d) == 0
    if sparse:
        if not mh:
            raise ValueError(
                "Zero cell in inverse-variance analysis. Supply documented effect and SE."
            )
        a, b, c, d, n, m = a + 0.5, b + 0.5, c + 0.5, d + 0.5, n + 1, m + 1
    if measure == "OR":
        y, v = log(a * d / (b * c)), 1 / a + 1 / b + 1 / c + 1 / d
    elif measure == "RR":
        y, v = log((a / n) / (c / m)), b / (a * n) + d / (c * m)
    else:
        y, v = a / n - c / m, a * b / n**3 + c * d / m**3
    return y, v, raw, sparse


def _mh(arms, measure):
    if measure == "RD":
        weights = [n * m / t for a, b, c, d, n, m, t in arms]
        denominator = fsum(weights)
        estimate = (
            fsum((a * m - c * n) / t for a, b, c, d, n, m, t in arms) / denominator
        )
        variance = (
            fsum(
                estimate
                * (c * (n / t) ** 2 - a * (m / t) ** 2 + n * m * (m - n) / (2 * t * t))
                + (a * d + c * b) / (2 * t)
                for a, b, c, d, n, m, t in arms
            )
            / denominator**2
        )
        return estimate, variance, weights
    if measure == "RR":
        R = fsum(a * m / t for a, b, c, d, n, m, t in arms)
        weights = [c * n / t for a, b, c, d, n, m, t in arms]
        S = fsum(weights)
        if min(R, S) <= 0:
            raise ValueError("Undefined pooled MH risk ratio")
        variance = fsum(
            (a * n * d + c * m * b) / (t * t) for a, b, c, d, n, m, t in arms
        ) / (R * S)
    else:
        r = [a * d / t for a, b, c, d, n, m, t in arms]
        weights = [b * c / t for a, b, c, d, n, m, t in arms]
        R, S = fsum(r), fsum(weights)
        if min(R, S) <= 0:
            raise ValueError("Undefined pooled MH odds ratio")
        variance = fsum(
            ((a + d) / t / R + (b + c) / t / S) * (ri / R + si / S) / 2
            for (a, b, c, d, n, m, t), ri, si in zip(arms, r, weights)
        )
    return log(R / S), variance, weights


def _fit(y, v, tau):
    w = [1 / (vi + tau) for vi in v]
    total = fsum(w)
    center = fsum(x * wi for x, wi in zip(y, w)) / total
    q = fsum(wi * (x - center) ** 2 for x, wi in zip(y, w))
    return center, 1 / total, w, q


def _root(f, lo, hi):
    for _ in range(120):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            return mid
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    raise ValueError("Variance fit failed to converge")


def _tau(y, v, method, q, w):
    df = len(y) - 1
    if method in ("fixed", "MH"):
        return 0.0
    if method == "DL":
        s = fsum(w)
        c = fsum(wi * (1 - wi / s) for wi in w)
        return max(0.0, (q - df) / c)
    spread = (max(y) - min(y)) ** 2
    if not spread:
        return 0.0
    if method == "PM":
        if q <= df:
            return 0.0
        return _root(lambda t: _fit(y, v, t)[3] - df, 0.0, spread * 2)

    # REML: bracket positive-to-negative score crossings; include the zero boundary.
    def score(t):
        mu, _, wt, _ = _fit(y, v, t)
        s = fsum(wt)
        return fsum((wi * (x - mu)) ** 2 - wi * (1 - wi / s) for x, wi in zip(y, wt))

    def loss(t):
        _, var, _, qt = _fit(y, v, t)
        return fsum(log(vi + t) for vi in v) - log(var) + qt

    candidates = [0.0]
    lo = 0.0
    hi = min(v) * 0.25
    last = score(lo)
    while hi <= max(max(v), spread) * 32:
        val = score(hi)
        if last > 0 and val <= 0:
            candidates.append(_root(score, lo, hi))
        lo, last = hi, val
        hi *= 1.5
    if last > 0:
        raise ValueError("REML maximum not bracketed")
    return min(candidates, key=loss)


def pool(rows, measure, method):
    """Pool a nonempty series on the declared scale. Raise ValueError on unsafe input."""
    if not isinstance(rows, (list, tuple)) or not rows or len(rows) > 10000:
        raise ValueError("Supply 1–10000 independent contrasts")
    measure = str(measure).upper().strip()
    method = METHODS.get(str(method).strip().upper())
    if measure not in RATIOS | {"RD", "MD", "SMD", "IV"} or not method:
        raise ValueError("Unknown measure or method")
    k = len(rows)
    if k < 2 and method not in ("fixed", "MH"):
        raise ValueError("Random effects require at least two studies")
    y, v, arms, notes = [], [], [], []
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise ValueError("Expected a row dictionary")  # noqa: TRY004 - validation failures use one ValueError contract
        if any(r.get(f) not in ("", None) for f in COUNTS):
            if measure not in {"RD", "RR", "OR"} or any(
                r.get(f) not in ("", None) for f in ("effect", "se")
            ):
                raise ValueError(
                    "Use either binary counts or compatible estimates, never both"
                )
            eff, var, arm, sparse = _binary(r, measure, method == "MH")
            arms.append(arm)
            if sparse:
                notes.append(
                    f"Row {i} sparse. Added 0.5 to each cell only for heterogeneity."
                )
        else:
            eff, se = _num(r, "effect"), _num(r, "se")
            if (
                se <= 0
                or (measure in RATIOS and eff <= 0)
                or (measure == "RD" and abs(eff) > 1)
            ):
                raise ValueError("Invalid estimate or SE on declared scale")
            if measure in RATIOS:
                eff = log(eff)
            var = se**2
        y.append(eff)
        v.append(var)
    if (arms and len(arms) != k) or (method == "MH" and not arms):
        raise ValueError("Mixed row formats or missing MH counts")
    if max(v) / min(v) > 1e12:
        raise ValueError("Variance range too wide for reliable fit")
    estimate, var, w, q = _fit(y, v, 0.0)
    tau = _tau(y, v, method, q, w)
    if method == "MH":
        estimate, var, w = _mh(arms, measure)
        q = fsum((yi - estimate) ** 2 / vi for yi, vi in zip(y, v))
    elif tau:
        estimate, var, w, _ = _fit(y, v, tau)
    if not var > 0 or not isfinite(var):
        raise ValueError("Undefined pooled variance")
    se = sqrt(var)

    def natural(x):
        if measure in RATIOS:
            if not -700 < x < 700:
                raise ValueError("Ratio interval outside stable range")
            return exp(x)
        return x

    sw = fsum(w)
    if k == 1:
        notes.append(
            "Single contrast. Heterogeneity is not estimable. Q and I2 use zero by convention."
        )
        q = 0.0
    return {
        "estimate": natural(estimate),
        "low": natural(estimate - Z * se),
        "high": natural(estimate + Z * se),
        "weights": [100 * wi / sw for wi in w],
        "I2": 100 * max(0.0, 1 - (k - 1) / q) if q else 0.0,
        "tau2": tau,
        "Q": q,
        "se": se,
        "p": erfc(abs(estimate / se) / sqrt(2)),
        "k": k,
        "measure": measure,
        "method": method,
        "notes": notes,
    }
