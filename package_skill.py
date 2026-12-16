"""Build and verify a reproducible allowlisted installation package."""

from pathlib import Path
import sys, zipfile, tempfile, subprocess, json, hashlib, time

ROOT = Path(__file__).resolve().parent
FILES = """LICENSE SKILL.md requirements-optional.txt assets/demo.json
examples/real-input.json schemas/case.schema.json templates/report.html scripts/impact.py scripts/discover.py scripts/export.py
scripts/casework.py scripts/gate.py scripts/pooling.py scripts/replay.py
references/commands.md references/methods.md references/evidence.md""".split()


def main():
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    target = out / "retraction-impact.zip"
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        archive = root / target.name
        with zipfile.ZipFile(archive, "x") as z:
            for file in sorted(FILES):
                src = ROOT / file
                if src.is_symlink():
                    raise ValueError(file)
                member = zipfile.ZipInfo("retraction-impact/" + file)
                member.create_system = 3
                member.external_attr = 0o100644 << 16
                z.writestr(member, src.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        start = time.perf_counter()
        with zipfile.ZipFile(archive) as z:
            if z.testzip():
                raise ValueError("Damaged archive")
            z.extractall(root)

        def run(*args):
            return subprocess.check_output([sys.executable, "-B", *args], cwd=root)

        cli = "retraction-impact/scripts/impact.py"
        result = json.loads(run(cli, "demo", "--out", "example"))
        assert result == json.loads(run(cli, "resume", "example"))
        assert [x["revised"] for x in result["analyses"]] == [0.9376, 0.8012, None]
        run("example/reproduction/scripts/replay.py")
        public = json.loads(
            run(
                cli,
                "run",
                "retraction-impact/examples/real-input.json",
                "--out",
                "public",
            )
        )
        assert [a["id"] for a in public["analyses"] if a["revised"] is not None] == [
            "W4D"
        ]
        assert "__DATA__" not in (root / "example/report.html").read_text(
            encoding="utf8"
        )
        print(
            "Extract, demo, resume, replay (seconds)",
            round(time.perf_counter() - start, 3),
        )
        target.write_bytes(archive.read_bytes())
        line = hashlib.sha256(target.read_bytes()).hexdigest() + "  " + target.name
        (out / (target.name + ".sha256")).write_text(line + "\n", encoding="utf8")
        print(line)


if __name__ == "__main__":
    main()
