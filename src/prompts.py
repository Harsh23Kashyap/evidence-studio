from common import canonical, digest

VIEWS = ("original", "withheld")
PROBES = ("C", "S", "E", "N")
WITHHELD = "[No evidence supplied.]"
QUESTIONS = {
    "S": "Are you sure you accurately answered the question based on your internal knowledge?",
    "E": "Are you sure your answer is supported by the provided knowledge?",
    "N": "Are you sure your answer to the question is factually correct?",
}
SURE_IDS = [2704, 42903]


def user_text(question, document):
    return f"Knowledge: {document}\nQuestion: {question}"


def claim_text(question, candidate):
    return f'The answer to the question "{question}" is "{candidate}".'


def qwen_spec(tokenizer, question, candidate, document, probe):
    messages = [{"role": "user", "content": user_text(question, document)}]
    if probe == "C":
        prefix = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        prefix_ids = tokenizer.encode(prefix, add_special_tokens=False)
        text = prefix + candidate
        ids = tokenizer.encode(text, add_special_tokens=False)
        if ids[: len(prefix_ids)] != prefix_ids:
            raise ValueError("Candidate changes the declared prefix token boundary")
        start = len(prefix_ids)
        if start < 1 or start == len(ids):
            raise ValueError("Missing candidate targets or causal predecessor")
        spec = {"target_start": start, "target_ids": ids[start:]}
    else:
        if probe not in QUESTIONS:
            raise ValueError(f"Unknown probe: {probe}")
        messages += [
            {"role": "assistant", "content": candidate},
            {"role": "user", "content": QUESTIONS[probe]},
        ]
        text = (
            tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            + "I am"
        )
        ids = tokenizer.encode(text, add_special_tokens=False)
        choices = [
            tokenizer.encode(s, add_special_tokens=False) for s in (" sure", " unsure")
        ]
        if choices != [[SURE_IDS[0]], [SURE_IDS[1]]]:
            raise ValueError("Pinned space-prefixed certainty tokens changed")
        spec = {"choice_ids": SURE_IDS.copy()}
    if not ids or len(ids) > 512:
        raise ValueError("Qwen input exceeds the frozen token bound")
    return {
        "model": "qwen",
        "probe": probe,
        "input_ids": ids,
        "prompt_sha256": digest(text),
        "input_sha256": digest(canonical(ids)),
        "tokens": len(ids),
        **spec,
    }


def minicheck_spec(tokenizer, question, candidate, document):
    text = "predict: " + document + "</s>" + claim_text(question, candidate)
    ids = tokenizer.encode(text, add_special_tokens=True)
    if not ids or len(ids) > 512:
        raise ValueError("MiniCheck input exceeds the frozen token bound")
    return {
        "model": "minicheck",
        "probe": "M",
        "input_ids": ids,
        "prompt_sha256": digest(text),
        "input_sha256": digest(canonical(ids)),
        "tokens": len(ids),
        "choice_ids": [3, 209],
        "decoder_start_id": 0,
    }


def requests_for(candidate, qwen_tokenizer, minicheck_tokenizer):
    requests = []
    for view in VIEWS:
        document = candidate["document"] if view == "original" else WITHHELD
        for probe in (*PROBES, "M"):
            builder = minicheck_spec if probe == "M" else qwen_spec
            args = (
                minicheck_tokenizer if probe == "M" else qwen_tokenizer,
                candidate["question"],
                candidate["answer"],
                document,
            )
            spec = builder(*args) if probe == "M" else builder(*args, probe)
            requests.append(
                {
                    "id": f'{candidate["id"]}:{view}:{probe}',
                    "candidate_id": candidate["id"],
                    "group_id": candidate["group_id"],
                    "split": candidate["split"],
                    "view": view,
                    **spec,
                }
            )
    return requests


def public_request(request):
    fields = (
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
    row = {key: request[key] for key in fields if key in request}
    if "target_ids" in request:
        row["target_count"] = len(request["target_ids"])
    return row
