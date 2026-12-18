"""Decision and provenance regression checks. No network or model required."""

import csv, hashlib, json, subprocess, sys, tempfile, unittest
from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from casework import investigate, attach_screen
from discover import query, discover, publication, scan, Client, NoRedirect
from export import load, resume, publish
from gate import evaluate, compare


class Investigation(unittest.TestCase):
    def setUp(self):
        self.data = load(ROOT / "assets/demo.json")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.case = self.dir / "case"

    def cli(self, *args, ok=True):
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts/impact.py"), *args],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        if ok:
            return json.loads(r.stdout)

    def test_strict_baseline(self):
        a = self.data["analyses"][0]
        for key, value in (
            ("estimate", 0.72),
            ("low", 0.65),
            ("high", 0.88),
            ("I2", 45),
            ("Q", 10),
            ("p", 0.3),
            ("weights", [10] * 7),
            ("k", 6),
            ("tau2", 0.4),
            ("unknown", 123),
        ):
            with self.subTest(key=key):
                b = deepcopy(a)
                b["published"][key] = value
                r = evaluate(b)
                self.assertIsNone(r["revised"])
                self.assertFalse(r["influence"])
        self.assertEqual(compare(0.8349, 0.83, 2), 1)
        self.assertEqual(compare(0.8351, 0.83, 2), 2)
        with self.assertRaises(ValueError):
            compare(0.812, 0.81, 1)

    def test_blocking(self):
        a = self.data["analyses"][0]
        for name, value in [
            ("dependent", True),
            ("adjustment", "cluster"),
            ("confidence", 0.99),
            ("interval", "HK"),
            ("method", "Bayesian"),
            ("decimals", None),
            ("published", {}),
            ("multi_arm", True),
        ]:
            with self.subTest(name=name):
                self.assertIsNone(evaluate(dict(a, **{name: value}))["impact"])

    def test_evidence(self):
        for section, i, key, value in [
            ("publications", 0, "notice", ""),
            ("publications", 0, "status", "Expression of concern"),
            ("publications", 0, "conflict", True),
            ("publications", 0, "status", "Retraction notice"),
            ("publications", 0, "superseded", True),
            ("citations", 6, "locator", ""),
            ("citations", 6, "excluded", True),
            ("citations", 6, "included", False),
            ("citations", 6, "study", "other"),
            ("analyses", 0, "locator", ""),
            ("analyses", 0, "unknown_method", 1),
        ]:
            with self.subTest(key=key, value=value):
                d = deepcopy(self.data)
                d[section][i][key] = value
                self.assertIsNone(investigate(d)["analyses"][0]["impact"])

    def test_multiple(self):
        d = self.data
        d["publications"][1].update(status="Retracted", notice="fictional 2")
        d["analyses"][0]["rows"][1]["affected"] = True
        self.assertEqual(investigate(d)["analyses"][0]["impact"]["remaining"], 5)
        d["publications"][0]["trial"] = d["publications"][1]["trial"] = "Same trial"
        self.assertIsNone(investigate(d)["analyses"][0]["impact"])

    def test_invalid_rows(self):
        for key, value in [
            ("study", "S2"),
            ("locator", ""),
            ("effect", -1),
            ("se", 0),
            ("se", True),
            ("affected", "true"),
            ("n", -1),
            ("n1", 30),
        ]:
            a = deepcopy(self.data["analyses"][0])
            a["rows"][0][key] = value
            self.assertIsNone(evaluate(a)["impact"])

    def test_replayed_public_case(self):
        rows = investigate(load(ROOT / "examples/real-input.json"))["analyses"]
        self.assertEqual([a["id"] for a in rows if a["impact"]], ["W4D"])
        hit = next(a for a in rows if a["impact"])
        self.assertAlmostEqual(hit["revised"]["estimate"], 7.1463, 4)

    def test_prevent_alias(self):
        d = self.data
        d["publications"][1]["doi"] = "10.1234/TEST"
        d["publications"][2]["doi"] = "https://doi.org/10.1234/test"
        with self.assertRaises(ValueError):
            investigate(d)

    def test_notes(self):
        result = self.cli("demo", "--out", self.case)
        note = self.dir / "note.json"
        n = dict(
            snapshot=result["snapshot"],
            target="A",
            reason="check effect",
            evidence="figure 2",
        )
        note.write_text(json.dumps(n))
        output = self.dir / "approved"
        args = ["review", self.case, note, "--out", output]
        token = self.cli(*args)["approval_digest"]
        self.assertFalse(output.exists())
        self.cli(*args, "--approve", "wrong", ok=False)
        self.assertEqual(self.cli(*args, "--approve", token)["reviews"], 1)
        self.assertEqual(resume(self.case)[1]["reviews"], [])
        note.write_text(json.dumps(dict(n, snapshot="stale")))
        self.cli(*args, ok=False)

    def test_tamper(self):
        self.cli("demo", "--out", self.case)
        self.cli("demo", "--out", self.case, ok=False)
        self.cli("recheck", self.case, ROOT / "assets/demo.json")
        self.cli("recheck", self.case, ROOT / "SKILL.md", ok=False)
        (self.case / "impact.csv").write_text("changed")
        with self.assertRaises(ValueError):
            resume(self.case)

    def test_untrusted(self):
        d = self.data
        d["publications"][0]["title"] = " =</script><script>alert(1)</script>"
        publish(self.case, d, investigate(d))
        self.assertNotIn(
            "<script>alert(1)", (self.case / "report.html").read_text(encoding="utf8")
        )
        with (self.case / "publications.csv").open(encoding="utf8") as f:
            self.assertTrue(next(csv.DictReader(f))["title"].startswith("'"))

    def test_csv(self):
        d = self.data
        rows = d["analyses"][0].pop("rows")
        manifest = self.dir / "case.json"
        manifest.write_text(json.dumps(d))
        file = self.dir / "rows.csv"
        with file.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["analysis"] + list(rows[0]))
            w.writeheader()
            for r in rows:
                w.writerow(dict(r, analysis="A", affected=str(r["affected"]).lower()))
        self.assertEqual(
            self.cli("run", manifest, "--rows", file, "--out", self.case)["analyses"][
                0
            ]["revised"],
            0.9376,
        )

    def test_local_identifiers(self):
        f = self.dir / "refs.txt"
        f.write_text("PMID: 1234\n10.1234/test.\nPMC678")
        self.assertEqual(len(scan(f)), 3)
        self.assertEqual(query("https://doi.org/10.1234/test"), 'DOI:"10.1234/test"')
        self.assertEqual(
            query("https://pubmed.ncbi.nlm.nih.gov/1234/"), "EXT_ID:1234 AND SRC:MED"
        )
        with self.assertRaises(ValueError):
            query("https://localhost/internal")
        with self.assertRaises(ValueError):
            NoRedirect().redirect_request()
        with self.assertRaises(ValueError):
            Client(self.dir, 0).get("search")

    def test_metadata(self):
        self.assertEqual(
            publication(
                dict(id="9", pubTypeList=dict(pubType=["Retraction of Publication"]))
            )["status"],
            "Retraction notice",
        )

        class Public:
            sources = []

            def get(self, path):
                if path.startswith("search"):
                    return dict(hitCount=1, resultList=dict(result=[dict(id="1")]))
                return dict(
                    citationList=dict(
                        citation=[dict(id="2"), dict(id="2"), dict(id="3")]
                    )
                )

        d = investigate(discover(Public(), "1", 2))
        self.assertEqual(len(d["citations"]), 2)
        self.assertTrue(
            all(e["classification"] == "Citation only" for e in d["citations"])
        )

    def test_join_requires_public_notice_and_direct_citation(self):
        plan = load(ROOT / "examples/real-input.json")
        screen = dict(
            seed="MED-18398079",
            snapshot="hash",
            warnings=[],
            sources=[],
            publications=[
                dict(
                    id="MED-18398079",
                    source="source",
                    doi="10.1001/jama.299.14.1669",
                    status="Retracted",
                    updates=[dict(source="MED", type="Retraction in", id="19380477")],
                ),
                dict(id="MED-23840128", source="source"),
            ],
            citations=[
                {"from": "MED-23840128", "to": "MED-18398079", "locator": "index"}
            ],
        )
        attach_screen(deepcopy(plan), screen)
        for key, value in [("status", "Unverified"), ("doi", "wrong"), ("updates", [])]:
            other = deepcopy(screen)
            other["publications"][0][key] = value
            with self.assertRaises(ValueError):
                attach_screen(deepcopy(plan), other)
        with self.assertRaises(ValueError):
            attach_screen(deepcopy(plan), dict(screen, citations=[]))

    def test_cache_and_screen(self):
        from discover import screen

        class Fixture:
            left = 4
            sources = []

            def get(self, path):
                return dict(
                    hitCount=1,
                    resultList=dict(result=[dict(id="321", doi="10.1234/example")]),
                )

        d = screen(Fixture(), ["321", "10.1234/example"])
        self.assertEqual(len(d["publications"]), 1)
        self.assertEqual(d["citations"], [])
        with self.assertRaises(ValueError):
            screen(Fixture(), ["A private manuscript title"])
        client = Client(self.dir)
        from discover import sha, BASE

        url = BASE + "search"
        (self.dir / (sha(url.encode()) + ".json")).write_text(
            json.dumps(dict(body="{}", url=url, sha256="wrong"))
        )
        with self.assertRaisesRegex(ValueError, "mismatch"):
            client.get("search")

    def test_optional_pdf(self):
        try:
            from pypdf import PdfWriter
            from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        except ImportError:
            self.skipTest("Optional PDF extra absent")
        path = self.dir / "example.pdf"
        doc = PdfWriter()
        page = doc.add_blank_page(width=420, height=420)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 40 100 Td (PMID: 12345) Tj ET")
        page[NameObject("/Contents")] = doc._add_object(stream)
        doc.write(str(path))
        hit = scan(path)[0]
        self.assertEqual((hit["locator"], hit["identifier"]), ("page 1", "PMID: 12345"))

    def test_indexed_review_status_and_flags_survive_join(self):
        plan = load(ROOT / "examples/real-input.json")
        seed = next(p for p in plan["publications"] if p["id"] == plan["seed"])
        index = dict(
            seed="MED-18398079",
            snapshot="digest",
            warnings=[],
            sources=[],
            publications=[
                dict(
                    id="MED-18398079",
                    source="index",
                    doi=seed["doi"],
                    status="Retracted",
                    updates=[dict(source="MED", type="Retraction in", id="19380477")],
                ),
                dict(id="MED-23840128", source="index", status="Unverified"),
            ],
            citations=[
                {"from": "MED-23840128", "to": "MED-18398079", "locator": "index"}
            ],
        )
        for status, flags, expected in (
            ("Retracted", [], False),
            ("Unverified", ["Expression of concern"], False),
            ("Unverified", [], True),
        ):
            with self.subTest(status=status, flags=flags):
                d = deepcopy(plan)
                index["publications"][1].update(status=status, flags=flags)
                attach_screen(d, index)
                result = investigate(d)
                self.assertEqual(bool(result["analyses"][1]["impact"]), expected)
                review = next(p for p in result["publications"] if p["id"] == "Ni")
                self.assertEqual(review["indexed"]["status"], status)
                self.assertEqual(review["indexed"]["flags"], flags)

    def test_doi_aliases_cannot_split_one_trial(self):
        self.data["publications"][0]["doi"] = "10.1234/ABC"
        for alias in (
            "doi:10.1234/abc",
            "DOI: 10.1234/abc",
            "http://dx.doi.org/10.1234/abc",
            "https://doi.org/10.1234%2Fabc?source=x",
        ):
            with self.subTest(alias=alias):
                self.data["publications"][1]["doi"] = alias
                with self.assertRaisesRegex(ValueError, "duplicate doi"):
                    investigate(self.data)

    def test_unlocated_exclusion_blocks_only_affected_endpoint(self):
        self.data["citations"].append(
            {"from": "p8", "to": "p1", "analysis": "A", "study": "S1", "excluded": True}
        )
        d = investigate(self.data)
        self.assertEqual(d["citations"][-1]["classification"], "Unresolved")
        self.assertIsNone(d["analyses"][0]["revised"])
        self.assertTrue(d["analyses"][1]["revised"])

    def test_observation_export_roundtrip(self):
        for file in ("assets/demo.json", "examples/real-input.json"):
            with self.subTest(file=file):
                source = ROOT / file
                out = self.dir / source.stem
                expected = self.cli("run", source, "--out", out)["analyses"]
                d = load(source)
                for a in d["analyses"]:
                    a["rows"] = []
                plan = self.dir / "empty.json"
                plan.write_text(json.dumps(d))
                rows = out / "observations.csv"
                actual = self.cli(
                    "run", plan, "--rows", rows, "--out", self.dir / (source.stem + "2")
                )
                self.assertEqual(expected, actual["analyses"])
                self.assertNotIn(
                    "plot_effect", rows.read_text(encoding="utf8").splitlines()[0]
                )
                self.cli("recheck", self.dir / (source.stem + "2"), rows)

    def test_recheck_rejects_inherited_digests(self):
        self.cli("demo", "--out", self.case)
        d = load(self.case / "reproduction/inputs/case.json")
        d["title"] = "Revised extraction"
        d["sources"].append(
            dict(role="observations", sha256=hashlib.sha256(b"old").hexdigest())
        )
        old = self.dir / "old.csv"
        old.write_bytes(b"old")
        plan = self.dir / "changed.json"
        plan.write_text(json.dumps(d))
        out = self.dir / "changed"
        self.cli("run", plan, "--out", out)
        self.cli("recheck", out, plan)
        self.cli("recheck", out, ROOT / "assets/demo.json", ok=False)
        self.cli("recheck", out, old, ok=False)

    def test_legacy_count_csv_recomputes_plot_values(self):
        source = load(ROOT / "examples/real-input.json")
        csvfile = self.dir / "legacy.csv"
        fields = "analysis study publication locator affected a n1 c n0 label plot_effect plot_se".split()
        with csvfile.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for analysis in source["analyses"]:
                for r in analysis.pop("rows"):
                    writer.writerow(
                        dict(r, analysis=analysis["id"], plot_effect=777, plot_se=777)
                    )
        plan = self.dir / "plan.json"
        plan.write_text(json.dumps(source))
        actual = self.cli("run", plan, "--rows", csvfile, "--out", self.case)
        self.assertEqual(actual["analyses"][1]["revised"], 7.1463)
        result = load(self.case / "investigation.json")
        self.assertNotEqual(result["analyses"][1]["rows"][0]["plot_effect"], 777)
