# Reproduce before changing

Use Python 3.10+ with assertions enabled. Run these commands from a clean checkout.

~~~sh
python3 -m unittest discover -s tests
python3 evals/real.py --check
python3 evals/identity.py
python3 package_skill.py
~~~

See [numerical verification](benchmarks/pooling.md) for optional scientific dependencies. With Playwright and Chrome installed, run `node tests/browser.cjs examples/demo.html` and repeat for examples/ni-2013.html. Use `--screenshots` on the fictional example to update the previews. Use only isolated temporary projects for host probes.

For new methods specify assumptions and tolerances before comparing with an independent implementation. Include an invalid input, a near miss and a supported case. Preserve failed comparisons and the status of any exposed evaluation set. Never commit real manuscripts, downloaded analysis code, proprietary extracts, local model weights or credentials. Document licenses for any new data.
