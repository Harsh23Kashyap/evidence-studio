"""Independent audit of saved native receipts and their public scalar projection."""

import hashlib
import json
import math
import re
from pathlib import Path


def packed(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(value):
    return hashlib.sha256(
        value.encode() if isinstance(value, str) else value
    ).hexdigest()


def close(actual, expected, tolerance=1e-10):
    assert math.isfinite(actual) and math.isfinite(expected)
    assert abs(actual - expected) <= tolerance, (actual, expected)


def nonnegative(value):
    assert not isinstance(value, bool) and math.isfinite(value) and value >= 0


def unique(rows):
    result = {row["id"]: row for row in rows}
    assert len(result) == len(rows), "Duplicated native receipt"
    return result


def identities(artifacts):
    result = {}
    for name in ("qwen", "minicheck"):
        rows = {row["filename"]: row for row in artifacts if row["model"] == name}
        weight = "model.safetensors" if name == "qwen" else "pytorch_model.bin"
        result[name] = {
            "weight_sha256": rows[weight]["sha256"],
            "config_sha256": rows["config.json"]["sha256"],
        }
    return result


def expected_rechecks(selection):
    return {
        name: {
            f"{candidate}:{view}:{probe}"
            for candidate in selection["independent_check_candidate_ids"]
            for view in ("original", "withheld")
            for probe in probes
        }
        for name, probes in (("qwen", ("C", "S", "E", "N")), ("minicheck", ("M",)))
    }


def check_public_native(selection, manifest, artifacts, history, report):
    requests = unique(manifest)
    assert len(requests) == 4800
    model_ids = identities(artifacts)
    seen = set()
    for row in report["rows"]:
        assert set(row["evidence"]) == {"C", "S", "E", "N", "M"}
        for probe, detail in row["evidence"].items():
            key = row["id"] + ":" + probe
            assert key not in seen
            seen.add(key)
            request = requests[key]
            assert detail["id"] == key and detail["status"] == "ok"
            assert detail["observed_input_sha256"] == request["input_sha256"]
            assert re.fullmatch(r"[a-f0-9]{64}", detail["request_sha256"])
            assert all(
                detail[k] == value for k, value in model_ids[request["model"]].items()
            )
            assert (
                detail["input_tokens" if probe == "C" else "tokens"]
                == request["tokens"]
            )
            if probe == "C":
                assert detail["tokens"] == request["target_count"]
            nonnegative(detail["elapsed_ms"])
    assert seen == set(requests)
    native = report["native_validation"]
    assert native["passed"]
    expected = expected_rechecks(selection)
    assert len(native["reports"]) == 2
    assert {r["model"] for r in native["reports"]} == {"qwen", "minicheck"}
    for part in native["reports"]:
        assert part["passed"] and part["forward_calls"] == len(expected[part["model"]])
        observations = unique(part["rows"])
        assert set(observations) == expected[part["model"]]
        for row in observations.values():
            comparison = row["comparison"]
            assert row["status"] == "ok" and comparison["passed"]
            assert (
                comparison["exact_identity"]
                and comparison["same_six_decimal_measurement"]
            )
            nonnegative(comparison["max_logit_or_log_probability_difference"])
            nonnegative(comparison["probability_difference"])
            assert comparison["max_logit_or_log_probability_difference"] <= 1e-4
            assert comparison["probability_difference"] <= 1e-6
    costs = report["native_costs"]
    assert costs["source_model_forward_calls"] == {"qwen": 3840, "minicheck": 960}
    assert costs["independent_recheck_forward_calls"] == {"qwen": 32, "minicheck": 8}
    total = {"qwen": 0, "minicheck": 0}
    for attempt in history["attempts"]:
        for name in total:
            for stage in ("production_forward_calls", "independent_forward_calls"):
                n = attempt[stage].get(name, 0)
                assert type(n) is int and n >= 0
                total[name] += n
    assert (
        history["forward_calls"]
        == costs["all_prescore_authored_fixture_forward_calls"]
        == total
    )
    assert history["attempts"] and history["attempts"][-1]["passed"]
    assert costs["total_recorded_forward_calls"] == {
        name: costs["source_model_forward_calls"][name]
        + costs["independent_recheck_forward_calls"][name]
        + total[name]
        for name in total
    }
    assert costs["source_scored_causal_token_positions"] == sum(
        r["target_count"] for r in manifest if r["probe"] == "C"
    )
    assert type(costs["process_peak_rss_bytes_macOS"]) is int
    assert costs["process_peak_rss_bytes_macOS"] > 0
    assert (
        set(costs["model_loading_ms"])
        == set(costs["source_forward_and_normalization_ms"])
        == {"qwen", "minicheck"}
    )
    for name in total:
        nonnegative(costs["model_loading_ms"][name])
        expected_time = math.fsum(
            r["evidence"][probe]["elapsed_ms"]
            for r in report["rows"]
            for probe in (("C", "S", "E", "N") if name == "qwen" else ("M",))
        )
        close(costs["source_forward_and_normalization_ms"][name], expected_time, 1e-6)
    nonnegative(report["elapsed_source_to_report_ms"])
    for key in ("freeze_sha256", "source_receipts_sha256"):
        assert re.fullmatch(r"[a-f0-9]{64}", report["provenance"][key])
    for key in ("input_commit", "manifest_commit", "run_head"):
        assert re.fullmatch(r"[a-f0-9]{40}", report["provenance"][key])
    return {
        "source_receipts": 4800,
        "independent_native_rechecks": 40,
        "prescore_authored_calls": total,
    }


def check_receipt(receipt, request, model_identity, independent=False):
    assert receipt["id"] == request["id"] and receipt["status"] == "ok"
    assert receipt["request_sha256"] == sha(packed(request))
    assert (
        receipt["observed_input_sha256"]
        == request["input_sha256"]
        == sha(packed(request["input_ids"]))
    )
    assert all(receipt[key] == value for key, value in model_identity.items())
    nonnegative(receipt["elapsed_ms"])
    assert math.isfinite(receipt["value"]) and 0 <= receipt["value"] <= 1
    if not independent:
        assert receipt["tokens"] == len(request["input_ids"])
        assert receipt["device"] == "mps" and receipt["weight_dtype"] == "float32"
        assert receipt["normalization_dtype"] == "CPU float64"
        assert receipt["attention"] == "eager; all-one singleton mask; no cache"
    if request["probe"] == "C":
        n = len(request["target_ids"])
        assert request["target_ids"] == request["input_ids"][request["target_start"] :]
        assert receipt["target_count"] == n > 0
        assert all(
            len(receipt[key]) == n
            for key in ("target_logits", "log_normalizers", "target_log_probs")
        )
        for logit, normalizer, logprob in zip(
            receipt["target_logits"],
            receipt["log_normalizers"],
            receipt["target_log_probs"],
            strict=True,
        ):
            close(logprob, logit - normalizer, 1e-10)
            assert logprob <= 1e-10
        close(
            receipt["value"],
            math.exp(math.fsum(receipt["target_log_probs"]) / n),
            1e-12,
        )
    else:
        logits, probabilities = (
            receipt["choice_logits"],
            receipt["choice_probabilities"],
        )
        assert len(logits) == len(probabilities) == 2
        assert all(math.isfinite(v) for v in logits)
        exp = [math.exp(v - max(logits)) for v in logits]
        expected = [v / math.fsum(exp) for v in exp]
        for actual, value in zip(probabilities, expected, strict=True):
            close(actual, value, 1e-12)
        positive = 1 if request["probe"] == "M" else 0
        assert receipt["positive_index"] == positive
        close(receipt["value"], probabilities[positive], 1e-12)


def compare_again(original, repeat):
    from decimal import Decimal, ROUND_HALF_EVEN

    probability = [abs(original["value"] - repeat["value"])]
    logits = []
    for key in (
        "target_logits",
        "log_normalizers",
        "target_log_probs",
        "choice_logits",
    ):
        if key in original:
            assert len(original[key]) == len(repeat[key])
            logits.extend(
                abs(a - b) for a, b in zip(original[key], repeat[key], strict=True)
            )
    for key in ("target_log_probs", "choice_probabilities"):
        if key in original:
            transform = math.exp if key == "target_log_probs" else float
            assert len(original[key]) == len(repeat[key])
            probability.extend(
                abs(transform(a) - transform(b))
                for a, b in zip(original[key], repeat[key], strict=True)
            )
    exact = all(
        original[k] == repeat[k]
        for k in (
            "request_sha256",
            "observed_input_sha256",
            "weight_sha256",
            "config_sha256",
        )
    )
    rounded = lambda v: Decimal(str(v)).quantize(
        Decimal("0.000001"), rounding=ROUND_HALF_EVEN
    )
    same = rounded(original["value"]) == rounded(repeat["value"])
    return {
        "passed": exact
        and max(logits, default=0) <= 1e-4
        and max(probability) <= 1e-6
        and same,
        "exact_identity": exact,
        "max_logit_or_log_probability_difference": max(logits, default=0.0),
        "probability_difference": max(probability),
        "same_six_decimal_measurement": same,
    }


def check_local_native(base, inputs, report):
    base = Path(base)
    artifacts = json.loads((base / "sources/runtime-artifacts.json").read_text())
    paths = json.loads((base / "sources/local/runtime-paths.json").read_text())
    for entry in artifacts:
        path = Path(paths[entry["model"]]) / entry["filename"]
        assert path.stat().st_size == entry["bytes"]
        with path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == entry["sha256"]
    identities_by_model = identities(artifacts)
    raw = (base / "results/private/source-receipts.jsonl").read_bytes()
    assert sha(raw) == report["provenance"]["source_receipts_sha256"]
    receipts = unique([json.loads(line) for line in raw.splitlines()])
    assert set(receipts) == set(inputs["requests"])
    for key, request in inputs["requests"].items():
        check_receipt(receipts[key], request, identities_by_model[request["model"]])
    candidates = {c["id"]: c for c in inputs["candidates"]}
    import re as regex

    words = lambda text: set(regex.findall(r"\b\w+\b", text.casefold()))
    for row in report["rows"]:
        candidate = candidates[row["candidate_id"]]
        document = (
            candidate["document"]
            if row["view"] == "original"
            else "[No evidence supplied.]"
        )
        answer_words = words(candidate["answer"])
        assert row["answer_words"] == len(candidate["answer"].split())
        assert row["document_words"] == len(document.split())
        close(
            row["document_overlap"],
            (
                len(answer_words & words(document)) / len(answer_words)
                if answer_words
                else 0
            ),
        )
        close(
            row["question_overlap"],
            (
                len(answer_words & words(candidate["question"])) / len(answer_words)
                if answer_words
                else 0
            ),
        )
        for probe in ("C", "S", "E", "N", "M"):
            receipt = receipts[row["id"] + ":" + probe]
            close(row[probe], receipt["value"], 1e-12)
            expected = {
                k: receipt[k]
                for k in (
                    "id",
                    "status",
                    "request_sha256",
                    "observed_input_sha256",
                    "tokens",
                    "elapsed_ms",
                    "weight_sha256",
                    "config_sha256",
                )
            }
            if probe == "C":
                expected.update(
                    tokens=receipt["target_count"],
                    input_tokens=receipt["tokens"],
                    log_probability_sum=math.fsum(receipt["target_log_probs"]),
                )
            else:
                expected["logits"] = receipt["choice_logits"]
            assert row["evidence"][probe] == expected
    expected = expected_rechecks(inputs["selection"])
    repeats = json.loads((base / "results/private/native-recheck.json").read_text())
    assert len(repeats) == 2 and {r["model"] for r in repeats} == {"qwen", "minicheck"}
    projected = []
    for part in repeats:
        observations = unique(part["rows"])
        assert set(observations) == expected[part["model"]]
        assert part["passed"] and part["forward_calls"] == len(observations)
        progress = json.loads(
            (
                base / f"results/private/recheck-{part['model']}-progress.json"
            ).read_text()
        )
        assert (
            progress["forward_calls"] == part["forward_calls"]
            and progress["pending_request"] is None
        )
        assert progress["rows"] == part["rows"]
        for key, receipt in observations.items():
            request = inputs["requests"][key]
            check_receipt(
                receipt, request, identities_by_model[part["model"]], independent=True
            )
            comparison = compare_again(receipts[key], receipt)
            assert comparison == receipt["comparison"] and comparison["passed"]
        projected.append(
            {
                "model": part["model"],
                "forward_calls": part["forward_calls"],
                "passed": part["passed"],
                "rows": [
                    {k: r[k] for k in ("id", "status", "comparison")}
                    for r in part["rows"]
                ],
            }
        )
    assert report["native_validation"]["reports"] == projected
    return {
        "raw_native_receipts": len(receipts),
        "model_artifacts": len(artifacts),
        "local_native_rechecks": sum(len(v) for v in expected.values()),
    }
