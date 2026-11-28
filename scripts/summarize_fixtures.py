import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import ROOT, digest, read_json, write_json


def main():
    folder = ROOT / "analysis/local/fixture-attempts"
    attempts = []
    totals = {"qwen": 0, "minicheck": 0}
    for path in sorted(folder.glob("*.json")):
        if re.fullmatch(r"\d{8}T\d{12}Z\.json", path.name) is None:
            continue
        record = read_json(path)
        production = record.get("production_forward_calls", {})
        independent = {
            row["model"]: row["forward_calls"] for row in record.get("independent", [])
        }
        for model in ("qwen", "minicheck"):
            progress = path.with_name(path.stem + f"-{model}-progress.json")
            if progress.exists():
                independent[model] = max(
                    independent.get(model, 0), read_json(progress)["forward_calls"]
                )
            totals[model] += production.get(model, 0) + independent.get(model, 0)
        attempts.append(
            {
                "attempt_id": path.stem,
                "private_record_sha256": digest(path.read_bytes()),
                "passed": record["passed"],
                "reason": record.get(
                    "reason", "Initial approved authored adapter preflight"
                ),
                "production_forward_calls": production,
                "independent_forward_calls": independent,
                "code_sha256": record.get("code_sha256", {}),
            }
        )
    report = {
        "scope": "All retained authored pre-score adapter attempts; zero HaluEval model-forward calls",
        "attempts": attempts,
        "forward_calls": totals,
    }
    write_json(ROOT / "sources/authored-fixture-history.json", report)
    print(json.dumps({"attempts": len(attempts), "forward_calls": totals}))


if __name__ == "__main__":
    main()
