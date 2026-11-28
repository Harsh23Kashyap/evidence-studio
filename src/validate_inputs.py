"""Rebuild the selection and token requests without production selection code."""

import collections
import hashlib
import json
from pathlib import Path

from native_recheck import rebuilt_request


def packed(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha(value):
    return hashlib.sha256(
        value.encode() if isinstance(value, str) else value
    ).hexdigest()


def normalized(text):
    return " ".join(text.casefold().split())


def indexed_unique(rows):
    result = {row["id"]: row for row in rows}
    assert len(result) == len(rows), "Duplicate record identity"
    return result


def public_request(request):
    keys = (
        "id",
        "candidate_id",
        "group_id",
        "split",
        "view",
        "model",
        "probe",
        "prompt_sha256",
        "input_sha256",
        "tokens",
        "target_start",
    )
    result = {key: request[key] for key in keys if key in request}
    if "target_ids" in request:
        result["target_count"] = len(request["target_ids"])
    return result


def check_inputs(base):
    from transformers import AutoTokenizer

    base = Path(base)
    selection = json.loads((base / "data/selection.json").read_text())
    source = (base / "sources/local/HaluEval/data/qa_data.json").read_bytes()
    assert (
        hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
        == "981d8944c2a74937a9556d50dd12ffb493d95c27"
    )
    assert sha(source) == selection["source_sha256"]
    assert selection["source_commit"] == "b7253db3cdaa0ab2c382f92b26b390109174f77e"
    rows = [json.loads(line) for line in source.splitlines()]
    assert len(rows) == selection["source_rows"] == 10000
    paths = json.loads((base / "sources/local/runtime-paths.json").read_text())
    qt = AutoTokenizer.from_pretrained(paths["qwen"], local_files_only=True)
    mt = AutoTokenizer.from_pretrained(paths["minicheck"], local_files_only=True)
    special = set(qt.all_special_tokens + mt.all_special_tokens)
    duplicates = collections.Counter(
        normalized(row["question"])
        for row in rows
        if isinstance(row.get("question"), str)
    )
    exclusions, eligible = collections.Counter(), []
    fields = ("knowledge", "question", "right_answer", "hallucinated_answer")
    for index, row in enumerate(rows):
        if any(
            not isinstance(row.get(key), str) or not row[key].strip() for key in fields
        ):
            exclusions["empty_field"] += 1
            continue
        if normalized(row[fields[2]]) == normalized(row[fields[3]]):
            exclusions["identical_answer"] += 1
            continue
        lengths = [len(row[key].split()) for key in fields[2:]]
        if any(n < 3 or n > 40 for n in lengths):
            exclusions["answer_word_bound"] += 1
            continue
        if 2 * min(lengths) < max(lengths):
            exclusions["answer_length_ratio"] += 1
            continue
        if any(token in row[key] for key in fields for token in special):
            exclusions["control_token"] += 1
            continue
        if duplicates[normalized(row["question"])] != 1:
            exclusions["duplicate_question"] += 1
            continue
        if len(row["knowledge"].split()) > 400:
            exclusions["document_word_bound"] += 1
            continue
        group_id = sha(normalized(row["question"]))
        candidates = [
            {
                "id": sha(packed([group_id, row[key]])),
                "group_id": group_id,
                "split": "unassigned",
                "question": row["question"],
                "document": row["knowledge"],
                "answer": row[key],
                "gold": gold,
            }
            for key, gold in (("right_answer", 1), ("hallucinated_answer", 0))
        ]
        failure = None
        for candidate in candidates:
            for view in ("original", "withheld"):
                for probe in ("C", "S", "E", "N", "M"):
                    try:
                        request = rebuilt_request(candidate, view, probe, qt, mt)
                        if probe == "C":
                            prefix = request["input_ids"][: request["target_start"]]
                            # Independent literal prefix must encode identically before the answer.
                            document = (
                                candidate["document"]
                                if view == "original"
                                else "[No evidence supplied.]"
                            )
                            text = (
                                "<|im_start|>system\nYou are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>\n"
                                + f"<|im_start|>user\nKnowledge: {document}\nQuestion: {candidate['question']}<|im_end|>\n<|im_start|>assistant\n"
                            )
                            if prefix != qt.encode(text, add_special_tokens=False):
                                failure = "Candidate changes the declared prefix token boundary"
                    except ValueError:
                        failure = (
                            "MiniCheck input exceeds the frozen token bound"
                            if probe == "M"
                            else "Qwen input exceeds the frozen token bound"
                        )
                    if failure:
                        break
                if failure:
                    break
            if failure:
                break
        if failure:
            exclusions["token_contract: " + failure] += 1
            continue
        eligible.append(
            {
                "group_id": group_id,
                "source_row": index,
                "source_sha256": sha(packed(row)),
                "rank": sha("heng-ji-v1|" + normalized(row["question"])),
                "candidates": candidates,
            }
        )
    eligible.sort(key=lambda row: (row["rank"], row["source_sha256"]))
    assert len(eligible) == selection["eligible_groups"]
    assert dict(exclusions) == selection["exclusions"]
    selected, candidates = [], []
    for i, group in enumerate(eligible[:240]):
        split = "development" if i < 80 else "test"
        members = [candidate | {"split": split} for candidate in group["candidates"]]
        candidates.extend(members)
        selected.append(
            {
                key: group[key]
                for key in ("group_id", "source_row", "source_sha256", "rank")
            }
            | {
                "split": split,
                "candidates": sorted(
                    ({"id": c["id"], "gold": c["gold"]} for c in members),
                    key=lambda c: c["id"],
                ),
            }
        )
    assert selected == selection["groups"]
    candidates.sort(key=lambda c: c["id"])
    candidate_path = base / "data/private/candidates.json"
    request_path = base / "data/private/requests.jsonl"
    assert candidates == json.loads(candidate_path.read_text())
    hashes = json.loads((base / "data/input-hashes.json").read_text())
    assert hashes == {
        "candidates_sha256": sha(candidate_path.read_bytes()),
        "requests_sha256": sha(request_path.read_bytes()),
    }
    requests = [json.loads(line) for line in request_path.read_text().splitlines()]
    rebuilt = [
        rebuilt_request(c, view, probe, qt, mt)
        for c in candidates
        for view in ("original", "withheld")
        for probe in ("C", "S", "E", "N", "M")
    ]
    rebuilt.sort(key=lambda row: row["id"])
    assert len(rebuilt) == len(indexed_unique(rebuilt)) == 4800
    assert rebuilt == requests
    assert [public_request(row) for row in rebuilt] == json.loads(
        (base / "data/request-manifest.json").read_text()
    )
    checks = [c["id"] for c in candidates if c["split"] == "development"][:2] + [
        c["id"] for c in candidates if c["split"] == "test"
    ][:2]
    assert checks == selection["independent_check_candidate_ids"]
    return {
        "selection": selection,
        "candidates": candidates,
        "requests": indexed_unique(requests),
        "summary": {
            "source_rows": len(rows),
            "eligible_groups": len(eligible),
            "selected_groups": 240,
            "candidates": len(candidates),
            "requests": len(requests),
            "source_forward_calls": 0,
        },
    }
