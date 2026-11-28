"""Export validated numerical evidence; benchmark text stays local."""

import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((BASE / name).read_text())


def write(name, data):
    path = BASE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")


def main():
    result = read("results/study.json")
    assert result["status"] == "complete"
    assert read("results/validation-local.json")["result"] == "pass"
    assert read("results/validation-public.json")["result"] == "pass"
    digest = hashlib.sha256((BASE / "results/study.json").read_bytes()).hexdigest()
    groups = {}
    for row in result["rows"]:
        if row["split"] != "test":
            continue
        pair = groups.setdefault(row["group_id"], {})
        candidate = pair.setdefault(
            row["candidate_id"],
            {
                "id": row["candidate_id"],
                "gold": row["gold"],
                "words": row["answer_words"],
                "question_overlap": row["question_overlap"],
            },
        )
        candidate[row["view"]] = {
            "scores": row["scores"],
            "native": {key: row[key] for key in ("C", "S", "E", "N", "M")},
            "document_words": row["document_words"],
            "document_overlap": row["document_overlap"],
        }
    pairs = [
        {
            "id": key,
            "number": index + 1,
            "candidates": [groups[key][candidate] for candidate in sorted(groups[key])],
        }
        for index, key in enumerate(sorted(groups))
    ]
    assert len(pairs) == 160 and all(len(pair["candidates"]) == 2 for pair in pairs)
    summary = {
        "measurement_sha256": digest,
        "status": result["status"],
        "primary": {
            key: value for key, value in result["primary"].items() if key != "bootstrap"
        },
        "metrics": result["metrics"],
        "thresholds": result["thresholds"],
        "secondary": result["secondary_descriptive"],
        "native_costs": result["native_costs"],
        "runtime_ms": result["elapsed_source_to_report_ms"],
        "hero_pair": pairs[0],
        "selection": {
            key: read("data/selection.json")[key]
            for key in (
                "source_rows",
                "eligible_groups",
                "selected_groups",
                "development_groups",
                "test_groups",
                "candidates",
                "requests",
            )
        },
    }
    write("website/data/summary.json", summary)
    write("website/data/cases.json", {"measurement_sha256": digest, "pairs": pairs})
    template = (BASE / "website/template.html").read_text()
    template = template.replace(
        "@@STYLES@@", (BASE / "website/styles.css").read_text()
    ).replace("@@PAGE_TOOLS@@", (BASE / "website/page-tools.html").read_text())
    assert "@@" not in template
    (BASE / "website/index.html").write_text(template)
    print(
        json.dumps(
            {
                "pairs": len(pairs),
                "measurement_sha256": digest,
                "summary_bytes": (BASE / "website/data/summary.json").stat().st_size,
                "case_bytes": (BASE / "website/data/cases.json").stat().st_size,
            }
        )
    )


if __name__ == "__main__":
    main()
