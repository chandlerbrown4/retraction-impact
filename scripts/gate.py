"""Numerical eligibility only. Citation and source eligibility live in casework.py."""

import math
from decimal import Decimal
from pooling import pool

PASS = {"Reproduced", "Reproduced within published rounding"}
RATIOS = {"RR", "OR", "HR"}
KEYS = ("estimate", "low", "high")


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def compare(value, reported, places):
    if not number(reported) or type(places) != int or not 0 <= places <= 10:
        raise ValueError("Supply the printed value and decimal places")
    if Decimal(str(reported)).normalize().as_tuple().exponent < -places:
        raise ValueError("Reported precision conflicts with supplied decimal places")
    # Symmetric interval including exact midpoint ties. No searching over model options.
    if abs(value - reported) <= min(1e-13, 10 ** (-places) / 100):
        return 0
    return (
        1
        if abs(Decimal(str(value)) - Decimal(str(reported)))
        <= Decimal("0.5").scaleb(-places)
        else 2
    )


def evaluate(a):
    out = dict(original=None, revised=None, impact=None, influence=[])

    def stop(state, reason):
        return dict(out, state=state, reason=reason)

    try:
        rows = a.get("rows", [])
        measure, method = a.get("measure"), a.get("method")
        if measure not in ["RR", "OR", "HR", "MD", "SMD", "RD", "IV"] or method not in [
            "fixed",
            "DL",
            "PM",
            "REML",
            "MH",
        ]:
            return stop(
                "Unsupported methodology",
                "Supply a supported measure and prespecified model.",
            )
        if (
            any(
                k in a and a[k] not in (None, False, "")
                for k in (
                    "dependent",
                    "cluster",
                    "multi_arm",
                    "adjustment",
                    "ambiguous",
                    "correction",
                    "subgroup_overlap",
                )
            )
            or a.get("confidence", 0.95) != 0.95
            or a.get("interval", "z") != "z"
        ):
            return stop(
                "Methodologically ambiguous",
                "Resolve dependence, adjustments or interval method before fitting.",
            )
        if len(rows) < 2 or len(rows) > 500:
            return stop("Insufficient data", "Supply 2–500 independent study rows.")
        identities = set()
        for r in rows:
            if any(not number(r[k]) for k in ("effect", "se") if k in r):
                raise ValueError("Require finite numeric effect and SE")
            if (
                not all(
                    isinstance(r.get(k), str) and r[k].strip()
                    for k in ("study", "locator")
                )
                or type(r.get("affected")) != bool
            ):
                raise ValueError(
                    "Each study needs a row locator and explicit removal flag."
                )
            key = r["study"].casefold().strip()
            if key in identities or r.get("dependent") or r.get("ambiguous"):
                return stop(
                    "Methodologically ambiguous",
                    "Duplicate or dependent study. Resolve shared populations.",
                )
            identities.add(key)
            if any(k in r for k in ("a", "n1", "c", "n0")):
                if (
                    not all(type(r.get(k)) == int for k in ("a", "n1", "c", "n0"))
                    or r.get("n", r["n1"] + r["n0"]) != r["n1"] + r["n0"]
                ):
                    raise ValueError(
                        "Supply consistent integer arm sizes and event counts"
                    )
            if "n" in r and (type(r["n"]) != int or r["n"] < 1 or r["n"] > 10**10):
                raise ValueError("Invalid participant count")
        pub = a.get("published") or {}
        if not all(number(pub.get(k)) for k in KEYS):
            return stop(
                "Insufficient data",
                "Need a published point estimate and both 95% confidence limits.",
            )
        if not pub["low"] <= pub["estimate"] <= pub["high"] or (
            measure in RATIOS and pub["estimate"] <= 0
        ):
            raise ValueError("Invalid published interval")
        fit = lambda data: pool(data, measure, method)
        original = fit(rows)
        out["original"] = original
        precision = a["decimals"]

        def check(k, x, y):
            return compare(
                x, y, precision[k] if isinstance(precision, dict) else precision
            )

        differences = {
            k: check(k, original[k], pub[k])
            for k in pub
            if k in (*KEYS, "Q", "I2", "tau2", "se", "p")
        }
        unknown = set(pub) - set(differences) - {"weights", "k"}
        if unknown:
            return stop(
                "Partially reproduced",
                "Unverified published fields: " + ", ".join(sorted(unknown)),
            )
        if "k" in pub and type(pub["k"]) != int:
            raise ValueError("Invalid published study count")
        if "weights" in pub:
            if len(pub["weights"]) != len(rows):
                raise ValueError("Published weights must align with each study")
            differences["weights"] = max(
                check("weights", x, y)
                for x, y in zip(original["weights"], pub["weights"])
            )
        if "k" in pub and pub["k"] != len(rows):
            differences["k"] = 2
        failed = sorted(k for k, v in differences.items() if v == 2)
        if failed:
            return stop(
                "Failed reproduction",
                "Outside declared tolerance: "
                + ", ".join(failed)
                + ". Check extraction, weights and model.",
            )
        state = (
            "Reproduced within published rounding"
            if any(differences.values())
            else "Reproduced"
        )
        if a.get("block"):
            return stop(state, "Removal withheld. " + a["block"])
        remaining = [r for r in rows if not r["affected"]]
        removed = [r for r in rows if r["affected"]]
        if not removed or len(remaining) < 2:
            return stop(
                state,
                "No eligible removals."
                if not removed
                else "Fewer than two independent studies remain.",
            )
        updated = fit(remaining)
        x, y = original["estimate"], updated["estimate"]
        null = 1 if measure in RATIOS else 0
        sig = lambda f: f["low"] > null or f["high"] < null
        counts = [r.get("n", r.get("n1", 0) + r.get("n0", 0)) for r in removed]
        impact = dict(
            change=y - x,
            relative_pct=(y - x) / abs(x) * 100 if x else None,
            weight_pct=sum(
                w for r, w in zip(rows, original["weights"]) if r["affected"]
            ),
            removed_n=sum(counts) if all(counts) else None,
            direction_changed=(x - null) * (y - null) < 0,
            significance_changed=sig(original) != sig(updated),
            remaining=len(remaining),
            delta_I2=updated["I2"] - original["I2"],
            delta_tau2=updated["tau2"] - original["tau2"],
        )
        if len(rows) <= 40:
            for i, row in enumerate(rows):
                try:
                    alt = fit(rows[:i] + rows[i + 1 :])
                    out["influence"].append(
                        dict(study=row["study"], **{k: alt[k] for k in KEYS})
                    )
                except (ValueError, ArithmeticError):
                    continue
        out.update(revised=updated, impact=impact)
        return stop(
            state,
            "Baseline checks passed. Refit uses the same model after specified exclusions.",
        )
    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError) as exc:
        return stop(
            "Insufficient data" if not out["original"] else "Partially reproduced",
            "Check inputs or model: " + str(exc)[:200],
        )
