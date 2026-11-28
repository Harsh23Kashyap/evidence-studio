import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from validate_inputs import check_inputs


def main():
    base = Path(__file__).resolve().parents[1]
    checked = check_inputs(base)
    report = {
        "result": "pass",
        **checked["summary"],
        "scope": "Independent full source eligibility, ranked selection, split, publisher labels, all prompt/token requests and public/private manifest reconstruction; zero model forwards",
    }
    (base / "data/format-check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
