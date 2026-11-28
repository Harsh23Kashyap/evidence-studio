"""Owned numeric fixtures; these do not score benchmark text or load model weights."""

import copy
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from evaluate import evaluate_rows
from freeze import environment, verify
from validate_inputs import indexed_unique
from validate_receipts import check_receipt, compare_again
from validate_results import check_public


def numeric_fixture():
    groups, rows = [], []
    for i in range(240):
        split = "development" if i < 80 else "test"
        group_id = f"owned-group-{i:03d}"
        members = [
            {"id": f"owned-candidate-{i:03d}-{label}", "gold": label}
            for label in (0, 1)
        ]
        groups.append({"group_id": group_id, "split": split, "candidates": members})
        for candidate in members:
            for view in ("original", "withheld"):
                evidence = {"C": {"tokens": 2, "log_probability_sum": -2 * math.log(2)}}
                evidence.update(
                    {key: {"logits": [0.0, 0.0]} for key in ("S", "E", "N", "M")}
                )
                rows.append(
                    {
                        "id": candidate["id"] + ":" + view,
                        "candidate_id": candidate["id"],
                        "group_id": group_id,
                        "split": split,
                        "view": view,
                        "gold": candidate["gold"],
                        "answer_words": 4,
                        "document_words": 20,
                        "document_overlap": 0.5,
                        "question_overlap": 0.25,
                        "evidence": evidence,
                        **dict.fromkeys(("C", "S", "E", "N", "M"), 0.5),
                    }
                )
    selection = {
        "selected_groups": 240,
        "development_groups": 80,
        "test_groups": 160,
        "groups": groups,
    }
    return selection, evaluate_rows(rows, selection)


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.selection, cls.report = numeric_fixture()

    def test_full_owned_numeric_recount(self):
        summary = check_public(self.selection, self.report)
        self.assertEqual(summary["rows"], 960)
        self.assertEqual(self.report["primary"]["gain"], 0)
        self.assertFalse(self.report["primary"]["target_met"])

    def test_scalar_checker_handles_a_rounded_repeated_mean(self):
        value = 0.998447005087021
        self.assertNotEqual(math.fsum([value] * 160) / 160, value)
        selection, template = numeric_fixture()
        rows = copy.deepcopy(template["rows"])
        for row in rows:
            row.pop("scores")
            row["document_overlap"] = value
        report = evaluate_rows(rows, selection)
        for fit in report["fits"].values():
            self.assertEqual(fit["means"][3], value)
            self.assertEqual(fit["scales"][3], 1)
        check_public(selection, report)

    def test_raw_evidence_and_mean_are_in_primary_ceiling(self):
        selection, template = numeric_fixture()
        rows = copy.deepcopy(template["rows"])
        for row in rows:
            row.pop("scores")
            evidence_correct = row["gold"] == 1
            if row["split"] == "development":
                evidence_correct = not evidence_correct
            row["E"] = 0.8 if evidence_correct else 0.2
            row["evidence"]["E"]["logits"] = [math.log(row["E"]), math.log1p(-row["E"])]
        report = evaluate_rows(rows, selection)
        self.assertEqual(report["primary"]["strongest_controls"], ["E", "CE"])
        self.assertEqual(report["primary"]["gain"], -1)
        self.assertEqual(len(report["primary"]["controls"]), 12)
        check_public(selection, report)
        altered = copy.deepcopy(report)
        altered["primary"]["controls"] = altered["primary"]["controls"][:-2]
        with self.assertRaises(AssertionError):
            check_public(selection, altered)

    def test_truncated_bootstrap_cannot_claim_full_recount(self):
        changed = copy.deepcopy(self.report)
        changed["primary"]["bootstrap"]["indices"].pop()
        with self.assertRaises(AssertionError):
            check_public(self.selection, changed)

    def test_duplicate_public_row_is_rejected(self):
        changed = copy.deepcopy(self.report)
        changed["rows"][-1] = changed["rows"][0]
        with self.assertRaises(AssertionError):
            check_public(self.selection, changed)

    def test_changed_saved_native_arithmetic_is_rejected(self):
        changed = copy.deepcopy(self.report)
        changed["rows"][0]["evidence"]["C"]["log_probability_sum"] += 0.01
        with self.assertRaises(AssertionError):
            check_public(self.selection, changed)

    def test_raw_choice_receipt_arithmetic_and_identity(self):
        request = {
            "id": "owned:original:S",
            "probe": "S",
            "input_ids": [1, 2],
            "tokens": 2,
        }
        encoded = lambda value: json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        sha = lambda value: hashlib.sha256(value.encode()).hexdigest()
        request["input_sha256"] = sha(encoded(request["input_ids"]))
        identity = {"weight_sha256": "a" * 64, "config_sha256": "b" * 64}
        receipt = {
            "id": request["id"],
            "status": "ok",
            "request_sha256": sha(encoded(request)),
            "observed_input_sha256": request["input_sha256"],
            "tokens": 2,
            "device": "mps",
            "weight_dtype": "float32",
            "normalization_dtype": "CPU float64",
            "attention": "eager; all-one singleton mask; no cache",
            "value": 0.5,
            "choice_logits": [0, 0],
            "choice_probabilities": [0.5, 0.5],
            "positive_index": 0,
            "elapsed_ms": 1,
            **identity,
        }
        check_receipt(receipt, request, identity)
        for damage in (
            {"value": 0.6},
            {"elapsed_ms": -1},
            {"choice_logits": [0, 1]},
            {"observed_input_sha256": "c" * 64},
        ):
            with self.assertRaises(AssertionError):
                check_receipt(receipt | damage, request, identity)
        self.assertTrue(compare_again(receipt, copy.deepcopy(receipt))["passed"])
        self.assertFalse(
            compare_again(receipt, receipt | {"value": 0.500003})["passed"]
        )

    def test_duplicate_raw_receipt_is_rejected(self):
        with self.assertRaises(AssertionError):
            indexed_unique([{"id": "one"}, {"id": "one"}])

    def test_freeze_requires_committed_manifest_and_unchanged_inputs(self):
        import freeze

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)

            def git(*args):
                return (
                    subprocess.check_output(["git", *args], cwd=base).decode().strip()
                )

            git("init", "-q")
            git("config", "user.name", "Owned test")
            git("config", "user.email", "fixture@example.invalid")
            (base / "input.txt").write_text("owned fixture")
            (base / "FREEZE_INPUTS.txt").write_text("input.txt\n")
            git("add", "input.txt", "FREEZE_INPUTS.txt")
            git("commit", "-qm", "Input fixture")
            input_commit = git("rev-parse", "HEAD")
            manifest = {
                "input_commit": input_commit,
                "public_files": {
                    "input.txt": hashlib.sha256(
                        (base / "input.txt").read_bytes()
                    ).hexdigest()
                },
                "private_inputs": {},
                "environment": environment(),
            }
            (base / "freeze.json").write_text(json.dumps(manifest))
            with mock.patch.object(freeze, "PRIVATE_INPUTS", ()):
                with self.assertRaises(subprocess.CalledProcessError):
                    verify(base)
                git("add", "freeze.json")
                git("commit", "-qm", "Freeze fixture")
                self.assertEqual(verify(base)["input_commit"], input_commit)
                (base / "input.txt").write_text("changed input")
                with self.assertRaises(ValueError):
                    verify(base)


if __name__ == "__main__":
    unittest.main()
