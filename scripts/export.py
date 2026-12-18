"""Private case bundle, manifest and replay."""

import csv, json, tempfile, shutil
from pathlib import Path
from casework import investigate, dump
from discover import sha
from replay import agrees
from gate import PASS

ROOT = Path(__file__).resolve().parents[1]


def unique(items):
    d = dict(items)
    if len(d) != len(items):
        raise ValueError("Duplicate JSON keys")
    return d


def read(p):
    if p.is_symlink() or not p.is_file() or p.stat().st_size > 24000000:
        raise ValueError("Require regular file under 24 MB")
    return p.read_bytes()


def load(p):
    return json.loads(read(p), object_pairs_hook=unique)


def cell(v):
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, (list, dict)):
        v = json.dumps(v, ensure_ascii=False)
    if isinstance(v, str) and v.lstrip().startswith(
        ("=", "-", "+", "@", "＝", "＋", "－", "＠")
    ):
        return "'" + v
    return v


def table(path, rows, header):
    keys = list(dict.fromkeys(header.split() + [k for r in rows for k in r]))
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([cell(x) for x in keys])
        for r in rows:
            writer.writerow([cell(r.get(k, "")) for k in keys])


def write(p, v):
    p.write_text(
        v if isinstance(v, str) else dump(v) + "\n", encoding="utf8", newline="\n"
    )


def safe(s):
    return "".join(
        c if c.isalnum() or c in " .,·" else "&#" + str(ord(c)) + ";"
        for c in " ".join(str(s).split())
    )


def next_step(a):
    if a["state"] not in PASS:
        return "Verify the plotted counts, interval and declared model against the original publication."
    if "Fewer than two" in a["reason"]:
        return "Inspect the remaining contrast individually. A pooled estimate requires at least two studies."
    return "Reconcile publication identities, notice and inclusion evidence."


def markdown(d):
    lines = [
        "# " + safe(d["title"]),
        "Synthetic demonstration" if d["synthetic"] else "Evidence review",
        f"{len(d['publications'])} publications · {len(set((e['from'], e['to']) for e in d['citations']))} citation pairs",
        "Check original records before acting. Inclusion labels reflect supplied extractions.",
    ]
    lines.extend(safe(x) for x in d["warnings"])
    for a in d["analyses"]:
        lines += [
            "## " + safe(a["outcome"]),
            safe(a["publication"])
            + " · "
            + safe(a["locator"])
            + " · "
            + safe(a["measure"])
            + " · "
            + safe(a["method"]),
            a["state"] + ". " + safe(a["reason"]),
        ]
        pub = a.get("published") or {}
        if all(k in pub for k in ("estimate", "low", "high")):
            lines.append(
                "Published "
                + safe(pub["estimate"])
                + " (95% CI "
                + safe(pub["low"])
                + " to "
                + safe(pub["high"])
                + ")"
            )
        for k in ("original", "revised"):
            f = a[k]
            label = (
                "Attempted fit"
                if k == "original" and a["state"] not in PASS
                else k.title()
            )
            if f:
                lines.append(
                    f"{label} {f['estimate']:.6g} (95% CI {f['low']:.6g} to {f['high']:.6g})"
                )
        if a["impact"]:
            impact = a["impact"]
            lines.append(
                f"Removed {impact['weight_pct']:.2f}% of original weight. {impact['remaining']} studies remain."
            )
        else:
            lines.append("Revised estimate withheld. " + next_step(a))
    lines += ["## Sources"] + [
        safe(p["id"]) + " · " + safe(p["title"]) + " · " + safe(p["source"])
        for p in d["publications"]
    ]
    return "\n\n".join(lines) + "\n"


def manifest(folder):
    files = {}
    for p in folder.rglob("*"):
        if p.is_symlink():
            raise ValueError("Symlink in case")
        if (
            p.is_file()
            and p != folder / "checksums.json"
            and "__pycache__" not in p.relative_to(folder).parts
        ):
            files[p.relative_to(folder).as_posix()] = sha(read(p))
    return files


def resume(folder):
    if folder.is_symlink() or manifest(folder) != load(folder / "checksums.json"):
        raise ValueError("Case changed. Rebuild from original evidence.")
    d = load(folder / "investigation.json")
    raw = load(folder / "reproduction/inputs/case.json")
    for k, v in investigate(raw).items():
        if k not in ("events", "reviews") and not agrees(d[k], v):
            raise ValueError("Evidence, results or method changed. Rebuild.")
    return raw, d


def export(folder, raw, d):
    folder.mkdir(mode=0o700)
    write(folder / "investigation.json", d)
    write(folder / "report.md", markdown(d))
    s = dump(d).replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")
    write(
        folder / "report.html",
        (ROOT / "templates/report.html")
        .read_text(encoding="utf8")
        .replace("__DATA__", s),
    )
    write(folder / "events.jsonl", "".join(json.dumps(x) + "\n" for x in d["events"]))
    write(folder / "sources.json", d["sources"])
    pubs, edges, aa = d["publications"], d["citations"], d["analyses"]
    table(folder / "publications.csv", pubs, "id title status doi source")
    table(folder / "citations.csv", edges, "from to classification")
    table(
        folder / "evidence.csv",
        edges,
        "analysis study locator reason classification next",
    )
    table(
        folder / "analyses.csv",
        [
            {k: v for k, v in a.items() if k not in ("rows", "influence", "impact")}
            for a in aa
        ],
        "id outcome method state",
    )
    obs = [
        dict(
            {k: v for k, v in r.items() if k not in ("plot_effect", "plot_se")},
            analysis=a["id"],
        )
        for a in aa
        for r in a["rows"]
    ]
    table(
        folder / "observations.csv", obs, "analysis study publication locator affected"
    )
    table(
        folder / "studies.csv",
        [
            dict(
                analysis=r["analysis"],
                study=r["study"],
                publication=r["publication"],
                label=r["label"],
            )
            for r in obs
        ],
        "analysis study publication label",
    )
    table(
        folder / "impact.csv",
        [
            dict(
                a["impact"],
                analysis=a["id"],
                original=a["original"]["estimate"],
                revised=a["revised"]["estimate"],
            )
            for a in aa
            if a["impact"]
        ],
        "analysis original revised change",
    )
    gaps = [
        e
        for e in edges
        if e["classification"] not in ("Confirmed inclusion", "Explicitly excluded")
    ] + [
        dict(analysis=a["id"], reason=a["reason"], next=next_step(a))
        for a in aa
        if not a["impact"]
    ]
    table(folder / "unresolved.csv", gaps, "analysis reason next")
    rep = folder / "reproduction"
    for x in ["inputs", "scripts", "results"]:
        (rep / x).mkdir(parents=True)
    write(rep / "inputs/case.json", raw)
    write(rep / "results/analyses.json", aa)
    for name in ("casework", "gate", "pooling", "discover", "replay"):
        shutil.copyfile(ROOT / f"scripts/{name}.py", rep / f"scripts/{name}.py")
    write(
        rep / "README.md",
        "# Replay\n\nRun python3 -B scripts/replay.py from this directory after checking the code against a trusted distribution. Requires Python 3.10+. This reruns analysis and exclusion checks using normalized inputs. It cannot authenticate the original publications. Never execute code from untrusted cases.\n",
    )
    write(folder / "checksums.json", manifest(folder))


def publish(out, raw, d):
    path = Path(out).absolute()
    if path.exists() or path.is_symlink():
        raise ValueError("Use a fresh output path")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as t:
        staged = Path(t) / "case"
        export(staged, raw, d)
        resume(staged)
        staged.rename(path)
    return summary(d)


def summary(d):
    return dict(
        snapshot=d["snapshot"],
        publications=len(d["publications"]),
        citations=len({(e["from"], e["to"]) for e in d["citations"]}),
        evidence_links=len(d["citations"]),
        withheld=[
            a["id"] + " — " + a["state"] + " — " + a["reason"]
            for a in d["analyses"]
            if a["revised"] is None
        ],
        warnings=d["warnings"],
        reviews=len(d["reviews"]),
        analyses=[
            dict(
                id=a["id"],
                state=a["state"],
                original=round(a["original"]["estimate"], 4)
                if a["state"] in PASS
                else None,
                attempted=round(a["original"]["estimate"], 4)
                if a["original"] and a["state"] not in PASS
                else None,
                revised=a["revised"] and round(a["revised"]["estimate"], 4),
                reason=a["reason"],
            )
            for a in d["analyses"]
        ],
    )
