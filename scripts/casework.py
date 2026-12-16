"""Separate claims about inclusion from model fits and from reviewer notes."""

import json, re, math
from discover import sha, now
from gate import evaluate


def classify(e):
    if any(
        type(e[k]) != bool
        for k in (
            "included",
            "excluded",
            "conflict",
            "probable",
            "possible",
            "doi_match",
        )
        if k in e
    ):
        raise ValueError("Evidence flags must be JSON booleans")
    if (
        (e.get("included") and (e.get("possible") or e.get("probable")))
        or e.get("conflict")
        or (
            e.get("excluded")
            and any(e.get(k) for k in ("included", "probable", "possible"))
        )
    ):
        return "Contradicted"
    if e.get("excluded"):
        return "Explicitly excluded" if e.get("locator", "").strip() else "Unresolved"
    if e.get("included"):
        return "Confirmed inclusion" if e.get("locator", "").strip() else "Unresolved"
    if e.get("probable"):
        return "Probable inclusion"
    if e.get("possible"):
        return "Possible inclusion"
    return "Citation only" if e.get("doi_match", True) else "Unresolved"


def dump(d):
    return json.dumps(d, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)


def validate(x):
    if isinstance(x, list):
        if len(x) > 5000:
            raise ValueError("List exceeds case budget")
        for v in x:
            validate(v)
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("__proto__", "constructor", "prototype"):
                raise ValueError("Reserved key")
            validate(v)
    if isinstance(x, str) and len(x) > 20000:
        raise ValueError("Text field exceeds budget")
    if type(x) in (float, int) and not math.isfinite(x):
        raise ValueError("Nonfinite number")


def key(x):
    if (
        not isinstance(x, str)
        or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", x)
        or x in ("constructor", "__proto__", "prototype")
    ):
        raise ValueError("Invalid local identifier")
    return x


def investigate(data):
    validate(data)
    if not isinstance(data["title"], str) or not data["title"].strip():
        raise ValueError("Supply a case title")
    if "synthetic" in data and type(data["synthetic"]) != bool:
        raise ValueError("Synthetic must be a boolean")
    pubs = {}
    identifiers = {}
    for p in data["publications"]:
        i = key(p["id"])
        if i in pubs or not p["title"].strip():
            raise ValueError("Duplicate publication ID or empty title")
        for field in ("doi", "pmid", "pmcid"):
            v = str(p.get(field) or "").lower().strip().removeprefix("https://doi.org/")
            if v:
                if (field, v) in identifiers:
                    raise ValueError(
                        "Merge duplicate " + field + " records before proceeding"
                    )
                identifiers[field, v] = i
        pubs[i] = dict(
            dict(
                kind="Article",
                year="",
                doi="",
                status="Unverified",
                authors="",
                source="",
            ),
            **p,
        )
    if data["seed"] not in pubs:
        raise ValueError("Unknown seed")
    claims = []
    bypair = {}
    for e in data.get("citations", []):
        a, b = e["from"], e["to"]
        if a not in pubs or b not in pubs or a == b:
            raise ValueError("Broken citation endpoint")
        c = dict(
            dict(
                reason="Inspect the source.",
                locator="",
                next="Verify study, outcome and population.",
            ),
            **e,
        )
        c["classification"] = classify(e)
        bypair.setdefault((a, b), []).append(c)
        claims.append(c)
    results = []
    ids = set()
    if sum(len(a.get("rows", [])) for a in data.get("analyses", [])) > 2500:
        raise ValueError("Split cases larger than 2,500 observations")
    if len(data.get("analyses", [])) > 100:
        raise ValueError("Split into cases of at most 100 analyses")
    for a in data.get("analyses", []):
        aid = key(a["id"])
        if aid in pubs or aid in ids or a["publication"] not in pubs:
            raise ValueError("Duplicate analysis or unknown publication")
        ids.add(aid)
        rows = []
        blocks = []
        populations = set()
        if not a.get("locator", "").strip() or not a.get("outcome", "").strip():
            blocks.append("Locate published analysis and outcome.")
        if set(a) - set(
            "id publication outcome locator measure method published decimals rows confidence interval dependent cluster multi_arm adjustment ambiguous correction subgroup_overlap".split()
        ):
            blocks.append("Check unrecognized analysis settings.")
        review = pubs[a["publication"]]
        if (
            review.get("status")
            in ("Retracted", "Retraction notice", "Disputed", "Expression of concern")
            or not review.get("source", "").strip()
        ):
            blocks.append("Resolve source and standing of the review.")
        if pubs[a["publication"]].get("conflict") or pubs[a["publication"]].get(
            "superseded"
        ):
            blocks.append("Resolve review version before refitting.")
        seen_rows = set()
        for row in a.get("rows", []):
            r = dict(row)
            p = pubs[r["publication"]]
            if set(r) - set(
                "study publication label locator affected effect se n a c n1 n0 dependent ambiguous".split()
            ):
                blocks.append("Check unrecognized row settings.")
            r.pop("plot_effect", None)
            r.pop("plot_se", None)
            seen_rows.add((p["id"], r["study"]))
            if p["id"] == a["publication"]:
                raise ValueError("Analysis cannot cite itself as a study")
            r.setdefault("label", r["study"])
            population = (p.get("trial") or p["id"]).strip().casefold()
            if population in populations:
                blocks.append(
                    "Multiple rows from one publication or trial. Resolve dependence."
                )
            populations.add(population)
            match = [
                c
                for c in bypair.get((a["publication"], p["id"]), [])
                if c.get("analysis") in (None, aid)
            ]
            specific = [
                c
                for c in match
                if c.get("analysis") == aid
                and c.get("study") == r["study"]
                and c["classification"] == "Confirmed inclusion"
                and c.get("reason", "").strip() not in ("", "Inspect the source.")
            ]
            if len(specific) != 1 or any(
                c["classification"] in ("Contradicted", "Explicitly excluded")
                for c in match
            ):
                blocks.append("Verify inclusion and source mapping for " + r["study"])
            if p.get("kind", "").casefold() in (
                "notice",
                "retraction notice",
                "correction",
                "erratum",
            ) or any(
                f in p.get("flags", []) for f in ("Retraction notice", "Reinstated")
            ):
                blocks.append("Verify report type for " + p["id"])
            if (
                p.get("status")
                not in ("Retracted", "Unflagged", "Unverified", "Active", "Published")
                or not p.get("source", "").strip()
                or (
                    "Retracted" in p.get("flags", []) and p.get("status") != "Retracted"
                )
            ):
                blocks.append("Check status and source for " + p["id"])
            if (
                p.get("conflict")
                or p.get("superseded")
                or p.get("status") in ("Retraction notice", "Reinstated", "Disputed")
            ):
                blocks.append("Resolve publication status or version for " + p["id"])
            if p.get("status") == "Retracted":
                if not (
                    r.get("affected") is True
                    and p.get("source", "").strip()
                    and p.get("notice", "").strip()
                ):
                    blocks.append(
                        "Check retraction notice and proposed removal for " + p["id"]
                    )
            elif r.get("affected") is True:
                blocks.append("No supported retraction for " + p["id"])
            if "a" in r:
                from pooling import _binary

                try:
                    y, v, _, _ = _binary(r, a["measure"], a["method"] == "MH")
                    r["plot_effect"] = (
                        math.exp(y) if a["measure"] in ("RR", "OR") else y
                    )
                    r["plot_se"] = math.sqrt(v)
                except (ValueError, ArithmeticError, TypeError, KeyError):
                    pass
            rows.append(r)
        if any(
            c.get("analysis") == aid
            and c["classification"] == "Confirmed inclusion"
            and (
                c["from"] != a["publication"]
                or (c["to"], c.get("study")) not in seen_rows
            )
            for c in claims
        ):
            blocks.append("Confirmed input absent from the supplied study table.")
        plan = dict(a, rows=rows, block=" ".join(dict.fromkeys(blocks)))
        fit = evaluate(plan)
        results.append(dict(plan, **fit))
    if any(c.get("analysis") and c["analysis"] not in ids for c in claims):
        raise ValueError("Unknown analysis on citation")
    core = dict(
        title=data["title"],
        synthetic=data.get("synthetic") is True,
        seed=data["seed"],
        publications=list(pubs.values()),
        citations=claims,
        analyses=results,
        sources=data.get("sources", []),
        warnings=data.get("warnings", []),
        version="0.1.0",
    )
    core["snapshot"] = sha(dump(core).encode())
    core["events"] = [
        dict(
            when=now(),
            event="screen",
            citations=len({(e["from"], e["to"]) for e in claims}),
            evidence_links=len(claims),
            publications=len(pubs),
        )
    ] + [
        dict(
            when=now(),
            event="reproduce",
            analysis=a["id"],
            state=a["state"],
            reason=a["reason"],
        )
        for a in results
    ]
    core["reviews"] = []
    return core


def attach_screen(raw, screen):
    """Join a curated trial packet to a stored downstream screen without matching on titles."""
    if raw.get("synthetic") or screen.get("synthetic"):
        raise ValueError("Use public evidence only for this join")
    index = {p["id"]: p for p in screen["publications"]}
    planned = {p["id"]: p for p in raw["publications"]}
    seed = planned[raw["seed"]]
    trial = index[screen["seed"]]
    if (
        not seed.get("doi")
        or seed["doi"].casefold() != trial["doi"].casefold()
        or trial["status"] != "Retracted"
        or seed["status"] != "Retracted"
    ):
        raise ValueError("Trial DOI or status mismatch")
    if seed.get("pmid") and trial["id"] != "MED-" + str(seed["pmid"]):
        raise ValueError("Trial PMID mismatch")
    notices = [
        str(x["id"])
        for x in trial.get("updates", [])
        if x.get("type") == "Retraction in" and x.get("source") == "MED" and x.get("id")
    ]
    if not any(
        seed.get("notice", "").rstrip("/") == f"https://pubmed.ncbi.nlm.nih.gov/{i}"
        for i in notices
    ):
        raise ValueError("Public notice ID does not corroborate the packet")
    mapping = {trial["id"]: seed["id"]}
    for p in planned.values():
        mid = "MED-" + str(p.get("pmid", ""))
        if mid in index:
            if (
                index[mid].get("doi")
                and index[mid]["doi"].casefold() != p.get("doi", "").casefold()
            ):
                raise ValueError("DOI mismatch on shared PMID")
            if mid in mapping and mapping[mid] != p["id"]:
                raise ValueError("Conflicting PMID")
            mapping[mid] = p["id"]
    downstream = {
        mapping[e["from"]]
        for e in screen["citations"]
        if e["to"] == trial["id"] and e["from"] in mapping
    }
    if not raw["analyses"] or any(
        a["publication"] not in downstream for a in raw["analyses"]
    ):
        raise ValueError(
            "Need a direct indexed citation by each review. Check coverage and PMID."
        )
    for a in raw["analyses"]:
        if not any(
            r["publication"] == seed["id"] and r.get("affected") is True
            for r in a["rows"]
        ):
            raise ValueError(
                "Screened trial is not an identified removal in this analysis"
            )
    for p in index.values():
        if p["id"] in mapping:
            planned[mapping[p["id"]]]["index_source"] = p["source"]
        else:
            raw["publications"].append(p)
    for e in screen["citations"]:
        raw["citations"].append(
            {
                "from": mapping.get(e["from"], e["from"]),
                "to": mapping.get(e["to"], e["to"]),
                "locator": e["locator"],
                "reason": "Indexed citation. See separate row evidence for any numerical contribution.",
            }
        )
    raw.setdefault("warnings", []).extend(
        screen["warnings"]
        + [
            "PMID-linked public snapshot. Only explicitly extracted panels were investigated."
        ]
    )
    raw["sources"].extend(screen["sources"])
    raw["sources"].append(dict(role="screen", snapshot=screen["snapshot"]))
