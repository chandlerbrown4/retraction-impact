"""Opt-in native Codex trial using an existing local Ollama model, synthetic demo only."""

import json, os, sys, subprocess, tempfile, shutil, time, socket, urllib.request, signal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from package_skill import FILES

MODEL = "qwen3:4b"
PROMPT = """Use $retraction-impact to run the fictional offline demo. Run only this command once: python3 .agents/skills/retraction-impact/scripts/impact.py demo --out demo-review
Report analysis A original and revised estimates to four decimals. Copy the withheld array verbatim, including its analysis ID and failed fields. No external queries. /no_think"""


def stop(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=7)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def run(base):
    home = base / "home"
    work = base / "work"
    settings = home / ".codex"
    settings.mkdir(parents=True)
    install = work / ".agents/skills/retraction-impact"
    for f in FILES:
        dest = install / f
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / f, dest)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    settings.joinpath("config.toml").write_text(f'''model_provider = "local_test"
model = "{MODEL}"
approval_policy = "never"
[analytics]
enabled = false
[model_providers.local_test]
name = "Local Ollama"
base_url = "{url}/v1"
wire_api = "responses"
[projects.{json.dumps(str(work))}]
trust_level="trusted"
''')
    env = dict(
        HOME=str(home),
        CODEX_HOME=str(settings),
        PATH=os.environ["PATH"],
        TMPDIR=str(base),
        SHELL="/bin/sh",
        LANG="en_US.UTF-8",
        NO_PROXY="127.0.0.1,localhost",
        HTTPS_PROXY="http://127.0.0.1:1",
        HTTP_PROXY="http://127.0.0.1:1",
    )
    server_env = dict(
        env,
        OLLAMA_HOST=url,
        OLLAMA_NO_CLOUD="1",
        OLLAMA_MODELS=str(Path.home() / ".ollama/models"),
        OLLAMA_CONTEXT_LENGTH="24576",
        OLLAMA_NUM_PARALLEL="1",
    )
    with (base / "server.log").open("w") as logs:
        server = subprocess.Popen(
            ["ollama", "serve"],
            env=server_env,
            cwd=home,
            stdout=logs,
            stderr=logs,
            start_new_session=True,
        )
        try:
            for _ in range(50):
                if server.poll() is not None:
                    raise RuntimeError((base / "server.log").read_text()[-500:])
                try:
                    with urllib.request.urlopen(url + "/api/tags", timeout=2) as r:
                        models = json.load(r)["models"]
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("No loopback server")
            assert any(m["name"] == MODEL for m in models)
            cli = subprocess.Popen(
                [
                    "codex",
                    "exec",
                    "--ephemeral",
                    "--json",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "workspace-write",
                    PROMPT,
                ],
                env=env,
                cwd=work,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
            try:
                try:
                    out, err = cli.communicate(timeout=230)
                except subprocess.TimeoutExpired:
                    stop(cli)
                    out, err = cli.communicate()
            finally:
                stop(cli)
            print("Exit", cli.returncode, err[-600:])
            for line in out.splitlines():
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                item = event.get("item", {})
                if item.get("type") == "reasoning":
                    continue
                print(
                    event["type"],
                    str(
                        item.get("command")
                        or item.get("text")
                        or event.get("message")
                        or event.get("usage")
                        or ""
                    )[:400],
                    item.get("exit_code"),
                )
            final = " ".join(
                json.loads(l).get("item", {}).get("text", "")
                for l in out.splitlines()
                if l.startswith("{")
                and json.loads(l).get("item", {}).get("type") == "agent_message"
            )
            print(
                "Correct summary",
                all(
                    v in final for v in ["0.7749", "0.9376", "C", "Failed reproduction"]
                ),
            )
            assert (work / "demo-review/report.html").is_file()
            data = json.loads((work / "demo-review/investigation.json").read_text())
            assert (
                data["synthetic"]
                and len(data["analyses"]) == 3
                and data["analyses"][2]["revised"] is None
            )
            print("Verified output")
            if cli.returncode or not all(
                v in final for v in ["0.7749", "0.9376", "C", "Failed reproduction"]
            ):
                raise SystemExit("Incomplete model response")
        finally:
            stop(server)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td:
        run(Path(td))
