"""Scalar recount; no production scoring, fitting or selection imports."""

import argparse
import hashlib
import itertools
import json
import math
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[1]
CONTROL_NAMES = (
    "l_cs",
    "l_cn",
    "C",
    "S",
    "N",
    "CS",
    "CN",
    "copy",
    "short",
    "minicheck",
    "E",
    "CE",
)
ALL_NAMES = {*CONTROL_NAMES, "l_ce", "E", "CE"}


def load(path):
    return json.loads(Path(path).read_text())


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(value):
    return hashlib.sha256(
        value.encode() if isinstance(value, str) else value
    ).hexdigest()


def close(actual, expected, tolerance=1e-10):
    if actual is None or expected is None:
        assert actual is expected
    else:
        assert math.isfinite(actual) and abs(actual - expected) <= tolerance, (
            actual,
            expected,
        )


def decimal_score(value):
    assert math.isfinite(value)
    return float(
        Decimal(str(float(value))).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_EVEN
        )
    )


def probability(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    e = math.exp(value)
    return e / (1 + e)


def raw_features(row, signal):
    def odds(value):
        p = min(0.999999, max(0.000001, value))
        return math.log(p / (1 - p))

    return [
        odds(row["C"]),
        odds(row[signal]),
        math.log(1 + row["answer_words"]),
        row["document_overlap"],
        row["question_overlap"],
        math.log(1 + row["document_words"]),
    ]


def check_fitted_coefficients(rows, fit, signal):
    x = [raw_features(row, signal) for row in rows]
    means, scales = [], []
    for column in zip(*x, strict=True):
        if all(value == column[0] for value in column):
            means.append(column[0])
            scales.append(1.0)
        else:
            mean = math.fsum(column) / len(column)
            scale = math.sqrt(
                math.fsum((value - mean) ** 2 for value in column) / len(column)
            )
            means.append(mean)
            scales.append(scale if scale != 0 else 1.0)
    assert fit["converged"] and fit["training_rows"] == len(rows)
    assert 0 <= fit["iterations"] <= 200
    assert len(fit["coefficients"]) == 7 and all(
        math.isfinite(v) for v in fit["coefficients"]
    )
    for actual, wanted in zip(fit["means"], means, strict=True):
        close(actual, wanted)
    for actual, wanted in zip(fit["scales"], scales, strict=True):
        close(actual, wanted)
    beta = fit["coefficients"]
    gradient = [0.0] + beta[1:].copy()
    objective = 0.5 * math.fsum(v * v for v in beta[1:])
    for row, values in zip(rows, x, strict=True):
        vector = [1.0] + [(v - means[j]) / scales[j] for j, v in enumerate(values)]
        z = math.fsum(v * b for v, b in zip(vector, beta, strict=True))
        p = probability(z)
        for j in range(7):
            gradient[j] += vector[j] * (p - row["gold"])
        objective += max(z, 0) + math.log1p(math.exp(-abs(z))) - row["gold"] * z
    assert max(abs(v) for v in gradient) <= 1e-7
    assert fit["gradient_inf"] <= 1e-8
    close(fit["objective"], objective, 1e-8)
    ids = [row["candidate_id"] for row in rows]
    assert fit["development_ids_sha256"] == sha(encoded(ids))


def check_native_numbers(row):
    detail = row["evidence"]
    assert type(detail["C"]["tokens"]) is int and detail["C"]["tokens"] > 0
    close(
        row["C"],
        math.exp(detail["C"]["log_probability_sum"] / detail["C"]["tokens"]),
        1e-12,
    )
    for key in ("S", "E", "N", "M"):
        logits = detail[key]["logits"]
        assert len(logits) == 2 and all(math.isfinite(v) for v in logits)
        z = logits[0] - logits[1] if key != "M" else logits[1] - logits[0]
        close(row[key], probability(z), 1e-12)
    assert all(
        math.isfinite(row[key]) and 0 <= row[key] <= 1
        for key in ("C", "S", "E", "N", "M")
    )


def expected_scores(row, fits):
    result = {key: row[key] for key in ("C", "S", "E", "N")}
    result.update(
        {
            "CS": (row["C"] + row["S"]) / 2,
            "CN": (row["C"] + row["N"]) / 2,
            "CE": (row["C"] + row["E"]) / 2,
            "copy": row["document_overlap"],
            "short": -row["answer_words"],
            "minicheck": row["M"],
        }
    )
    for name, signal in (("l_cs", "S"), ("l_ce", "E"), ("l_cn", "N")):
        values = raw_features(row, signal)
        fit = fits[name]
        z = fit["coefficients"][0] + math.fsum(
            (v - fit["means"][j]) / fit["scales"][j] * fit["coefficients"][j + 1]
            for j, v in enumerate(values)
        )
        result[name] = probability(z)
    return {name: decimal_score(score) for name, score in result.items()}


def threshold_choice(rows, name):
    possible = []
    for t in sorted({row["scores"][name] for row in rows}):
        chosen = [row for row in rows if row["scores"][name] >= t]
        incorrect = sum(row["gold"] == 0 for row in chosen)
        if len(chosen) >= 30 and incorrect * 5 <= len(chosen):
            possible.append((len(chosen), t))
    if not possible:
        return {"kind": "abstain_all", "threshold": None, "development_accepted": 0}
    count = max(x[0] for x in possible)
    return {
        "kind": "score_at_least",
        "threshold": min(t for n, t in possible if n == count),
        "development_accepted": count,
    }


def check_threshold(rows, name, setting, observed):
    accepted = (
        []
        if setting["kind"] == "abstain_all"
        else [r for r in rows if r["scores"][name] >= setting["threshold"]]
    )
    wrong = sum(r["gold"] == 0 for r in accepted)
    positives = sum(r["gold"] == 1 for r in rows)
    refused = positives - sum(r["gold"] == 1 for r in accepted)
    assert observed["accepted"] == len(accepted) and observed["total"] == len(rows)
    assert observed["wrong_accepted"] == wrong
    close(observed["selective_error"], wrong / len(accepted) if accepted else None)
    assert observed["right_candidate_false_refusals"] == refused
    assert observed["right_candidate_total"] == positives
    close(
        observed["right_candidate_false_refusal_rate"],
        refused / positives if positives else None,
    )


def check_secondary(rows, name, observed):
    positive = [r["scores"][name] for r in rows if r["gold"] == 1]
    negative = [r["scores"][name] for r in rows if r["gold"] == 0]
    assert positive and negative
    units = sum(2 if p > n else 1 if p == n else 0 for p in positive for n in negative)
    close(observed["auroc"], units / (2 * len(positive) * len(negative)))
    numerator = 0.0
    ordered = sorted(rows, key=lambda r: -r["scores"][name])
    seen = right = 0
    for _, group in itertools.groupby(ordered, key=lambda r: r["scores"][name]):
        members = list(group)
        new_positive = sum(r["gold"] for r in members)
        seen += len(members)
        right += new_positive
        numerator += new_positive * right / seen
    close(observed["average_precision"], numerator / len(positive))


def scalar_quantiles(values):
    values = sorted(values)
    result = []
    for p in (0, 0.25, 0.5, 0.75, 1):
        position = (len(values) - 1) * p
        low, high = math.floor(position), math.ceil(position)
        result.append(values[low] + (values[high] - values[low]) * (position - low))
    return result


def check_descriptive(rows, summary):
    test = [row for row in rows if row["split"] == "test"]
    indexed = {row["id"]: row for row in test}
    original = [row for row in test if row["view"] == "original"]
    assert set(summary["score_changes"]) == ALL_NAMES
    for name in ALL_NAMES:
        values = [
            r["scores"][name] - indexed[r["candidate_id"] + ":withheld"]["scores"][name]
            for r in original
        ]
        observed = summary["score_changes"][name]
        assert observed["candidates"] == 320
        close(observed["mean_original_minus_withheld"], math.fsum(values) / len(values))
        for actual, expected in zip(
            observed["quantiles_0_25_50_75_100"], scalar_quantiles(values), strict=True
        ):
            close(actual, expected)
    assert set(summary["calibration"]) == {"original", "withheld"}
    for view in ("original", "withheld"):
        members = [r for r in test if r["view"] == view]
        assert set(summary["calibration"][view]) == ALL_NAMES
        for name in ALL_NAMES:
            observed = summary["calibration"][view][name]
            if name == "short":
                assert not observed["applicable"]
                continue
            assert observed["applicable"] and observed["candidates"] == 320
            close(
                observed["brier"],
                math.fsum((r["scores"][name] - r["gold"]) ** 2 for r in members) / 320,
            )
            assert len(observed["bins"]) == 10
            count = 0
            for index, item in enumerate(observed["bins"]):
                selected = [
                    r
                    for r in members
                    if min(9, math.floor(10 * r["scores"][name])) == index
                ]
                assert item["lower"] == index / 10 and item["upper"] == (index + 1) / 10
                assert item["includes_upper"] == (index == 9)
                assert item["count"] == len(selected)
                count += len(selected)
                close(
                    item["mean_score"],
                    (
                        math.fsum(r["scores"][name] for r in selected) / len(selected)
                        if selected
                        else None
                    ),
                )
                close(
                    item["publisher_right_rate"],
                    (
                        sum(r["gold"] for r in selected) / len(selected)
                        if selected
                        else None
                    ),
                )
            assert count == 320


def check_public(selection, report):
    assert (
        report["status"] == "complete"
    ), "Strict recount cannot pass an inconclusive study"
    assert selection["selected_groups"] == len(selection["groups"]) == 240
    assert selection["development_groups"] == 80 and selection["test_groups"] == 160
    assert len({g["group_id"] for g in selection["groups"]}) == 240
    assert sum(g["split"] == "development" for g in selection["groups"]) == 80
    assert sum(g["split"] == "test" for g in selection["groups"]) == 160
    for group in selection["groups"]:
        assert len(group["candidates"]) == 2
        assert {c["gold"] for c in group["candidates"]} == {0, 1}
        assert all(type(c["gold"]) is int for c in group["candidates"])
    candidate_manifest = {
        c["id"]: (g["group_id"], g["split"], c["gold"])
        for g in selection["groups"]
        for c in g["candidates"]
    }
    assert len(candidate_manifest) == 480
    expected_ids = {
        f"{key}:{v}" for key in candidate_manifest for v in ("original", "withheld")
    }
    rows = report["rows"]
    assert len(rows) == len(expected_ids) == 960
    indexed = {r["id"]: r for r in rows}
    assert len(indexed) == len(rows) and set(indexed) == expected_ids
    for row in rows:
        assert (row["group_id"], row["split"], row["gold"]) == candidate_manifest[
            row["candidate_id"]
        ]
        assert row["id"] == row["candidate_id"] + ":" + row["view"]
        check_native_numbers(row)
        assert set(row["scores"]) == ALL_NAMES
        assert row["scores"] == expected_scores(row, report["fits"])
    dev = sorted(
        (r for r in rows if r["split"] == "development" and r["view"] == "original"),
        key=lambda r: r["candidate_id"],
    )
    assert len(dev) == 160
    assert set(report["fits"]) == {"l_cs", "l_ce", "l_cn"}
    assert set(report["metrics"]) == {"original", "withheld"}
    assert all(set(metrics) == ALL_NAMES for metrics in report["metrics"].values())
    assert set(report["thresholds"]) == ALL_NAMES
    for fit, signal in (("l_cs", "S"), ("l_ce", "E"), ("l_cn", "N")):
        check_fitted_coefficients(dev, report["fits"][fit], signal)
    test_groups = [g for g in selection["groups"] if g["split"] == "test"]
    assert len(test_groups) == 160
    pair_values = {}
    for view in ("original", "withheld"):
        test = [r for r in rows if r["split"] == "test" and r["view"] == view]
        assert len(test) == 320
        for name in ALL_NAMES:
            units = []
            for g in test_groups:
                ids = {c["gold"]: c["id"] for c in g["candidates"]}
                p = indexed[ids[1] + ":" + view]["scores"][name]
                n = indexed[ids[0] + ":" + view]["scores"][name]
                units.append(2 if p > n else 1 if p == n else 0)
            metric = report["metrics"][view][name]
            assert (
                metric["pairs"] == 160
                and metric["wins"] == units.count(2)
                and metric["ties"] == units.count(1)
            )
            assert metric["pair_half_units"] == sum(units)
            close(metric["pair_rank"], sum(units) / 320)
            check_secondary(test, name, metric)
            if view == "original":
                pair_values[name] = units
            setting = threshold_choice(dev, name)
            assert report["thresholds"][name]["setting"] == setting
            check_threshold(test, name, setting, report["thresholds"][name][view])
    check_descriptive(rows, report["secondary_descriptive"])
    primary = report["primary"]
    assert not primary["inconclusive"] and primary["proposed"] == "l_ce"
    assert primary["controls"] == list(CONTROL_NAMES) and primary["test_pairs"] == 160
    strongest = max(sum(pair_values[name]) for name in CONTROL_NAMES)
    delta = sum(pair_values["l_ce"]) - strongest
    assert primary["gain_half_units"] == delta
    close(primary["gain"], delta / 320)
    assert primary["strongest_controls"] == [
        name for name in CONTROL_NAMES if sum(pair_values[name]) == strongest
    ]
    boot = primary["bootstrap"]
    assert (
        boot["rng"] == "NumPy PCG64"
        and boot["seed"] == 20261128
        and boot["draws"] == 2000
    )
    assert len(boot["indices"]) == len(boot["differences"]) == 2000
    draws = (
        np.random.Generator(np.random.PCG64(20261128))
        .integers(0, 160, size=(2000, 160))
        .tolist()
    )
    assert boot["indices"] == draws
    differences = []
    for draw, saved in zip(draws, boot["differences"], strict=True):
        proposed = sum(pair_values["l_ce"][i] for i in draw)
        best = max(sum(pair_values[name][i] for i in draw) for name in CONTROL_NAMES)
        value = (proposed - best) / 320
        close(saved, value)
        differences.append(value)
    ordered = sorted(differences)
    interval = []
    for p in (0.025, 0.975):
        position = (len(ordered) - 1) * p
        low, high = math.floor(position), math.ceil(position)
        interval.append(
            ordered[low] + (ordered[high] - ordered[low]) * (position - low)
        )
    for actual, expected in zip(primary["interval95"], interval, strict=True):
        close(actual, expected)
    assert primary["target"] == 0.05
    assert primary["target_met"] == (delta * 100 >= 320 * 5 and interval[0] > 0)
    return {
        "rows": 960,
        "methods": 13,
        "dev_pairs": 80,
        "test_pairs": 160,
        "bootstrap_draws": 2000,
    }


def check_local_provenance(base, report):
    import subprocess

    frozen = load(base / "freeze.json")
    provenance = report["provenance"]
    assert sha((base / "freeze.json").read_bytes()) == provenance["freeze_sha256"]
    assert frozen["input_commit"] == provenance["input_commit"]
    assert (
        subprocess.check_output(
            ["git", "show", provenance["manifest_commit"] + ":freeze.json"], cwd=base
        )
        == (base / "freeze.json").read_bytes()
    )
    subprocess.run(
        [
            "git",
            "merge-base",
            "--is-ancestor",
            provenance["input_commit"],
            provenance["manifest_commit"],
        ],
        cwd=base,
        check=True,
    )
    subprocess.run(
        [
            "git",
            "merge-base",
            "--is-ancestor",
            provenance["manifest_commit"],
            provenance["run_head"],
        ],
        cwd=base,
        check=True,
    )
    for key in ("public_files", "private_inputs"):
        for name, expected in frozen[key].items():
            assert sha((base / name).read_bytes()) == expected
            if key == "public_files":
                committed = subprocess.check_output(
                    ["git", "show", frozen["input_commit"] + ":" + name], cwd=base
                )
                assert sha(committed) == expected
    import importlib.metadata
    import platform

    expected_environment = frozen["environment"]
    assert expected_environment["python"] == platform.python_version()
    assert expected_environment["system"] == platform.system()
    assert expected_environment["machine"] == platform.machine()
    assert expected_environment["installed_distributions"] == dict(
        sorted(
            (d.metadata["Name"].casefold().replace("_", "-"), d.version)
            for d in importlib.metadata.distributions()
        )
    )
    lock = load(base / "results/run-lock.json")
    assert lock["provenance"] == {
        key: provenance[key]
        for key in ("freeze_sha256", "input_commit", "manifest_commit", "run_head")
    }
    history = load(base / "sources/authored-fixture-history.json")
    for record in history["attempts"]:
        private = base / (
            "analysis/local/fixture-attempts/" + record["attempt_id"] + ".json"
        )
        assert sha(private.read_bytes()) == record["private_record_sha256"]
    fixture = load(base / "sources/authored-fixture-validation.json")
    assert fixture["passed"] and fixture["benchmark_source_forward_calls"] == 0
    for name, expected in fixture["code_sha256"].items():
        assert sha((base / name).read_bytes()) == expected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", action="store_true")
    args = parser.parse_args()
    from validate_receipts import check_public_native

    selection = load(BASE / "data/selection.json")
    report = load(BASE / "results/study.json")
    summary = check_public(selection, report)
    summary.update(
        check_public_native(
            selection,
            load(BASE / "data/request-manifest.json"),
            load(BASE / "sources/runtime-artifacts.json"),
            load(BASE / "sources/authored-fixture-history.json"),
            report,
        )
    )
    if args.public:
        scope = "Public numeric, cost and hash-identity recount; no source text, private full requests or fresh model execution revalidated"
    else:
        from validate_inputs import check_inputs
        from validate_receipts import check_local_native

        inputs = check_inputs(BASE)
        summary.update(check_local_native(BASE, inputs, report))
        check_local_provenance(BASE, report)
        scope = "Local source/selection/token reconstruction, all saved native receipts, fixed independent native recheck receipts, fits and outcomes; no additional model forwards"
    result = {"result": "pass", **summary, "scope": scope}
    output = BASE / (
        "results/validation-public.json"
        if args.public
        else "results/validation-local.json"
    )
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
