# Installation and compatibility · 16 December 2026

Run `python3 package_skill.py` in the source checkout. The runtime ZIP is built from an explicit file list. Use the adjacent SHA-256 file to check for accidental changes. Inspect the code before trusting it. The CLI and bundled replays use Python 3.10+ and the standard library. PDF identifier extraction optionally uses pypdf. On Windows use a suitable Python launcher.

For example, in a trusted Codex project with a copy of the installation archive run

~~~sh
mkdir -p .agents/skills
unzip retraction-impact.zip -d .agents/skills
python3 .agents/skills/retraction-impact/scripts/impact.py demo --out demo-review
~~~

Check that the path ends in a single retraction-impact/SKILL.md. Use .claude/skills, .gemini/skills or .opencode/skills instead for those hosts. Restart the session. If discovery is disabled by the host, run the CLI directly or give the assistant the path to SKILL.md. The host controls which model sees your files and may charge for inference.

## Observations

The [isolated probe](probe.py) copied the allowlisted distribution into temporary macOS projects, ran the demo with Python, and checked each host's project skill list. Codex, Claude Code, Gemini CLI and OpenCode all recognized the skill. This establishes discovery. It does not measure agent autonomy or verify paid providers. The runtime contains no model SDK, model keys or host-specific hooks.

Two [directed Codex trials](codex_local.py) used synthetic inputs in a temporary sandbox with local Ollama Qwen3 4B. We supplied the command. The first produced the correct HTML, estimates 0.7749 and 0.9376, but failed to report the reason for withholding C. After adding an explicit withheld array and asking for it verbatim, the second produced the report, both requested values and the failed reproduction reason. The host reported 20,197 input tokens including 9,436 cached and 1,468 output tokens. No paid inference was used. This is a development retest after a failure.

Run the optional trial only in a trusted, isolated POSIX environment with Codex and Ollama installed, cached qwen3:4b weights and outbound access restricted to loopback. The temporary sandbox permits command execution without further approval. No private material belongs in this test. No other host was tested through a model turn. No autonomous literature investigation, Windows host installation or Linux host installation was demonstrated.

Offline Chrome tests covered both reports at six viewport widths, printing, filtering, evidence selection, exploratory influence, a 151-node fixture and hostile markup. No external page requests were observed. The [mobile preview](mobile.png) shows the demo at 390 pixels.
