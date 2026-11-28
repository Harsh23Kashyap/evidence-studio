"""Fake-model receipts exercise the audit, never the benchmark or a native model."""

import copy
import hashlib
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from study import build_numeric_rows
from validate_receipts import check_local_native, check_public_native, compare_again
from test_audit import numeric_fixture


def sha(value):
    return hashlib.sha256(
        value.encode() if isinstance(value, str) else value
    ).hexdigest()


def packed(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def fixture_receipt(request, identity):
    result = {
        "id": request["id"],
        "status": "ok",
        "request_sha256": sha(packed(request)),
        "observed_input_sha256": request["input_sha256"],
        "tokens": len(request["input_ids"]),
        "value": 0.5,
        "elapsed_ms": 1,
        "device": "mps",
        "weight_dtype": "float32",
        "normalization_dtype": "CPU float64",
        "attention": "eager; all-one singleton mask; no cache",
        **identity,
    }
    if request["probe"] == "C":
        result.update(
            target_count=2,
            target_logits=[0.0, 0.0],
            log_normalizers=[math.log(2)] * 2,
            target_log_probs=[-math.log(2)] * 2,
        )
    else:
        result.update(
            choice_logits=[0.0, 0.0],
            choice_probabilities=[0.5, 0.5],
            positive_index=1 if request["probe"] == "M" else 0,
        )
    return result


class ReceiptTests(unittest.TestCase):
    def test_full_local_saved_receipt_linkage_and_corruption(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            artifacts, paths, identities = [], {}, {}
            for model, weight in (
                ("qwen", "model.safetensors"),
                ("minicheck", "pytorch_model.bin"),
            ):
                paths[model] = str(base / model)
                identities[model] = {}
                for name, key in (
                    (weight, "weight_sha256"),
                    ("config.json", "config_sha256"),
                ):
                    path = base / model / name
                    path.parent.mkdir(exist_ok=True)
                    payload = ("Owned non-model fixture: " + model + name).encode()
                    path.write_bytes(payload)
                    artifacts.append(
                        {
                            "model": model,
                            "filename": name,
                            "sha256": sha(payload),
                            "bytes": len(payload),
                        }
                    )
                    identities[model][key] = sha(payload)
            dump(base / "sources/runtime-artifacts.json", artifacts)
            dump(base / "sources/local/runtime-paths.json", paths)
            candidates = [
                {
                    "id": key,
                    "group_id": "owned-group",
                    "split": "test",
                    "question": "Which metal is used?",
                    "document": "The fictional relay uses copper.",
                    "answer": "The relay uses " + answer + ".",
                    "gold": gold,
                }
                for key, answer, gold in (
                    ("owned-a", "copper", 1),
                    ("owned-b", "silver", 0),
                )
            ]
            requests, receipts = {}, {}
            for candidate in candidates:
                for view in ("original", "withheld"):
                    for probe in ("C", "S", "E", "N", "M"):
                        request = {
                            "id": candidate["id"] + ":" + view + ":" + probe,
                            "probe": probe,
                            "model": "minicheck" if probe == "M" else "qwen",
                            "input_ids": [1, 2, 3, 4],
                            "tokens": 4,
                            "input_sha256": sha(packed([1, 2, 3, 4])),
                        }
                        if probe == "C":
                            request.update(target_start=2, target_ids=[3, 4])
                        requests[request["id"]] = request
                        receipts[request["id"]] = fixture_receipt(
                            request, identities[request["model"]]
                        )
            raw = "".join(packed(r) + "\n" for r in receipts.values()).encode()
            source_path = base / "results/private/source-receipts.jsonl"
            source_path.parent.mkdir(parents=True)
            source_path.write_bytes(raw)
            parts = []
            for model in ("qwen", "minicheck"):
                repeated = []
                for key, request in requests.items():
                    if request["model"] == model:
                        repeat = copy.deepcopy(receipts[key])
                        repeat["comparison"] = compare_again(receipts[key], repeat)
                        repeated.append(repeat)
                part = {
                    "model": model,
                    "forward_calls": len(repeated),
                    "passed": True,
                    "rows": repeated,
                }
                parts.append(part)
                dump(
                    base / f"results/private/recheck-{model}-progress.json",
                    part | {"pending_request": None},
                )
            dump(base / "results/private/native-recheck.json", parts)
            public = [
                {
                    "model": p["model"],
                    "forward_calls": p["forward_calls"],
                    "passed": True,
                    "rows": [
                        {k: r[k] for k in ("id", "status", "comparison")}
                        for r in p["rows"]
                    ],
                }
                for p in parts
            ]
            inputs = {
                "selection": {
                    "independent_check_candidate_ids": [c["id"] for c in candidates]
                },
                "requests": requests,
                "candidates": candidates,
            }
            report = {
                "rows": build_numeric_rows(candidates, receipts),
                "native_validation": {"reports": public},
                "provenance": {"source_receipts_sha256": sha(raw)},
            }
            self.assertEqual(
                check_local_native(base, inputs, report)["raw_native_receipts"], 20
            )
            damaged = copy.deepcopy(report)
            damaged["rows"][0]["document_overlap"] += 0.01
            with self.assertRaises(AssertionError):
                check_local_native(base, inputs, damaged)
            parts[0]["rows"].pop()
            dump(base / "results/private/native-recheck.json", parts)
            with self.assertRaises(AssertionError):
                check_local_native(base, inputs, report)

    def test_public_native_gate_and_truncated_recheck(self):
        selection, report = numeric_fixture()
        selection["independent_check_candidate_ids"] = [
            c["id"]
            for g in selection["groups"]
            if g["split"] == "development"
            for c in g["candidates"]
        ][:2] + [
            c["id"]
            for g in selection["groups"]
            if g["split"] == "test"
            for c in g["candidates"]
        ][
            :2
        ]
        artifacts = [
            {"model": model, "filename": filename, "sha256": "a" * 64}
            for model, filename in (
                ("qwen", "config.json"),
                ("qwen", "model.safetensors"),
                ("minicheck", "config.json"),
                ("minicheck", "pytorch_model.bin"),
            )
        ]
        manifest = []
        for row in report["rows"]:
            for probe in ("C", "S", "E", "N", "M"):
                key = row["id"] + ":" + probe
                manifest.append(
                    {
                        "id": key,
                        "model": "minicheck" if probe == "M" else "qwen",
                        "input_sha256": "b" * 64,
                        "tokens": 4,
                        "probe": probe,
                        "target_count": 2,
                    }
                )
                row["evidence"][probe].update(
                    id=key,
                    status="ok",
                    request_sha256="c" * 64,
                    observed_input_sha256="b" * 64,
                    elapsed_ms=1,
                    weight_sha256="a" * 64,
                    config_sha256="a" * 64,
                )
                if probe == "C":
                    row["evidence"][probe]["input_tokens"] = 4
                else:
                    row["evidence"][probe]["tokens"] = 4
        parts = []
        for model, probes in (("qwen", ("C", "S", "E", "N")), ("minicheck", ("M",))):
            rows = [
                {
                    "id": key + ":" + view + ":" + probe,
                    "status": "ok",
                    "comparison": {
                        "passed": True,
                        "exact_identity": True,
                        "same_six_decimal_measurement": True,
                        "max_logit_or_log_probability_difference": 0,
                        "probability_difference": 0,
                    },
                }
                for key in selection["independent_check_candidate_ids"]
                for view in ("original", "withheld")
                for probe in probes
            ]
            parts.append(
                {
                    "model": model,
                    "forward_calls": len(rows),
                    "passed": True,
                    "rows": rows,
                }
            )
        history = {
            "attempts": [
                {
                    "passed": True,
                    "production_forward_calls": {"qwen": 8, "minicheck": 2},
                    "independent_forward_calls": {"qwen": 8, "minicheck": 2},
                }
            ],
            "forward_calls": {"qwen": 16, "minicheck": 4},
        }
        report.update(
            native_validation={"passed": True, "reports": parts},
            native_costs={
                "source_model_forward_calls": {"qwen": 3840, "minicheck": 960},
                "independent_recheck_forward_calls": {"qwen": 32, "minicheck": 8},
                "all_prescore_authored_fixture_forward_calls": history["forward_calls"],
                "total_recorded_forward_calls": {"qwen": 3888, "minicheck": 972},
                "source_scored_causal_token_positions": 1920,
                "process_peak_rss_bytes_macOS": 1,
                "model_loading_ms": {"qwen": 1, "minicheck": 1},
                "source_forward_and_normalization_ms": {"qwen": 3840, "minicheck": 960},
            },
            elapsed_source_to_report_ms=1,
            provenance={
                "freeze_sha256": "a" * 64,
                "source_receipts_sha256": "a" * 64,
                **dict.fromkeys(
                    ("input_commit", "manifest_commit", "run_head"), "a" * 40
                ),
            },
        )
        self.assertEqual(
            check_public_native(selection, manifest, artifacts, history, report)[
                "independent_native_rechecks"
            ],
            40,
        )
        report["native_validation"]["reports"][0]["rows"].pop()
        with self.assertRaises(AssertionError):
            check_public_native(selection, manifest, artifacts, history, report)


if __name__ == "__main__":
    unittest.main()
