import math

import numpy as np

from common import canonical, digest
from core import (
    CONTROLS,
    METHODS,
    features,
    fit_calibrator,
    pair_ranking,
    rank_metrics,
    scores_for,
    select_threshold,
    threshold_metrics,
)


def validate_rows(rows, selection):
    expected = {
        f'{candidate["id"]}:{view}'
        for group in selection["groups"]
        for candidate in group["candidates"]
        for view in ("original", "withheld")
    }
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)) or set(ids) != expected:
        raise ValueError(
            "Numeric measurement rows are incomplete, duplicated or unknown"
        )
    manifest = {
        candidate["id"]: (group["group_id"], group["split"], candidate["gold"])
        for group in selection["groups"]
        for candidate in group["candidates"]
    }
    for row in rows:
        if (row["group_id"], row["split"], row["gold"]) != manifest[
            row["candidate_id"]
        ]:
            raise ValueError(
                "Measurement split/label identity differs from source selection"
            )
        if row["id"] != f'{row["candidate_id"]}:{row["view"]}':
            raise ValueError("Measurement view identity mismatch")
        if any(
            not math.isfinite(row[key]) or not 0 <= row[key] <= 1
            for key in ("C", "S", "E", "N", "M")
        ):
            raise ValueError(
                "Native measurement is missing, nonfinite or outside [0,1]"
            )
    return rows


def fit_development(rows):
    development = sorted(
        (
            row
            for row in rows
            if row["split"] == "development" and row["view"] == "original"
        ),
        key=lambda row: row["candidate_id"],
    )
    fits = {}
    for name, signal in (("l_cs", "S"), ("l_ce", "E"), ("l_cn", "N")):
        fit = fit_calibrator(
            [features(row, signal) for row in development],
            [row["gold"] for row in development],
        )
        fit["development_ids_sha256"] = digest(
            canonical([row["candidate_id"] for row in development])
        )
        fits[name] = fit
    return fits


def evaluate_rows(rows, selection):
    validate_rows(rows, selection)
    fits = fit_development(rows)
    failed = [name for name, fit in fits.items() if not fit["converged"]]
    if failed:
        return {
            "status": "inconclusive",
            "fits": fits,
            "rows": rows,
            "primary": {
                "inconclusive": True,
                "target_met": False,
                "reason": "Declared calibrator did not converge",
                "failed_fits": failed,
            },
        }
    scored = [row | {"scores": scores_for(row, fits)} for row in rows]
    metrics = {}
    test_groups = [group for group in selection["groups"] if group["split"] == "test"]
    pair_units = {}
    for view in ("original", "withheld"):
        test = sorted(
            (row for row in scored if row["split"] == "test" and row["view"] == view),
            key=lambda row: row["candidate_id"],
        )
        indexed = {row["candidate_id"]: row["scores"] for row in test}
        metrics[view] = {}
        for method in METHODS:
            ranks = pair_ranking(test_groups, indexed, method)
            units = [int(2 * value) for value in ranks]
            metrics[view][method] = {
                "pairs": len(ranks),
                "wins": units.count(2),
                "ties": units.count(1),
                "pair_half_units": sum(units),
                "pair_rank": sum(units) / (2 * len(units)),
                **rank_metrics(
                    [row["scores"][method] for row in test],
                    [row["gold"] for row in test],
                ),
            }
            if view == "original":
                pair_units[method] = np.asarray(units, dtype=np.int64)
    original_metrics = metrics["original"]
    strongest_units = max(
        original_metrics[name]["pair_half_units"] for name in CONTROLS
    )
    gain_units = original_metrics["l_ce"]["pair_half_units"] - strongest_units
    denominator = 2 * len(test_groups)
    gain = gain_units / denominator
    random = np.random.Generator(np.random.PCG64(20261128))
    indices = random.integers(0, len(test_groups), size=(2000, len(test_groups)))
    differences = []
    for draw in indices:
        proposed = int(pair_units["l_ce"][draw].sum())
        comparator = max(int(pair_units[name][draw].sum()) for name in CONTROLS)
        differences.append((proposed - comparator) / denominator)
    interval = np.quantile(differences, [0.025, 0.975], method="linear").tolist()
    thresholds = {}
    dev = sorted(
        (
            row
            for row in scored
            if row["split"] == "development" and row["view"] == "original"
        ),
        key=lambda row: row["candidate_id"],
    )
    for method in METHODS:
        setting = select_threshold(
            [row["scores"][method] for row in dev], [row["gold"] for row in dev]
        )
        thresholds[method] = {"setting": setting}
        for view in ("original", "withheld"):
            test = sorted(
                (
                    row
                    for row in scored
                    if row["split"] == "test" and row["view"] == view
                ),
                key=lambda row: row["candidate_id"],
            )
            thresholds[method][view] = threshold_metrics(
                [row["scores"][method] for row in test],
                [row["gold"] for row in test],
                setting,
            )
    from descriptive import summarize

    return {
        "status": "complete",
        "secondary_descriptive": summarize(scored),
        "fits": fits,
        "rows": scored,
        "metrics": metrics,
        "thresholds": thresholds,
        "primary": {
            "inconclusive": False,
            "proposed": "l_ce",
            "controls": list(CONTROLS),
            "test_pairs": len(test_groups),
            "gain_half_units": gain_units,
            "gain": gain,
            "interval95": interval,
            "target": 0.05,
            "target_met": gain_units * 100 >= denominator * 5 and interval[0] > 0,
            "strongest_controls": [
                name
                for name in CONTROLS
                if original_metrics[name]["pair_half_units"] == strongest_units
            ],
            "bootstrap": {
                "rng": "NumPy PCG64",
                "seed": 20261128,
                "draws": 2000,
                "indices": indices.tolist(),
                "differences": differences,
            },
        },
    }
