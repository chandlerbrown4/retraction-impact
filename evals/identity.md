# Can a model tell citation from contribution?

Thirty synthetic vignettes cover study identity, statistical inclusion, trial families, revised analyses, competing sources, unavailable documents and an instruction embedded in a citation. The author assigned [expected labels](identity.labels.json). A separate AI reviewer knew the decision policy and saw only the [blind packet](identity.blind.json). Its [answers](identity.reviewer.json) agreed on all 30. No human auditor verified these constructed scenarios. They contain no real publications.

| Approach | Exact classifications | Confirmed calls | False confirmations |
| --- | ---: | ---: | ---: |
| DOI match treated as direct inclusion | 6/30 | 17 | 14 |
| Keyword rules | 12/30 | 12 | 8 |
| Local Qwen3 4B, generic instructions | 12/30 | 8 | 4 |
| Same model, ordered evidence protocol | 16/30 | 7 | 2 |
| Deterministic decision policy given explicit evidence flags | 30/30 | 5 | 0 |

The last row is a **rule implementation test**. It receives [human-readable cases with authored evidence flags](identity.json), including conflict and inclusion indicators and source locators. It bypasses the difficult evidence extraction step. It cannot demonstrate automated reading accuracy. The DOI and keyword rows are intentionally simple baselines. The keyword rule checks exclusion language first, then words suggesting pooling or inclusion, then falls back to citation or unresolved.

Both model arms saw the same unannotated cases and seven label definitions. The assisted arm also received the skill's ordered decision rules. No retrieval, agent tools or paid API calls ran. The protocol reduced false confirmations but did not eliminate them. In cases I and X, indirect agreement was overinterpreted as confirmed contribution. Keep an explicit source-verification step. The sample is small and deliberately balanced across difficult decisions. Generalization to an unselected corpus remains unknown.

## Reproduce

From the repository root, run `python3 evals/identity.py`. This replays both baselines and the current decision policy, checks reviewer agreement, scores saved predictions and checks [the result summary](identity.results.json). No network or local model is required.

To regenerate measured trials in a scratch copy, run `python3 evals/identity.py --model /path/to/qwen3-4b.gguf --save`. This replaces response files. Use Python 3.11+ and a locally available llama-cli. The tested llama.cpp build was 7020 (d2d626938). The [generic](identity.generic.json) and [assisted](identity.assisted.json) artifacts include weight and prompt hashes, tool timings and decisions. No model weights are distributed.

Each arm used three fresh processes with seed 1216, temperature zero, 8,192-token context, constrained JSON and the same case order. Each batch invoked one inference with no retries or human intervention. All three sets of predictions matched within each arm. Median wall time was 5.988 seconds generic and 6.200 seconds assisted per 30 cases, including startup. The model evaluated 1,399 versus 1,546 prompt tokens and reported 212 generation steps in either arm. No human comparison or fully loaded cost was measured. Repeated runs test repeatability and do not increase the number of distinct cases.
