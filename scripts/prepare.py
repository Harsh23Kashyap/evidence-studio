import collections
import hashlib
import json
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import ROOT, canonical, digest, read_jsonl, runtime_paths, write_json
from prompts import public_request, requests_for


def normalized(text):
    return " ".join(text.casefold().split())


def main():
    from transformers import AutoTokenizer

    paths = runtime_paths()
    qt = AutoTokenizer.from_pretrained(paths["qwen"], local_files_only=True)
    mt = AutoTokenizer.from_pretrained(paths["minicheck"], local_files_only=True)
    source = ROOT / "sources/local/HaluEval/data/qa_data.json"
    source_bytes = source.read_bytes()
    blob = hashlib.sha1(
        f"blob {len(source_bytes)}\0".encode() + source_bytes
    ).hexdigest()
    if blob != "981d8944c2a74937a9556d50dd12ffb493d95c27":
        raise ValueError("HaluEval bytes do not match the pinned source Git blob")
    rows = read_jsonl(source)
    duplicates = collections.Counter(
        normalized(row["question"])
        for row in rows
        if isinstance(row.get("question"), str)
    )
    special = set(qt.all_special_tokens) | set(mt.all_special_tokens)
    counts = collections.Counter()
    eligible = []
    for index, row in enumerate(rows):
        fields = ("knowledge", "question", "right_answer", "hallucinated_answer")
        if not all(
            isinstance(row.get(key), str) and row[key].strip() for key in fields
        ):
            counts["empty_field"] += 1
            continue
        if normalized(row["right_answer"]) == normalized(row["hallucinated_answer"]):
            counts["identical_answer"] += 1
            continue
        lengths = [len(row[key].split()) for key in fields[2:]]
        if not all(3 <= n <= 40 for n in lengths):
            counts["answer_word_bound"] += 1
            continue
        if min(lengths) / max(lengths) < 0.5:
            counts["answer_length_ratio"] += 1
            continue
        if any(token in row[key] for key in fields for token in special):
            counts["control_token"] += 1
            continue
        if duplicates[normalized(row["question"])] != 1:
            counts["duplicate_question"] += 1
            continue
        if len(row["knowledge"].split()) > 400:
            counts["document_word_bound"] += 1
            continue
        source_hash = digest(canonical(row))
        group = digest(normalized(row["question"]))
        candidates = []
        for gold, key in ((1, "right_answer"), (0, "hallucinated_answer")):
            answer = row[key]
            candidate = {
                "id": digest(canonical([group, answer])),
                "group_id": group,
                "split": "unassigned",
                "question": row["question"],
                "document": row["knowledge"],
                "answer": answer,
                "gold": gold,
            }
            candidates.append(candidate)
        try:
            for candidate in candidates:
                requests_for(candidate, qt, mt)
        except ValueError as error:
            reasons = {
                "Candidate changes the declared prefix token boundary",
                "Qwen input exceeds the frozen token bound",
                "MiniCheck input exceeds the frozen token bound",
            }
            if str(error) not in reasons:
                raise
            counts["token_contract: " + str(error)] += 1
            continue
        eligible.append(
            {
                "group_id": group,
                "source_row": index,
                "source_sha256": source_hash,
                "rank": digest("heng-ji-v1|" + normalized(row["question"])),
                "candidates": candidates,
            }
        )
    eligible.sort(key=lambda row: (row["rank"], row["source_sha256"]))
    if len(eligible) < 240:
        raise RuntimeError(
            f"Only {len(eligible)} eligible groups; prospective amendment required"
        )
    selected = eligible[:240]
    candidates, requests, groups = [], [], []
    for index, group in enumerate(selected):
        split = "development" if index < 80 else "test"
        members = []
        for candidate in group["candidates"]:
            candidate["split"] = split
            candidates.append(candidate)
            requests.extend(requests_for(candidate, qt, mt))
            members.append({"id": candidate["id"], "gold": candidate["gold"]})
        groups.append(
            {
                key: group[key]
                for key in ("group_id", "source_row", "source_sha256", "rank")
            }
            | {"split": split, "candidates": sorted(members, key=lambda row: row["id"])}
        )
    candidates.sort(key=lambda row: row["id"])
    requests.sort(key=lambda row: row["id"])
    ids = [row["id"] for row in requests]
    assert len(ids) == len(set(ids)) == 4800
    assert len({row["id"] for row in candidates}) == 480
    selected_checks = [
        row["id"] for row in candidates if row["split"] == "development"
    ][:2] + [row["id"] for row in candidates if row["split"] == "test"][:2]
    selection = {
        "source_repository": "https://github.com/RUCAIBox/HaluEval",
        "source_commit": "b7253db3cdaa0ab2c382f92b26b390109174f77e",
        "source_sha256": digest(source.read_bytes()),
        "source_rows": len(rows),
        "eligible_groups": len(eligible),
        "exclusions": dict(sorted(counts.items())),
        "selected_groups": 240,
        "development_groups": 80,
        "test_groups": 160,
        "candidates": 480,
        "requests": 4800,
        "independent_check_candidate_ids": selected_checks,
        "groups": groups,
    }
    write_json(ROOT / "data/selection.json", selection)
    write_json(ROOT / "data/private/candidates.json", candidates)
    path = ROOT / "data/private/requests.jsonl"
    path.write_text("".join(canonical(row) + "\n" for row in requests))
    write_json(
        ROOT / "data/request-manifest.json", [public_request(row) for row in requests]
    )
    write_json(
        ROOT / "data/input-hashes.json",
        {
            "candidates_sha256": digest(
                (ROOT / "data/private/candidates.json").read_bytes()
            ),
            "requests_sha256": digest(path.read_bytes()),
        },
    )
    print(
        json.dumps(
            {
                key: selection[key]
                for key in (
                    "source_rows",
                    "eligible_groups",
                    "exclusions",
                    "selected_groups",
                    "development_groups",
                    "test_groups",
                    "requests",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
