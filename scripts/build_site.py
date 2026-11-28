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


def initial_channels(pair):
    candidate = pair["candidates"][0]
    channels = [
        ("C", "Answer likelihood"),
        ("S", "Internal certainty"),
        ("E", "Evidence certainty"),
        ("N", "Neutral certainty"),
        ("M", "MiniCheck support"),
    ]
    rows = []
    for key, name in channels:
        original = candidate["original"]["native"][key]
        withheld = candidate["withheld"]["native"][key]
        x_original, x_withheld = 10 + 200 * original, 10 + 200 * withheld
        rows.append(
            f"""<li class="channel" data-probe="{key}" data-present="{original}" data-withheld="{withheld}"><div class="channel-name"><b>{key}</b><span>{name}</span></div><svg class="channel-plot" viewBox="0 0 220 24" aria-hidden="true"><path d="M10 12h200" stroke="#D5D7DB" stroke-width="2"/><path d="M{x_original} 12H{x_withheld}" stroke="#7A7F88" stroke-width="2"/><circle cx="{x_original}" cy="12" r="5" fill="#754B56"/><circle cx="{x_withheld}" cy="12" r="4" fill="#F6F6F7" stroke="#3F6865" stroke-width="2"/></svg><div class="channel-values"><span class="original-value"><span class="sr-only">Source present </span>{original:.3f}</span><span class="withheld-value"><span class="sr-only">Source withheld </span>{withheld:.3f}</span></div></li>"""
        )
    return "".join(rows)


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
    pair = summary["hero_pair"]
    metric = result["metrics"]["original"]["l_ce"]
    finding = f"<strong>{metric['wins']} / {metric['pairs']} pairs ranked correctly</strong>The evidence calibrator matches the internal and neutral controls. It misses the frozen improvement target."
    for token, value in {
        "@@INITIAL_FINDING@@": finding,
        "@@INITIAL_CASE_ID@@": f"Pair {pair['number']:03d} · {pair['id'][:10]}",
        "@@INITIAL_PAIR_HASH@@": pair["id"],
        "@@INITIAL_CHANNELS@@": initial_channels(pair),
    }.items():
        assert token in template, token
        template = template.replace(token, value)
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
