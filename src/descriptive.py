"""Prespecified secondary summaries; none selects a method or threshold."""

import math

import numpy as np

from core import METHODS


def summarize(rows):
    test = [row for row in rows if row["split"] == "test"]
    indexed = {row["id"]: row for row in test}
    original = [row for row in test if row["view"] == "original"]
    changes = {}
    for name in METHODS:
        values = [
            row["scores"][name]
            - indexed[row["candidate_id"] + ":withheld"]["scores"][name]
            for row in original
        ]
        changes[name] = {
            "candidates": len(values),
            "mean_original_minus_withheld": math.fsum(values) / len(values),
            "quantiles_0_25_50_75_100": np.quantile(
                values, [0, 0.25, 0.5, 0.75, 1], method="linear"
            ).tolist(),
        }
    calibration = {}
    for view in ("original", "withheld"):
        members = [row for row in test if row["view"] == view]
        calibration[view] = {}
        for name in METHODS:
            if name == "short":
                calibration[view][name] = {
                    "applicable": False,
                    "reason": "Negative word count is not a probability-scale score",
                }
                continue
            bins = []
            for index in range(10):
                selected = [
                    row
                    for row in members
                    if min(9, int(row["scores"][name] * 10)) == index
                ]
                bins.append(
                    {
                        "lower": index / 10,
                        "upper": (index + 1) / 10,
                        "includes_upper": index == 9,
                        "count": len(selected),
                        "mean_score": (
                            math.fsum(row["scores"][name] for row in selected)
                            / len(selected)
                            if selected
                            else None
                        ),
                        "publisher_right_rate": (
                            sum(row["gold"] for row in selected) / len(selected)
                            if selected
                            else None
                        ),
                    }
                )
            calibration[view][name] = {
                "applicable": True,
                "candidates": len(members),
                "brier": math.fsum(
                    (row["scores"][name] - row["gold"]) ** 2 for row in members
                )
                / len(members),
                "bins": bins,
            }
    return {
        "scope": "Balanced saved-candidate descriptive test summaries; no deployed-prevalence calibration or safety claim",
        "score_changes": changes,
        "calibration": calibration,
    }
