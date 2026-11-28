import datetime
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import ROOT, digest, runtime_paths, write_json
from native import NativeModel
from native_recheck import run as recheck
from prompts import requests_for


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reason", default="Authored adapter preflight")
    args = parser.parse_args()
    from transformers import AutoTokenizer

    question = "Which metal is used in the Vela relay?"
    document = "The Vela relay uses copper. The Luma gauge uses glass."
    candidates = [
        {
            "id": digest("authored|" + answer),
            "group_id": digest(question),
            "split": "authored",
            "question": question,
            "document": document,
            "answer": answer,
            "gold": gold,
        }
        for answer, gold in (
            ("The Vela relay uses copper.", 1),
            ("The Vela relay uses silver.", 0),
        )
    ]
    write_json(ROOT / "data/authored-fixtures.json", candidates)
    paths = runtime_paths()
    qt = AutoTokenizer.from_pretrained(paths["qwen"], local_files_only=True)
    mt = AutoTokenizer.from_pretrained(paths["minicheck"], local_files_only=True)
    requests = [
        row
        for candidate in candidates
        for row in requests_for(candidate, qt, mt)
        if row["view"] == "original"
    ]
    indexed = {row["id"]: row for row in requests}
    receipt_map = {}
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    log_path = ROOT / f"analysis/local/fixture-attempts/{stamp}.json"
    report = {
        "stage": "authored pre-score native adapter fixtures",
        "benchmark_source_forward_calls": 0,
        "semantics": "Fictional owned facts; model accuracy is not an assertion or a prompt-selection criterion",
        "production": [],
        "independent": [],
        "passed": False,
        "reason": args.reason,
    }
    write_json(log_path, report)
    try:
        for name in ("qwen", "minicheck"):
            loaded = NativeModel(name)
            try:
                for request in requests:
                    if request["model"] != name:
                        continue
                    try:
                        receipt = loaded.score(request)
                    except Exception as error:
                        report["production"].append(
                            {
                                "id": request["id"],
                                "status": "error",
                                "error_class": type(error).__name__,
                                "error": str(error),
                            }
                        )
                        raise
                    receipt_map[request["id"]] = receipt
                    report["production"].append(receipt)
                    write_json(log_path, report)
            finally:
                report.setdefault("production_forward_calls", {})[name] = loaded.calls
                write_json(log_path, report)
                loaded.close()
        for name in ("qwen", "minicheck"):
            result = recheck(
                name,
                candidates,
                indexed,
                receipt_map,
                views=("original",),
                progress_path=ROOT
                / f"analysis/local/fixture-attempts/{stamp}-{name}-progress.json",
            )
            report["independent"].append(result)
            write_json(log_path, report)
        report["passed"] = (
            len(receipt_map) == 10
            and report["production_forward_calls"] == {"qwen": 8, "minicheck": 2}
            and [row["forward_calls"] for row in report["independent"]] == [8, 2]
            and all(row["passed"] for row in report["independent"])
        )
        report["code_sha256"] = {
            path: digest((ROOT / path).read_bytes())
            for path in (
                "src/native.py",
                "src/native_recheck.py",
                "src/prompts.py",
                "src/artifacts.py",
                "src/common.py",
                "scripts/authored_fixtures.py",
            )
        }
        write_json(log_path, report)
        if not report["passed"]:
            raise RuntimeError(
                "Authored adapter comparison failed; original attempt retained"
            )
        write_json(ROOT / "sources/authored-fixture-validation.json", report)
    except Exception as error:
        report["error_class"] = type(error).__name__
        report["error"] = str(error)
        write_json(log_path, report)
        raise
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "qwen_calls": 16,
                "minicheck_calls": 4,
                "source_case_calls": 0,
                "private_attempt": str(log_path.relative_to(ROOT)),
            }
        )
    )


if __name__ == "__main__":
    main()
