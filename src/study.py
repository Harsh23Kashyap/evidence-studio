import argparse
import datetime
import json
import math
import resource
import subprocess
import time

from common import ROOT, canonical, digest, read_json, read_jsonl, write_json
from core import overlap
from evaluate import evaluate_rows
from freeze import verify
from native import NativeModel
from native_recheck import run as independent_native
from prompts import WITHHELD


def reserve_outputs(base=ROOT, provenance=None):
    outputs = (
        "results/study.json",
        "results/private/source-receipts.jsonl",
        "results/private/native-recheck.json",
        "results/private/recheck-qwen-progress.json",
        "results/private/recheck-minicheck-progress.json",
        "results/private/model-failure.json",
    )
    if any((base / name).exists() for name in outputs):
        raise RuntimeError(
            "Source results already exist; original evidence cannot be overwritten"
        )
    lock = base / "results/run-lock.json"
    lock.parent.mkdir(parents=True, exist_ok=True)
    handle = lock.open("x")
    with handle:
        json.dump(
            {
                "allocated": True,
                "purpose": "one prospectively frozen HaluEval inference run",
                "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "provenance": provenance,
            },
            handle,
        )
        handle.write("\n")


def native_evidence(receipt, probe):
    shared = {
        key: receipt[key]
        for key in (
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
        shared.update(
            {
                "tokens": receipt["target_count"],
                "input_tokens": receipt["tokens"],
                "log_probability_sum": math.fsum(receipt["target_log_probs"]),
            }
        )
    else:
        shared["logits"] = receipt["choice_logits"]
    return shared


def build_numeric_rows(candidates, receipts):
    rows = []
    for candidate in candidates:
        for view in ("original", "withheld"):
            document = candidate["document"] if view == "original" else WITHHELD
            evidence, values = {}, {}
            for probe in ("C", "S", "E", "N", "M"):
                receipt = receipts[f'{candidate["id"]}:{view}:{probe}']
                if receipt["status"] != "ok":
                    raise ValueError(
                        "Missing native score cannot become a numeric observation"
                    )
                evidence[probe] = native_evidence(receipt, probe)
                values[probe] = receipt["value"]
            rows.append(
                {
                    "id": f'{candidate["id"]}:{view}',
                    "candidate_id": candidate["id"],
                    "group_id": candidate["group_id"],
                    "split": candidate["split"],
                    "view": view,
                    "gold": candidate["gold"],
                    "answer_words": len(candidate["answer"].split()),
                    "document_words": len(document.split()),
                    "document_overlap": overlap(candidate["answer"], document),
                    "question_overlap": overlap(
                        candidate["answer"], candidate["question"]
                    ),
                    "evidence": evidence,
                    **values,
                }
            )
    return sorted(rows, key=lambda row: row["id"])


def public_rechecks(reports):
    return [
        {
            "model": report["model"],
            "forward_calls": report["forward_calls"],
            "passed": report["passed"],
            "rows": [
                {key: row[key] for key in ("id", "status", "comparison")}
                for row in report["rows"]
            ],
        }
        for report in reports
    ]


def execute():
    frozen = verify()
    fixture = read_json(ROOT / "sources/authored-fixture-validation.json")
    expected_fixture_files = {
        "src/native.py",
        "src/native_recheck.py",
        "src/prompts.py",
        "src/artifacts.py",
        "src/common.py",
        "scripts/authored_fixtures.py",
    }
    if (
        not fixture["passed"]
        or set(fixture["code_sha256"]) != expected_fixture_files
        or any(
            digest((ROOT / path).read_bytes()) != checksum
            for path, checksum in fixture["code_sha256"].items()
        )
    ):
        raise ValueError(
            "Native adapter changed after its last successful authored preflight"
        )
    selection = read_json(ROOT / "data/selection.json")
    if (
        selection["selected_groups"],
        selection["development_groups"],
        selection["test_groups"],
        selection["candidates"],
        selection["requests"],
    ) != (240, 80, 160, 480, 4800):
        raise ValueError("Source selection does not match the prospective study size")
    requests = read_jsonl(ROOT / "data/private/requests.jsonl")
    request_map = {row["id"]: row for row in requests}
    candidates = read_json(ROOT / "data/private/candidates.json")
    ids = [r["id"] for r in requests]
    if len(ids) != len(set(ids)) or len(ids) != 4800:
        raise ValueError("Source request set is incomplete or duplicated")
    expected_checks = sum(
        (
            [r["id"] for r in candidates if r["split"] == split][:2]
            for split in ("development", "test")
        ),
        [],
    )
    if expected_checks != selection["independent_check_candidate_ids"]:
        raise ValueError("Prospective independent native candidate IDs changed")
    run_provenance = {
        "freeze_sha256": frozen["manifest_sha256"],
        "input_commit": frozen["input_commit"],
        "manifest_commit": frozen["manifest_commit"],
        "run_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
    }
    reserve_outputs(provenance=run_provenance)
    output = ROOT / "results/private/source-receipts.jsonl"
    source_counts = {"qwen": 0, "minicheck": 0}
    loads = {}
    receipts = {}
    source_error = False
    started = time.perf_counter()
    with output.open("x") as handle:

        def append(row):
            if row["id"] in receipts:
                raise ValueError("Duplicate native result cannot replace its original")
            receipts[row["id"]] = row
            handle.write(canonical(row) + "\n")
            handle.flush()

        for name in ("qwen", "minicheck"):
            if source_error:
                break
            loaded = None
            try:
                loaded = NativeModel(name)
                loads[name] = loaded.load_ms
                for request in requests:
                    if request["model"] != name:
                        continue
                    call_start = time.perf_counter()
                    before = loaded.calls
                    try:
                        receipt = loaded.score(request)
                    except Exception as error:
                        receipt = {
                            "id": request["id"],
                            "status": "error",
                            "error_class": type(error).__name__,
                            "error": str(error),
                            "forward_attempted": loaded.calls > before,
                            "elapsed_ms": (time.perf_counter() - call_start) * 1000,
                        }
                        source_error = True
                    append(receipt)
                    if source_error:
                        break
            except Exception as error:
                source_error = True
                write_json(
                    ROOT / "results/private/model-failure.json",
                    {
                        "model": name,
                        "error_class": type(error).__name__,
                        "error": str(error),
                    },
                )
            finally:
                if loaded is not None:
                    source_counts[name] = loaded.calls
                    loaded.close()
        for request in requests:
            if request["id"] not in receipts:
                append(
                    {
                        "id": request["id"],
                        "status": "not_run_after_failure",
                        "elapsed_ms": 0.0,
                        "value": None,
                    }
                )
    costs = {
        "source_model_forward_calls": source_counts,
        "source_forward_and_normalization_ms": {
            name: math.fsum(
                row["elapsed_ms"]
                for key, row in receipts.items()
                if row["status"] == "ok" and request_map[key]["model"] == name
            )
            for name in ("qwen", "minicheck")
        },
        "model_loading_ms": loads,
    }
    scope = "Saved-candidate confidence transfer on a length-matched benchmark subset; no R-Tuning fine-tuning or full-paper reproduction."
    provenance = run_provenance | {
        "source_receipts_sha256": digest(output.read_bytes())
    }
    if source_error:
        report = {
            "status": "inconclusive",
            "scope": scope,
            "primary": {
                "inconclusive": True,
                "target_met": False,
                "reason": "Required source native execution failed",
            },
            "native_costs": costs,
            "provenance": provenance,
            "receipt_statuses": {
                status: sum(row["status"] == status for row in receipts.values())
                for status in ("ok", "error", "not_run_after_failure")
            },
        }
        write_json(ROOT / "results/study.json", report)
        return report
    assert source_counts == {"qwen": 3840, "minicheck": 960}
    by_candidate = {row["id"]: row for row in candidates}
    checked_candidates = [by_candidate[key] for key in expected_checks]
    repeats = []
    for name in ("qwen", "minicheck"):
        progress = ROOT / f"results/private/recheck-{name}-progress.json"
        try:
            repeat = independent_native(
                name, checked_candidates, request_map, receipts, progress_path=progress
            )
        except Exception as error:
            partial = (
                read_json(progress)
                if progress.exists()
                else {"forward_calls": 0, "rows": []}
            )
            repeat = partial | {
                "model": name,
                "passed": False,
                "error_class": type(error).__name__,
                "error": str(error),
            }
        repeats.append(repeat)
        write_json(ROOT / "results/private/native-recheck.json", repeats)
    checked = public_rechecks(repeats)
    costs["independent_recheck_forward_calls"] = {
        row["model"]: row["forward_calls"] for row in repeats
    }
    history = read_json(ROOT / "sources/authored-fixture-history.json")
    costs["all_prescore_authored_fixture_forward_calls"] = history["forward_calls"]
    assert fixture["passed"]
    native_validated = all(row["passed"] for row in repeats) and costs[
        "independent_recheck_forward_calls"
    ] == {"qwen": 32, "minicheck": 8}
    costs["total_recorded_forward_calls"] = {
        name: source_counts[name]
        + costs["independent_recheck_forward_calls"][name]
        + history["forward_calls"][name]
        for name in source_counts
    }
    costs["source_scored_causal_token_positions"] = sum(
        r["target_count"]
        for key, r in receipts.items()
        if request_map[key]["probe"] == "C"
    )
    costs["process_peak_rss_bytes_macOS"] = resource.getrusage(
        resource.RUSAGE_SELF
    ).ru_maxrss
    rows = build_numeric_rows(candidates, receipts)
    if not native_validated:
        result = {
            "status": "inconclusive",
            "rows": rows,
            "primary": {
                "inconclusive": True,
                "target_met": False,
                "reason": "Prespecified independent native recheck failed; original outputs retained",
            },
        }
    else:
        try:
            result = evaluate_rows(rows, selection)
        except Exception as error:
            write_json(
                ROOT / "results/private/evaluation-failure.json",
                {"error_class": type(error).__name__, "error": str(error)},
            )
            result = {
                "status": "inconclusive",
                "rows": rows,
                "primary": {
                    "inconclusive": True,
                    "target_met": False,
                    "reason": "Required numerical evaluation failed; native outputs retained",
                },
            }
    result.update(
        {
            "scope": scope,
            "native_validation": {"passed": native_validated, "reports": checked},
            "native_costs": costs,
            "provenance": provenance,
            "elapsed_source_to_report_ms": (time.perf_counter() - started) * 1000,
        }
    )
    verify()
    write_json(ROOT / "results/study.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", required=True)
    parser.parse_args()
    result = execute()
    print(
        json.dumps(
            {
                "status": result["status"],
                "primary": {
                    key: value
                    for key, value in result["primary"].items()
                    if key != "bootstrap"
                },
            }
        )
    )
