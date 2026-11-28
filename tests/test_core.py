import copy
import math
import sys
import unittest
import tempfile
from unittest import mock
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import canonical, digest
from core import (
    calibrated_score,
    fit_calibrator,
    quantize,
    rank_metrics,
    select_threshold,
    threshold_metrics,
)
from native import validate_request
from native_recheck import compare
from evaluate import fit_development, validate_rows
from study import reserve_outputs
from validate_results import check_fitted_coefficients


class CoreTests(unittest.TestCase):
    def test_decimal_tie_precision(self):
        self.assertEqual(quantize(0.5000005), 0.5)
        self.assertEqual(quantize(0.5000015), 0.500002)
        with self.assertRaises(ValueError):
            quantize(float("nan"))

    def test_rank_metrics_with_ties(self):
        values = rank_metrics([0.8, 0.4, 0.4, 0.1], [1, 0, 1, 0])
        self.assertEqual(values["auroc"], 0.875)
        self.assertAlmostEqual(values["average_precision"], 5 / 6)
        self.assertIsNone(rank_metrics([1], [1])["auroc"])

    def test_mismatched_score_labels_rejected(self):
        with self.assertRaises(ValueError):
            rank_metrics([0.2, 0.9], [1])

    def test_development_threshold_boundary(self):
        scores = [0.6] * 40 + [0.1] * 20
        labels = [1] * 32 + [0] * 8 + [1] * 10 + [0] * 10
        setting = select_threshold(scores, labels)
        self.assertEqual(setting["threshold"], 0.6)
        self.assertEqual(setting["development_accepted"], 40)
        observed = threshold_metrics(scores, labels, setting)
        self.assertEqual(observed["wrong_accepted"], 8)
        self.assertEqual(observed["selective_error"], 0.2)

    def test_no_qualified_threshold_is_undefined(self):
        setting = select_threshold([1.0] * 20, [1] * 20)
        self.assertEqual(setting["kind"], "abstain_all")
        result = threshold_metrics([1.0] * 20, [1] * 20, setting)
        self.assertEqual(result["accepted"], 0)
        self.assertIsNone(result["selective_error"])
        self.assertEqual(result["right_candidate_false_refusal_rate"], 1)

    def test_balanced_constant_logistic_optimum(self):
        fit = fit_calibrator(np.zeros((4, 6)), [0, 1, 0, 1])
        self.assertTrue(fit["converged"])
        self.assertEqual(fit["coefficients"], [0.0] * 7)
        self.assertEqual(fit["gradient_inf"], 0)
        self.assertEqual(calibrated_score(fit, [0] * 6), 0.5)

    def test_nonzero_constant_features_have_unit_scale(self):
        raw = np.tile([math.log1p(4), 0.5, math.log1p(20), 0.25, 0.5, 0.25], (160, 1))
        fit = fit_calibrator(raw, [0, 1] * 80)
        self.assertEqual(fit["scales"], [1.0] * 6)
        self.assertEqual(fit["means"], raw[0].tolist())
        self.assertEqual(fit["coefficients"], [0.0] * 7)

    def test_logistic_optimum_satisfies_scalar_equation(self):
        x = np.zeros((10, 6))
        x[:5, 0], x[5:, 0] = -1, 1
        fit = fit_calibrator(x, [0] * 5 + [1] * 5)
        self.assertTrue(fit["converged"])
        intercept, weight = fit["coefficients"][:2]
        self.assertAlmostEqual(intercept, 0)
        self.assertLess(abs(weight - 10 / (1 + math.exp(weight))), 1e-8)

    def test_failed_fit_cannot_silently_predict(self):
        with self.assertRaises(ValueError):
            calibrated_score({"converged": False}, [0] * 6)

    def test_causal_targets_must_be_actual_suffix(self):
        ids = [1, 2, 3, 4]
        request = {
            "model": "qwen",
            "probe": "C",
            "input_ids": ids,
            "tokens": 4,
            "input_sha256": digest(canonical(ids)),
            "target_start": 2,
            "target_ids": [3, 4],
        }
        validate_request(request)
        damaged = request | {"target_start": 1}
        with self.assertRaises(ValueError):
            validate_request(damaged)
        with self.assertRaises(ValueError):
            validate_request(request | {"input_sha256": "0" * 64})

    def test_native_recheck_rejects_value_and_provenance_changes(self):
        original = {
            "status": "ok",
            "value": 0.5,
            "choice_logits": [0.0, 0.0],
            "choice_probabilities": [0.5, 0.5],
            **{
                key: "0" * 64
                for key in (
                    "request_sha256",
                    "observed_input_sha256",
                    "weight_sha256",
                    "config_sha256",
                )
            },
        }
        self.assertTrue(compare(original, copy.deepcopy(original))["passed"])
        altered = copy.deepcopy(original)
        altered["value"] = 0.500003
        self.assertFalse(compare(original, altered)["passed"])
        altered = original | {"weight_sha256": "1" * 64}
        self.assertFalse(compare(original, altered)["passed"])
        altered = original | {"choice_logits": [0.0]}
        self.assertFalse(compare(original, altered)["passed"])

    def test_development_fit_cannot_observe_test_labels_or_features(self):
        rows = []
        for split in ("development", "test"):
            for i, gold in enumerate((0, 1, 0, 1)):
                rows.append(
                    {
                        "candidate_id": split + str(i),
                        "split": split,
                        "view": "original",
                        "gold": gold,
                        "C": 0.25 + 0.5 * gold,
                        "S": 0.4 + 0.2 * gold,
                        "E": 0.45 + 0.1 * gold,
                        "N": 0.48 + 0.04 * gold,
                        "answer_words": 4,
                        "document_words": 20,
                        "document_overlap": 0.5,
                        "question_overlap": 0.2,
                    }
                )
        original = fit_development(rows)
        changed = copy.deepcopy(rows)
        for row in changed:
            if row["split"] == "test":
                row["gold"] = 1 - row["gold"]
                row["C"], row["S"], row["E"], row["N"] = 0.001, 0.999, 0.02, 0.98
                row["answer_words"] = 38
        self.assertEqual(fit_development(changed), original)
        dev = sorted(
            (r for r in rows if r["split"] == "development"),
            key=lambda r: r["candidate_id"],
        )
        check_fitted_coefficients(dev, original["l_cs"], "S")
        damaged = copy.deepcopy(original["l_cs"])
        damaged["coefficients"][1] += 0.05
        with self.assertRaises(AssertionError):
            check_fitted_coefficients(dev, damaged, "S")

    def test_duplicate_measurement_cannot_hide_a_missing_view(self):
        selection = {
            "groups": [
                {
                    "group_id": "g",
                    "split": "test",
                    "candidates": [{"id": "a", "gold": 1}, {"id": "b", "gold": 0}],
                }
            ]
        }
        rows = [
            {
                "id": key + ":" + view,
                "candidate_id": key,
                "group_id": "g",
                "split": "test",
                "view": view,
                "gold": label,
                **dict.fromkeys(("C", "S", "E", "N", "M"), 0.5),
            }
            for key, label in (("a", 1), ("b", 0))
            for view in ("original", "withheld")
        ]
        validate_rows(rows, selection)
        rows[-1] = copy.deepcopy(rows[0])
        with self.assertRaises(ValueError):
            validate_rows(rows, selection)

    def test_existing_source_outputs_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            target = base / "results/study.json"
            target.parent.mkdir()
            target.write_text("original evidence")
            with self.assertRaises(RuntimeError):
                reserve_outputs(base)
            self.assertEqual(target.read_text(), "original evidence")
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            reserve_outputs(base)
            with self.assertRaises(FileExistsError):
                reserve_outputs(base)

    def test_rejected_freeze_blocks_model_loading(self):
        import study

        with mock.patch.object(
            study, "verify", side_effect=RuntimeError("uncommitted freeze")
        ), mock.patch.object(study, "NativeModel") as loader:
            with self.assertRaises(RuntimeError):
                study.execute()
            loader.assert_not_called()


if __name__ == "__main__":
    unittest.main()
