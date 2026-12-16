"""Manual numerical transcriptions. See docs/real.md for selection and limitations."""

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from gate import evaluate, compare, KEYS

# Review PMC ID, affected citation number, DOI of trial, notice PMID, VITALITY srid.
SOURCES = {
    "W": ("3699038", 15, "10.1001/jama.299.14.1669", 19380477, 595),
    "B": ("7014764", 14, "10.1007/s00464-018-6307-9", 33452565, 144),
    "D": ("11025279", 16, "10.3892/etm.2020.9113", 38590558, 151),
}


def cases():
    tests = []

    def add(tag, outcome, published, maid, data, *, md=False, **options):
        review = tag[0]
        pmc, ref, doi, notice, srid = SOURCES[review]
        fig = ("F" if review == "W" else "Fig") + tag[1]
        source = f"https://pmc.ncbi.nlm.nih.gov/articles/PMC{pmc}/#{fig}"
        rows = []
        for entry in data.split(";"):
            label, *values = entry.split()
            if md:
                m1, sd1, n1, m0, sd0, n0 = map(float, values)
                row = dict(
                    effect=m1 - m0,
                    se=math.sqrt(sd1**2 / n1 + sd0**2 / n0),
                    n=int(n1 + n0),
                )
            else:
                row = dict(zip(["a", "n1", "c", "n0"], map(int, values)))
            rows.append(
                dict(
                    row,
                    study=label,
                    locator=f"{source} {tag[1:]} {label}",
                    affected=label in {"Cheng", "Ruiz-Tovar", "SHI2020"},
                )
            )
        assert sum(r["affected"] for r in rows) == 1
        analysis = dict(
            measure="MD" if md else "RR" if review == "D" else "OR",
            method="DL" if md else "MH",
            decimals=2,
            published=dict(zip(KEYS, published)),
            rows=rows,
        )
        analysis.update(options)
        tests.append(
            dict(
                id=tag,
                outcome=outcome,
                source=source,
                reference=ref,
                trial=doi,
                notice=f"https://pubmed.ncbi.nlm.nih.gov/{notice}/",
                vitality=[srid, maid] if maid else None,
                analysis=analysis,
            )
        )

    # W. Trial labels abbreviated from the plot. Non-estimable Shibata in 2A
    # (46/46 vs 43/43) has no OR weight, so is outside the contributing rows.
    add(
        "W2A",
        "Overall survival, year 1",
        (2.96, 1.84, 4.74),
        6,
        "Zhang 15 15 12 15;Shen 16 18 8 16;Kang 16 19 12 18;Cheng 80 96 67 100;"
        "Yang 16 24 7 12;Morimoto 19 19 16 18;Peng 65 69 57 70",
    )
    add(
        "W2C",
        "Overall survival, year 3",
        (2.65, 1.81, 3.86),
        7,
        "Shen 13 18 3 16;Kang 7 19 3 18;Cheng 53 96 32 100;Shibata 39 46 36 43;"
        "Morimoto 18 19 14 18;Peng 48 69 33 70",
    )
    add(
        "W2D",
        "Overall survival, year 5",
        (2.78, 0.85, 9.12),
        5,
        "Cheng 30 96 8 100;Peng 32 69 25 70",
        ambiguous=True,
    )
    add(
        "W2G",
        "Recurrence-free survival, year 5",
        (2.26, 1.43, 3.57),
        4,
        "Cheng 56 96 42 100;Peng 28 69 13 70",
    )
    # Figure 3A Yang appears as 7/96 although printed total and OR imply 7/24.
    add(
        "W3A",
        "Tumor progression",
        (0.60, 0.42, 0.88),
        None,
        "Shen 9 18 13 16;Cheng 40 96 58 100;Yang 7 96 4 12;Shibata 8 46 6 43;"
        "Morimoto 1 19 7 18;Peng 21 69 23 70",
        ambiguous=True,
    )
    add(
        "W4C",
        "Size stratum C, survival year 1",
        (3.46, 1.29, 9.28),
        1,
        "Zhang 15 15 12 15;Cheng 43 45 42 47;Morimoto 19 19 16 18;Peng 25 28 18 24",
    )
    add(
        "W4D",
        "Size stratum D, survival year 3",
        (3.58, 1.79, 7.15),
        8,
        "Cheng 35 45 29 47;Morimoto 18 19 14 18;Peng 19 28 5 24",
    )
    add(
        "W4E",
        "Size stratum E, survival year 5",
        (5.34, 2.42, 11.75),
        2,
        "Cheng 25 45 7 47;Peng 11 28 4 24",
    )
    add(
        "W4F",
        "Size stratum F, survival year 1",
        (2.91, 1.60, 5.29),
        9,
        "Shen 16 18 8 16;Kang 16 19 12 18;Cheng 37 51 25 53;Yang 16 24 7 12",
    )
    add(
        "W4G",
        "Size stratum G, survival year 3",
        (6.96, 3.01, 16.07),
        3,
        "Shen 13 18 3 16;Kang 7 19 3 18;Cheng 18 51 3 53",
    )

    # B. Mean, SD, n for each arm of Fig 2B, then binary event, n pairs.
    randomized = (
        "Ignat 65.1 22.6 41 74.8 23 32;Ruiz-Tovar 76.3 6 182 77.1 6.1 184;"
        "Salminen 49 18 98 57 20 95;Zhang 63.2 24.5 26 76.2 21.7 28"
    )
    add(
        "B2B-RCT",
        "Excess weight loss, year 5, RCT",
        (-6.36, -12.51, -0.20),
        3,
        randomized,
        md=True,
    )
    add(
        "B2B",
        "Excess weight loss, year 5",
        (-2.20, -3.83, -0.57),
        5,
        "Climent 72.8 23.5 48 73.6 18.1 103;DokcuArid 72 31 53 63 53.5 69;"
        "Dogan 62.5 23.8 27 65.1 23.2 19;Lee 68.7 30.3 116 69.6 24.2 218;"
        "Perrone 70.26 2.8 161 72.34 2.1 141;" + randomized,
        md=True,
        ambiguous=True,
    )
    dm = "Peterli 16 26 19 28;Ruiz-Tovar 50 61 51 59;Salminen 15 41 18 40;Schauer 11 47 15 49"
    add("B3B-RCT", "Diabetes remission, year 5, RCT", (0.71, 0.44, 1.16), 7, dm)
    add(
        "B3B",
        "Diabetes remission, year 5",
        (0.63, 0.41, 0.96),
        4,
        "Ahmed 4 6 8 9;Jammu 13 23 25 33;Leyba 1 1 2 3;Perrone 1 7 7 20;" + dm,
    )
    bp = "Peterli 40 64 45 64;Ruiz-Tovar 53 83 61 83;Salminen 20 68 37 73"
    add("B4B-RCT", "Hypertension remission, year 5, RCT", (0.56, 0.38, 0.84), 2, bp)
    add(
        "B4B",
        "Hypertension remission, year 5",
        (0.51, 0.38, 0.68),
        6,
        "Ahmed 9 29 13 29;Jammu 14 30 34 47;Leyba 1 2 4 6;Lager 22 182 47 201;"
        "Perrone 5 17 9 25;" + bp,
    )
    add(
        "B5E",
        "Dyslipidemia remission, year 5",
        (0.30, 0.19, 0.48),
        1,
        "Jammu 11 21 37 50;Perrone 1 7 1 6;Peterli 29 68 33 53;Ruiz-Tovar 19 65 49 69",
    )

    # D. Fig 7 HU2021 has 0/77 vs 0/75 and no RR weight.
    general = (
        "CHEN2021 7 80 14 80;HU2021 15 77 32 75;KIM2019 15 60 15 60;"
        "LEE2018 9 95 27 109;LI2020 17 309 32 310;Liu2016 15 99 43 98;"
        "Liu2022 5 60 8 60;LU2021 41 344 43 331;SHI2020 4 53 6 53;"
        "Tang2018 8 54 12 52;TANG2022 5 80 9 40;WU2018 0 30 1 30;"
        "WU2022 2 48 4 48;XIN2021 3 30 10 30"
    )
    subtotal = (
        general
        + ";BinMei2018 11 148 24 148;BinMei2020 26 183 43 183;Mishina2018 1 99 2 97;SHIN2022 11 366 24 366"
    )
    add(
        "D3",
        "Postoperative delirium",
        (0.55, 0.47, 0.64),
        2,
        subtotal + ";cheng2021 1 23 0 22;WenchaoZhang2020 16 120 31 120",
    )
    add("D8", "Delirium, classified anaesthesia types", (0.55, 0.47, 0.64), 1, subtotal)
    add("D8-general", "Delirium, general anaesthesia", (0.56, 0.46, 0.67), 9, general)
    cognition = (
        "Chawdhary2020 8 40 11 40;Mohamed2014-1 2 25 10 25;"
        "Mohamed2014-2 6 25 5 25;SHI2020 7 53 19 53;TANG2022 9 80 10 40"
    )
    all_cognition = cognition + ";Nag2020 10 60 21 60;Wei-XiaLi2019 22 55 38 109"
    add(
        "D4",
        "Cognitive dysfunction, day 7",
        (0.60, 0.38, 0.96),
        8,
        all_cognition,
        method="Random MH",
        dependent=True,
    )
    add(
        "D9",
        "Cognitive dysfunction, day 7, fixed",
        (0.65, 0.50, 0.84),
        5,
        all_cognition,
        dependent=True,
    )
    add(
        "D9-general",
        "Cognitive dysfunction, general anaesthesia",
        (0.50, 0.34, 0.74),
        3,
        cognition,
        dependent=True,
    )
    add(
        "D5",
        "Hypertension",
        (1.35, 0.81, 2.24),
        4,
        "HU2021 4 77 5 75;Mishina2018 1 99 0 97;SHI2020 3 53 1 53;WenchaoZhang2020 22 120 16 120",
    )
    add(
        "D6",
        "Hypotension",
        (1.42, 1.08, 1.86),
        7,
        "HU2021 42 77 32 75;Liu2022 3 60 1 60;Mishina2018 8 99 2 97;"
        "SHI2020 6 53 4 53;TANG2022 28 80 8 40;WenchaoZhang2020 10 120 8 120;XIN2021 4 30 6 30",
    )
    add(
        "D7",
        "Bradycardia",
        (1.66, 1.23, 2.26),
        6,
        "Liu2022 8 60 4 60;Mishina2018 14 99 8 97;SHI2020 26 53 13 53;"
        "TANG2022 25 80 7 40;WenchaoZhang2020 20 120 18 120;XIN2021 6 30 2 30",
    )
    return tests


# Independent exclusion references. Only use these after the baseline test.
# Each tuple is (estimate, lower, upper), mapped by (srid, maid) in Study I.
EXCLUDED = {
    (595, 7): (2.66, 1.62, 4.38),
    (595, 8): (7.15, 2.34, 21.78),
    (595, 9): (2.86, 1.20, 6.85),
    (595, 3): (5.52, 1.83, 16.62),
    (144, 3): (-8.96, -13.42, -4.49),
    (144, 7): (0.71, 0.41, 1.24),
    (144, 2): (0.53, 0.32, 0.87),
    (144, 6): (0.49, 0.35, 0.67),
    (144, 1): (0.44, 0.24, 0.80),
    (151, 2): (0.55, 0.47, 0.64),
    (151, 1): (0.55, 0.46, 0.64),
    (151, 9): (0.55, 0.46, 0.67),
    (151, 7): (1.41, 1.07, 1.87),
    (151, 6): (1.56, 1.08, 2.24),
}


def replay():
    results = []
    for case in cases():
        analysis = case["analysis"]
        run = evaluate(analysis)
        reference = EXCLUDED.get(tuple(case["vitality"] or []))
        revised = run["revised"]
        matches = None
        if revised and reference:
            matches = all(
                compare(revised[key], value, 2) != 2
                for key, value in zip(KEYS, reference)
            )
        results.append(
            dict(
                id=case["id"],
                outcome=case["outcome"],
                source=case["source"],
                vitality=case["vitality"],
                published=analysis["published"],
                state=run["state"],
                reason=run["reason"],
                original=run["original"]
                and {k: round(run["original"][k], 9) for k in KEYS},
                revised=revised and {k: round(revised[k], 9) for k in KEYS},
                exclusion_reference=reference,
                matches=matches,
            )
        )
    return results


if __name__ == "__main__":
    output = json.dumps(replay(), indent=2, allow_nan=False) + "\n"
    if sys.argv[1:] == ["--check"]:
        if output != (HERE / "real-results.json").read_text():
            raise SystemExit(
                "Replay differs from recorded results. Inspect python3 evals/real.py"
            )
        print("Public numerical replay matches the recorded outcomes.")
    elif not sys.argv[1:]:
        print(output, end="")
    else:
        raise SystemExit("Usage: python3 evals/real.py [--check]")
