"""Investigate retractions locally. Only discover, screen and lookup query public identifiers."""

import argparse, csv, json, sys, time, io
from pathlib import Path
from casework import investigate, dump, attach_screen
from discover import Client, discover, resolve, screen, scan, sha, now
from export import ROOT, read, load, unique, resume, summary, publish


def merge_rows(raw, path):
    index = {a["id"]: a for a in raw["analyses"]}
    b = read(path)
    rd = csv.DictReader(io.StringIO(b.decode("utf-8-sig")), strict=True)
    if not rd.fieldnames or len(set(rd.fieldnames)) != len(rd.fieldnames):
        raise ValueError("Invalid CSV header")
    for r in rd:
        if None in r or None in r.values():
            raise ValueError("Invalid CSV width")
        r = {k: v.strip() for k, v in r.items() if v.strip()}
        target = index[r.pop("analysis")]
        # Legacy count exports included derived display columns. Always recompute.
        for column in ("plot_effect", "plot_se"):
            r.pop(column, None)
        r["affected"] = r.get("affected", "").casefold()
        if r["affected"] not in ("true", "false"):
            raise ValueError("Use true or false")
        r["affected"] = r["affected"] == "true"
        for k in ("a", "n1", "c", "n0", "n"):
            if k in r:
                r[k] = int(r[k])
        for k in ("effect", "se"):
            if k in r:
                r[k] = float(r[k])
        target.setdefault("rows", []).append(r)
    raw.setdefault("sources", []).append(
        dict(file=path.name, sha256=sha(b), role="observations")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in (
        "demo",
        "run",
        "resume",
        "trace",
        "review",
        "discover",
        "lookup",
        "screen",
        "scan",
        "recheck",
    ):
        p = sub.add_parser(name)
        if name in ("run", "scan", "screen"):
            p.add_argument("file", type=Path)
        if name == "run":
            p.add_argument("--rows", type=Path)
            p.add_argument("--screen", type=Path)
        if name in ("demo", "run", "discover", "review", "screen"):
            p.add_argument("--out", required=True)
        if name in ("resume", "trace", "review", "recheck"):
            p.add_argument("case", type=Path)
        if name == "trace":
            p.add_argument("id")
        if name == "recheck":
            p.add_argument("file", type=Path)
        if name == "review":
            p.add_argument("note", type=Path)
            p.add_argument("--approve")
        if name in ("discover", "lookup", "screen"):
            if name != "screen":
                p.add_argument("identifier")
            p.add_argument("--cache", type=Path, required=True)
            p.add_argument("--refresh", action="store_true")
            p.add_argument("--budget", type=int, choices=range(1, 31), default=8)
        if name == "discover":
            p.add_argument("--limit", type=int, default=100)
            p.add_argument("--depth", type=int, default=1, choices=[1, 2, 3])
            p.add_argument("--references", action="store_true")
    a = parser.parse_args()
    op = a.action
    started = time.perf_counter()
    if op == "scan":
        return dict(sha256=sha(read(a.file)), hits=scan(a.file))
    if op in ("resume", "trace", "review", "recheck"):
        raw, d = resume(a.case)
        if op == "resume":
            return summary(d)
        if op == "recheck":
            h = sha(read(a.file))
            if not any(
                x.get("role") in ("input", "observations") and x.get("sha256") == h
                for x in raw["sources"]
            ):
                raise ValueError("Input changed or absent. Start a fresh case.")
            return "Input digest matches. Refresh external metadata separately."
        if op == "trace":
            return dict(
                publications=[p for p in d["publications"] if p["id"] == a.id],
                analyses=[
                    x
                    for x in d["analyses"]
                    if a.id in (x["id"], x["publication"])
                    or any(r["publication"] == a.id for r in x["rows"])
                ],
                citations=[
                    e
                    for e in d["citations"]
                    if a.id in (e["from"], e["to"], e.get("analysis"))
                ],
                reviews=d["reviews"],
            )
        note = load(a.note)
        if (
            set(note) != {"snapshot", "target", "reason", "evidence"}
            or not all(
                isinstance(v, str) and 0 < len(v.strip()) <= 3000 for v in note.values()
            )
            or note["snapshot"] != d["snapshot"]
            or note["target"]
            not in {x["id"] for x in d["publications"] + d["analyses"]}
        ):
            raise ValueError("Stale or invalid note")
        digest = sha(dump([d["snapshot"], d["reviews"], note]).encode())
        if not a.approve:
            return dict(preview=note, approval_digest=digest)
        if a.approve != digest:
            raise ValueError("Approval mismatch")
        d["reviews"].append(note)
        d["events"].append(dict(event="review", when=now(), digest=digest))
        return publish(a.out, raw, d)
    if op in ("discover", "lookup", "screen"):
        client = Client(a.cache, a.budget, a.refresh)
        if op == "lookup":
            return dict(
                publication=resolve(client, a.identifier), sources=client.sources
            )
        if op == "discover" and not 1 <= a.limit <= 1000:
            raise ValueError("Set --limit between 1 and 1000")
        if op == "screen":
            b = read(a.file)
            raw = screen(client, b.decode("utf-8-sig").splitlines())
            raw["sources"].append(dict(file=a.file.name, sha256=sha(b), role="input"))
        else:
            raw = discover(client, a.identifier, a.limit, a.depth, a.references)
    else:
        path = ROOT / "assets/demo.json" if op == "demo" else a.file
        b = read(path)
        raw = json.loads(b, object_pairs_hook=unique)
        # Only files actually read for this run can pass recheck. Keep older hashes as history.
        for source in raw.setdefault("sources", []):
            if source.get("role") in ("input", "observations"):
                source["role"] = "prior_" + source["role"]
        raw["sources"].append(dict(file=path.name, sha256=sha(b), role="input"))
        if op == "run" and a.rows:
            merge_rows(raw, a.rows)
    if op == "run" and a.screen:
        attach_screen(raw, resume(a.screen)[1])
    d = investigate(raw)
    d["events"].append(
        dict(
            event=op,
            when=now(),
            seconds_before_export=round(time.perf_counter() - started, 6),
            model_calls=0,
        )
    )
    return publish(a.out, raw, d)


if __name__ == "__main__":
    try:
        print(dump(main()))
    except (
        ValueError,
        KeyError,
        IndexError,
        AttributeError,
        TypeError,
        ArithmeticError,
        RecursionError,
        OSError,
        ImportError,
        csv.Error,
    ) as e:
        sys.exit("Stopped: " + str(e)[:350])
