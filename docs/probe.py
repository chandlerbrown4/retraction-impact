"""Optional local discovery check. Only run against CLIs you trust, offline."""

import sys
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import tempfile
import threading

SOURCE = Path(__file__).resolve().parents[1]
NAME = "retraction-impact"
PATHS = {
    "codex": "agents",
    "claude": "claude",
    "gemini": "gemini",
    "opencode": "opencode",
}


def codex_skills(executable, cwd, home, env):
    # This is a trusted temporary directory created by the probe.
    (home / ".codex" / "config.toml").write_text(
        f'[projects.{json.dumps(str(cwd))}]\ntrust_level = "trusted"\n',
        encoding="utf-8",
    )
    with subprocess.Popen(
        [executable, "app-server"],
        cwd=cwd,
        env=env,
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as server:

        def send(**data):
            print(json.dumps(data), file=server.stdin, flush=True)

        messages = queue.Queue()

        def read_messages():
            for line in server.stdout:
                messages.put(line)
            messages.put(None)

        thread = threading.Thread(target=read_messages, daemon=True)
        thread.start()
        try:
            send(
                id=1,
                method="initialize",
                params={"clientInfo": {"name": "skill-discovery", "version": "1.0.0"}},
            )
            for _ in range(100):
                line = messages.get(timeout=15)
                if not line:
                    break
                response = json.loads(line)
                if response.get("id") == 1:
                    send(method="initialized", params={})
                    send(
                        id=2,
                        method="skills/list",
                        params={"cwds": [str(cwd)], "forceReload": True},
                    )
                if response.get("id") == 2:
                    return any(
                        s["name"] == NAME and s["enabled"] and s["scope"] == "repo"
                        for entry in response["result"]["data"]
                        for s in entry["skills"]
                    )
        finally:
            server.stdin.close()
            try:
                server.wait(timeout=3)
            except subprocess.TimeoutExpired:
                server.kill()
            thread.join(timeout=3)
    return False


def probe(tool, executable, base):
    home, cwd = base / "home", base / "work"
    codex_home = home / ".codex"
    codex_home.mkdir(parents=True)
    folder = cwd / ("." + PATHS[tool]) / "skills" / NAME
    folder.mkdir(parents=True)
    sys.path.insert(0, str(SOURCE))
    from package_skill import FILES

    for relative in FILES:
        dest = folder / relative
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(SOURCE / relative, dest)
    env = dict(
        HOME=str(home),
        USERPROFILE=str(home),
        PATH=os.environ["PATH"],
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_DATA_HOME=str(home / ".local/share"),
        XDG_CACHE_HOME=str(home / ".cache"),
        CODEX_HOME=str(codex_home),
        GEMINI_CLI_HOME=str(home),
        GEMINI_CLI_NO_UPDATE_CHECK="1",
        CLAUDE_CONFIG_DIR=str(home / ".claude"),
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
        ANTHROPIC_BASE_URL="http://127.0.0.1:1",
        ANTHROPIC_API_KEY="offline-placeholder",
        DISABLE_TELEMETRY="1",
        DISABLE_AUTOUPDATER="1",
        OPENCODE_DISABLE_MODELS_FETCH="true",
        OPENCODE_DISABLE_AUTOUPDATE="true",
    )

    demo = subprocess.check_output(
        [
            sys.executable,
            "-B",
            folder / "scripts/impact.py",
            "run",
            folder / "assets/demo.json",
            "--out",
            "demo",
        ],
        cwd=cwd,
        env=env,
        timeout=15,
    )
    if (
        json.loads(demo)["publications"] != 12
        or not (cwd / "demo/report.html").is_file()
    ):
        return False

    def run(*args, request=""):
        return subprocess.run(
            [executable, *args],
            cwd=cwd,
            env=env,
            text=True,
            capture_output=True,
            input=request,
            timeout=30,
            check=True,
        ).stdout

    if tool == "codex":
        return codex_skills(executable, cwd, home, env)
    if tool == "claude":
        # A control handshake only. Never send a user turn or any document.
        init = {
            "type": "control_request",
            "request_id": "init",
            "request": {"subtype": "initialize"},
        }
        out = run(
            "-p",
            "--verbose",
            "--strict-mcp-config",
            "--no-session-persistence",
            "--output-format",
            "stream-json",
            "--input-format",
            "stream-json",
            request=json.dumps(init) + "\n",
        )
        return any(
            c["name"] == NAME and "(project)" in c["description"]
            for line in out.splitlines()
            for c in json.loads(line)
            .get("response", {})
            .get("response", {})
            .get("commands", [])
        )
    if tool == "gemini":
        trusted = home / ".gemini" / "trustedFolders.json"
        trusted.parent.mkdir()
        trusted.write_text(json.dumps({str(cwd): "TRUST_FOLDER"}), encoding="utf-8")
        out = run("skills", "list")
        return f"{NAME} [Enabled]" in out and str(folder) in out
    if tool == "opencode":
        return any(
            s["name"] == NAME and str(folder) in s["location"]
            for s in json.loads(run("debug", "skill"))
        )
    raise ValueError(tool)


if __name__ == "__main__":
    passed = failed = 0
    for name in PATHS:
        path = shutil.which(name)
        if not path:
            print("SKIP", name, "unavailable")
            continue
        with tempfile.TemporaryDirectory() as temp:
            try:
                ok = probe(name, path, Path(temp).resolve())
            except (
                OSError,
                ValueError,
                KeyError,
                subprocess.SubprocessError,
                queue.Empty,
            ) as exc:
                print("Probe error", name, type(exc).__name__)
                ok = False
            print("PASS" if ok else "FAIL", name, "project skill discovery")
            passed += int(ok)
            failed += int(not ok)
    raise SystemExit(1 if failed or not passed else 0)
