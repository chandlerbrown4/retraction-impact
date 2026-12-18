"""Explicit public queries only. Local text and PDF scanning never performs network I/O."""

import hashlib, json, re, time, urllib.request, urllib.parse, datetime
from pathlib import Path

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
DOI = r"10\.\d{4,9}/[-._;()/:A-Z0-9+]+"


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect. Check the provider manually.")


class Client:
    def __init__(self, cache, limit=10, refresh=False):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.left = limit
        self.refresh = refresh
        self.sources = []

    def get(self, path):
        if self.left <= 0:
            raise ValueError("Request budget exhausted")
        self.left -= 1
        url = BASE + path
        fn = self.cache / (sha(url.encode()) + ".json")
        if fn.is_symlink():
            raise ValueError("Invalid cache entry")
        if (
            not self.refresh
            and fn.exists()
            and time.time() - fn.stat().st_mtime < 86400
        ):
            if fn.stat().st_size > 16000000:
                raise ValueError("Cache exceeds limit")
            entry = json.loads(fn.read_bytes())
            raw = entry["body"].encode()
            if entry["url"] != url or sha(raw) != entry["sha256"]:
                raise ValueError("Cache mismatch")
        else:
            time.sleep(1)
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "retraction-impact/0.1 (public evidence screen)"
                },
            )
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=100) as r:
                raw = r.read(4000001)
            if len(raw) > 4000000:
                raise ValueError("Response exceeds 4 MB")
            json.loads(raw)
            entry = dict(url=url, retrieved=now(), sha256=sha(raw), body=raw.decode())
            fn.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf8")
        self.sources.append({k: entry[k] for k in ("url", "retrieved", "sha256")})
        return json.loads(raw)


def doi_key(value):
    """Normalize DOI aliases for comparison, retaining original spelling in evidence."""
    text = re.sub(r"^doi:\s*", "", str(value or "").strip(), flags=re.I)
    if text.lower().startswith(("http://", "https://")):
        url = urllib.parse.urlsplit(text)
        if url.hostname in ("doi.org", "dx.doi.org"):
            text = url.path.lstrip("/")
    return urllib.parse.unquote(text).strip().casefold()


def query(term):
    t = urllib.parse.unquote(term.strip())
    if t.startswith(("https://", "http://")):
        parsed = urllib.parse.urlsplit(t)
        if parsed.hostname in ("doi.org", "dx.doi.org"):
            t = parsed.path[1:]
        elif parsed.hostname in ("pubmed.ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov"):
            t = parsed.path.strip("/").split("/")[-1]
        else:
            hit = re.search(DOI, parsed.path, re.I)
            if not hit:
                raise ValueError(
                    "Supply the article DOI or title. Arbitrary URLs are never fetched."
                )
            t = hit.group()
    t = re.sub(r"^(?:doi|pmid|pmcid):\s*", "", t, flags=re.I)
    if re.fullmatch(DOI, t, re.I):
        return 'DOI:"' + t + '"'
    if re.fullmatch("PMC[0-9]+", t, re.I):
        return "PMCID:" + t.upper()
    if re.fullmatch(r"\d{1,10}", t):
        return "EXT_ID:" + t + " AND SRC:MED"
    if not 8 <= len(t) <= 350 or '"' in t or "://" in t or "\n" in t:
        raise ValueError("Use DOI, PMID, PMCID or exact public title")
    return 'TITLE:"' + t + '"'


def kind(t):
    for pattern, label in [
        (r"umbrella review", "Umbrella review"),
        (r"network meta[- ]analysis", "Network meta-analysis"),
        (r"meta[- ]analys", "Meta-analysis"),
        ("systematic review", "Systematic review"),
        ("guideline", "Guideline"),
        ("editorial|commentary", "Commentary"),
    ]:
        if re.search(pattern, t, re.I):
            return label
    return "Article"


def publication(r):
    src, i = str(r.get("source", "MED")), str(r.get("id", ""))
    if not re.fullmatch(r"[A-Z]{2,6}", src) or not re.fullmatch(r"[A-Za-z0-9_-]+", i):
        raise ValueError("Unsupported publication key")
    types = r.get("pubTypeList", {}).get("pubType", [])
    comments = r.get("commentCorrectionList", {}).get("commentCorrection", [])
    updates = [x.get("type", "") for x in comments]
    flags = []
    if "Reinstatement in" in updates:
        flags.append("Reinstated")
    for test, status in [
        ("Retracted Publication" in types or "Retraction in" in updates, "Retracted"),
        (
            "Retraction of Publication" in types or "Retraction of" in updates,
            "Retraction notice",
        ),
        ("Expression of concern in" in updates, "Expression of concern"),
        ("Erratum in" in updates, "Correction"),
    ]:
        if test:
            flags.append(status)
    title = r.get("title") or i
    return dict(
        id=src + "-" + i,
        pmid=i if src == "MED" else "",
        title=title,
        year=str(r.get("pubYear", "")),
        doi=r.get("doi", ""),
        authors=r.get("authorString", ""),
        pmcid=r.get("pmcid", ""),
        kind=kind(title + " " + " ".join(types)),
        status=flags[0] if flags else "Unverified",
        flags=flags,
        updates=comments,
        source="https://europepmc.org/article/" + src + "/" + i,
    )


def resolve(client, term):
    q = query(term)
    result = client.get(
        "search?"
        + urllib.parse.urlencode(dict(query=q, format="json", resultType="core"))
    )
    matches = result["resultList"]["result"]
    if result["hitCount"] != 1 or len(matches) != 1:
        raise ValueError(
            f"{result['hitCount']} records. Disambiguate with an exact identifier."
        )
    r = matches[0]
    if q.startswith("PMCID:") and r.get("pmcid", "").upper() != q[6:]:
        raise ValueError("PMCID conflict")
    if q.startswith("EXT_ID:") and str(r.get("pmid", r.get("id"))) != q.split()[0][7:]:
        raise ValueError("PMID conflict")
    if q.startswith("TITLE:") and q[7:-1].casefold().strip(".") != r[
        "title"
    ].casefold().strip("."):
        raise ValueError("Nonexact title. Supply a DOI.")
    if q.startswith("DOI:") and doi_key(q[5:-1]) != doi_key(r.get("doi")):
        raise ValueError("DOI conflict")
    return publication(r)


def discover(client, term, limit=100, depth=1, reverse=False):
    root = resolve(client, term)
    pubs = {root["id"]: root}
    edges = []
    warnings = []
    queue = [(root, 0)]
    seen = set()
    while queue and len(edges) < limit:
        p, d = queue.pop(0)
        if d >= depth:
            continue
        route = "references" if reverse else "citations"
        key = route[:-1]
        try:
            size = min(limit, 150)
            for page in range(1, 8):
                result = client.get(
                    p["id"].replace("-", "/", 1)
                    + f"/{route}?format=json&pageSize={size}&page={page}"
                )
                items = (result.get(key + "List") or {}).get(key, [])
                if not items and result.get("hitCount", 0) > 0 and page == 1:
                    warnings.append("Index returned no usable records for " + p["id"])
                for i, r in enumerate(items, 1):
                    try:
                        other = publication(r)
                    except ValueError:
                        warnings.append(
                            "Unresolved citation without a stable identifier"
                        )
                        continue
                    if other["id"] not in pubs:
                        pubs[other["id"]] = other
                        queue.append((other, d + 1))
                    pair = (p["id"], other["id"]) if reverse else (other["id"], p["id"])
                    if pair in seen or pair[0] == pair[1]:
                        continue
                    seen.add(pair)
                    edges.append(
                        {
                            "from": pair[0],
                            "to": pair[1],
                            "reason": "Indexed citation. Numerical use remains unverified.",
                            "locator": f"Europe PMC {route} of {p['id']}, page {page}, item {i}",
                            "next": "Inspect inclusion table and outcome rows.",
                        }
                    )
                    if len(edges) >= limit:
                        break
                if len(items) < size or len(edges) >= limit:
                    break
        except (ValueError, OSError, KeyError) as exc:
            warnings.append(str(exc))
            if client.left <= 0:
                break
    return dict(
        title="Citation screen · " + root["id"],
        seed=root["id"],
        publications=list(pubs.values()),
        citations=edges,
        analyses=[],
        sources=client.sources,
        warnings=warnings
        + [
            "Bounded Europe PMC snapshot. Refresh metadata and check full texts before inferring inclusion."
        ],
    )


def local_text(path):
    path = Path(path)
    if path.is_symlink() or path.stat().st_size > 12000000:
        raise ValueError("Use a regular file under 12 MB")
    if path.suffix.lower() == ".pdf":
        import pypdf

        pdf = pypdf.PdfReader(path, strict=True)
        if pdf.is_encrypted or len(pdf.pages) > 150:
            raise ValueError("Use an unencrypted extract up to 150 pages")
        for i, p in enumerate(pdf.pages, 1):
            yield "page " + str(i), (p.extract_text() or "")[:100000]
    else:
        for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            yield "line " + str(i), line


def scan(path):
    hits = []
    for loc, text in local_text(path):
        for m in re.finditer(
            DOI + r"|\bPMC\d{1,10}\b|\bPMID:\s*\d{1,10}\b", text, re.I
        ):
            hits.append(
                dict(
                    locator=loc,
                    identifier=m.group().rstrip(".;,"),
                    context=text[max(0, m.start() - 65) : m.end() + 65],
                )
            )
            if len(hits) >= 500:
                return hits
    return hits


def screen(client, identifiers):
    """Accept an explicit list of public IDs only. Never forward surrounding bibliography text."""
    ids = list(dict.fromkeys(s.strip() for s in identifiers if s.strip()))
    if (
        not ids
        or len(ids) > client.left
        or any(query(s).startswith("TITLE:") for s in ids)
    ):
        raise ValueError(
            "Provide only public identifiers, one per line within --budget"
        )
    by_id = {}
    warnings = []
    for term in ids:
        try:
            p = resolve(client, term)
            if p["id"] not in by_id:
                by_id[p["id"]] = dict(p, aliases=[])
            by_id[p["id"]]["aliases"].append(term)
        except (ValueError, OSError, KeyError) as e:
            warnings.append(term + " · " + str(e))
    if not by_id:
        raise ValueError("No verified identities. " + " ".join(warnings))
    return dict(
        title="Bibliography status screen",
        seed=next(iter(by_id)),
        publications=list(by_id.values()),
        citations=[],
        analyses=[],
        sources=client.sources,
        warnings=warnings
        + [
            "Separate identifier lookups. No citation links inferred. First resolved record is the navigation focus."
        ],
    )
