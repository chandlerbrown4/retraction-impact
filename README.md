# Retraction Impact

**When a paper is retracted, which pooled results actually change?**

Trace a publication from its retraction notice to a specific row in a meta-analysis. Reproduce the published estimate and confidence interval, remove the affected observations, and inspect the difference in an offline forest plot.

[**Download the skill**](https://github.com/chandlerbrown4/retraction-impact/releases/latest/download/retraction-impact.zip) · [Interactive demo](https://github.com/chandlerbrown4/retraction-impact/releases/latest/download/demo.html) · [Published example](https://github.com/chandlerbrown4/retraction-impact/releases/latest/download/ni-2013.html) · [Installation](docs/compatibility.md) · [Numerical checks](benchmarks/pooling.md) · [MIT](LICENSE)

![Fictional 30-day fatigue outcome with seven study estimates and pooled results before and after exclusion](docs/report.png)

## Try it without a model

With Git and Python 3.10 or later, run

~~~sh
git clone https://github.com/chandlerbrown4/retraction-impact.git
cd retraction-impact
python3 scripts/impact.py demo --out demo-review
~~~

Open the downloaded HTML locally or open **demo-review/report.html**. In the fictional first analysis, removing one study moves the risk ratio from 0.77 to 0.94. The 95% interval now includes 1. Select the third outcome to see why the tool refuses a refit. No account, key, network or package installation is required. Use a fresh directory for each run.

## Install in an assistant

[Download retraction-impact.zip](https://github.com/chandlerbrown4/retraction-impact/releases/latest/download/retraction-impact.zip) and check the [SHA-256 digest](https://github.com/chandlerbrown4/retraction-impact/releases/latest/download/retraction-impact.zip.sha256), or build it with `python3 package_skill.py`. Extract it into one of the directories below. The ZIP includes the enclosing folder. Start a fresh session in that project.

| Host | Extract into | Tested locally |
| --- | --- | --- |
| Codex | `.agents/skills/` | Discovery and directed execution |
| Claude Code | `.claude/skills/` | Discovery |
| Gemini CLI | `.gemini/skills/` | Discovery |
| OpenCode | `.opencode/skills/` | Discovery |

> Use retraction-impact on the included Ni 2013 example. Check Figures 4C, 4D and 4E. Show which result can be recalculated, the weight removed and the evidence for withholding the others. Save a local report.

The model reads and reconciles evidence. Python performs the statistical calculations. A human should check row mappings, scale, independence and source versions before interpreting any result. [Compatibility and model failures](docs/compatibility.md)

## Replay a published example

~~~sh
python3 scripts/impact.py run examples/real-input.json --out ni
python3 scripts/impact.py trace ni W4D
python3 scripts/impact.py resume ni
python3 -B ni/reproduction/scripts/replay.py
~~~

[Ni et al., Figure 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC3699038/#F4) includes a trial with a [retraction notice](https://pubmed.ncbi.nlm.nih.gov/19380477/). These manually transcribed panels illustrate three different decisions.

| Panel | Result |
| --- | --- |
| 4C | The original estimate and interval fail to reproduce. No refit. |
| 4D | Odds ratio 3.58 (95% CI 1.79–7.15) becomes 7.15 (2.34–21.78). The excluded study supplied 71.71% of the original weight. |
| 4E | The original result matches. Only one trial would remain, so there is no revised pool. |

The wider interval in 4D matters. This is a historical sensitivity analysis with no clinical recommendation. [Evidence, source images and limitations](docs/real.md)

## Investigate another publication

~~~sh
python3 scripts/impact.py discover 10.1001/jama.299.14.1669 --cache work/cache --limit 100 --out work/forward
python3 scripts/impact.py run examples/real-input.json --screen work/forward --out work/linked
~~~

The first command sends a public DOI to Europe PMC. It builds a bounded citation graph. The second joins that graph to prepared evidence using publication identifiers and the notice. Indexes change. If the review is absent, the join stops. The offline example works independently.

For new studies supply verified extractions from the review, figures and supplements. The CLI can find identifiers in a local text file or PDF, screen approved public identifiers, and import observation rows from CSV. Automatic transcription of arbitrary forest plots remains outside this release. For optional PDF scanning install `python3 -m pip install -r requirements-optional.txt` in a virtual environment.

[Commands and input contract](references/commands.md) · [Evidence hierarchy](references/evidence.md) · [Statistical conventions](references/methods.md)

## What was tested

- [Published replays](docs/real.md) covered 26 overlapping panels from three reviews. Sixteen reproduced the point and both limits. All 14 eligible exclusion results matched [VITALITY Study I](https://www.bmj.com/content/389/bmj-2024-082068) within printed precision.
- [Numerical checks](benchmarks/pooling.md) passed 1,800 comparisons against statsmodels and SciPy. Coverage varies by method.
- [Inclusion decisions](evals/identity.md) remain difficult. Local Qwen3 4B classified 16/30 synthetic cases correctly with evidence guidance and made two false confirmations. The deterministic rules require annotated inputs.
- [Live screening](docs/discovery.md) found the Ni review in both directions. A citation alone never triggers a refit.

Supported methods include fixed inverse variance, DL, PM, REML and common-effect Mantel–Haenszel. Ratio inputs require log-scale standard errors. Only independent contrasts and normal 95% intervals are supported. Network meta-analysis, dependent effects, prediction intervals and Hartung–Knapp inference require separate review.

## Keep investigations private

The HTML contains the full case even when filtered. Use trusted local storage and a host authorized for your data. Never run reproduction code received from an untrusted source. [Security](SECURITY.md) · [Development and tests](CONTRIBUTING.md) · [Engineering review](docs/review.md)
