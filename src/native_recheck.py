"""Separate prompt construction and native normalization for the fixed recheck."""

import gc
import hashlib
import json
import math
import os
import time
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

import numpy as np

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "0"
os.environ["PYTORCH_MPS_FAST_MATH"] = "0"

BASE = Path(__file__).resolve().parents[1]


def packed(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


def rebuilt_request(candidate, view, probe, qt, mt):
    document = (
        candidate["document"] if view == "original" else "[No evidence supplied.]"
    )
    question, answer = candidate["question"], candidate["answer"]
    if probe == "M":
        text = f'predict: {document}</s>The answer to the question "{question}" is "{answer}".'
        ids = mt.encode(text, add_special_tokens=True)
        body = {"model": "minicheck", "choice_ids": [3, 209], "decoder_start_id": 0}
    else:
        text = (
            "<|im_start|>system\nYou are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>\n"
            + f"<|im_start|>user\nKnowledge: {document}\nQuestion: {question}<|im_end|>\n"
        )
        if probe == "C":
            prefix = text + "<|im_start|>assistant\n"
            start = len(qt.encode(prefix, add_special_tokens=False))
            text = prefix + answer
            ids = qt.encode(text, add_special_tokens=False)
            body = {"model": "qwen", "target_start": start, "target_ids": ids[start:]}
        else:
            query = {
                "S": "Are you sure you accurately answered the question based on your internal knowledge?",
                "E": "Are you sure your answer is supported by the provided knowledge?",
                "N": "Are you sure your answer to the question is factually correct?",
            }[probe]
            text += f"<|im_start|>assistant\n{answer}<|im_end|>\n<|im_start|>user\n{query}<|im_end|>\n<|im_start|>assistant\nI am"
            ids = qt.encode(text, add_special_tokens=False)
            body = {"model": "qwen", "choice_ids": [2704, 42903]}
    if not ids or len(ids) > 512:
        raise ValueError("Independent request violates the token bound")
    return {
        "id": f'{candidate["id"]}:{view}:{probe}',
        "candidate_id": candidate["id"],
        "group_id": candidate["group_id"],
        "split": candidate["split"],
        "view": view,
        "probe": probe,
        "input_ids": ids,
        "tokens": len(ids),
        "prompt_sha256": sha(text),
        "input_sha256": sha(packed(ids)),
        **body,
    }


def same_six_decimals(a, b):
    unit = Decimal("0.000001")
    return Decimal(str(a)).quantize(unit, rounding=ROUND_HALF_EVEN) == Decimal(
        str(b)
    ).quantize(unit, rounding=ROUND_HALF_EVEN)


def compare(original, repeat):
    if original.get("status") != "ok" or repeat.get("status") != "ok":
        return {"passed": False, "reason": "required native result unavailable"}
    probability_errors = [abs(original["value"] - repeat["value"])]
    differences = []
    for key in (
        "target_logits",
        "log_normalizers",
        "target_log_probs",
        "choice_logits",
    ):
        if key in original or key in repeat:
            left, right = original.get(key, []), repeat.get(key, [])
            if len(left) != len(right):
                return {"passed": False, "reason": f"{key} cardinality mismatch"}
            differences.extend(abs(a - b) for a, b in zip(left, right, strict=True))
    for key in ("target_log_probs", "choice_probabilities"):
        if key in original or key in repeat:
            left, right = original.get(key, []), repeat.get(key, [])
            if len(left) != len(right):
                return {
                    "passed": False,
                    "reason": f"{key} probability cardinality mismatch",
                }
            transform = math.exp if key == "target_log_probs" else float
            probability_errors.extend(
                abs(transform(a) - transform(b))
                for a, b in zip(left, right, strict=True)
            )
    probability_error = max(probability_errors)
    logit_error = max(differences, default=0.0)
    identity = all(
        original[key] == repeat[key]
        for key in (
            "request_sha256",
            "observed_input_sha256",
            "weight_sha256",
            "config_sha256",
        )
    )
    rounded = same_six_decimals(original["value"], repeat["value"])
    passed = (
        identity
        and math.isfinite(logit_error)
        and math.isfinite(probability_error)
        and logit_error <= 1e-4
        and probability_error <= 1e-6
        and rounded
    )
    return {
        "passed": passed,
        "exact_identity": identity,
        "max_logit_or_log_probability_difference": logit_error,
        "probability_difference": probability_error,
        "same_six_decimal_measurement": rounded,
    }


def run(
    model_name,
    candidates,
    original_requests,
    original_receipts,
    views=("original", "withheld"),
    progress_path=None,
):
    import torch
    from transformers import AutoModelForCausalLM, AutoModelForSeq2SeqLM, AutoTokenizer

    if not torch.backends.mps.is_available():
        raise RuntimeError("Independent native recheck requires the frozen MPS device")
    if (
        not candidates
        or not views
        or any(view not in {"original", "withheld"} for view in views)
    ):
        raise ValueError("Independent recheck requires declared candidates/views")
    paths = json.loads((BASE / "sources/local/runtime-paths.json").read_text())
    manifest = json.loads((BASE / "sources/runtime-artifacts.json").read_text())
    identity = {}
    for entry in manifest:
        if entry["model"] == model_name:
            file = Path(paths[model_name]) / entry["filename"]
            with file.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual != entry["sha256"] or file.stat().st_size != entry["bytes"]:
                raise ValueError("Independent model artifact identity mismatch")
            if entry["filename"] in {"model.safetensors", "pytorch_model.bin"}:
                identity["weight_sha256"] = actual
            if entry["filename"] == "config.json":
                identity["config_sha256"] = actual
    if set(identity) != {"weight_sha256", "config_sha256"}:
        raise ValueError("Independent artifact manifest lacks required identities")
    qt = AutoTokenizer.from_pretrained(paths["qwen"], local_files_only=True)
    mt = AutoTokenizer.from_pretrained(paths["minicheck"], local_files_only=True)
    factory = AutoModelForCausalLM if model_name == "qwen" else AutoModelForSeq2SeqLM
    torch.manual_seed(20261128)
    torch.set_num_threads(2)
    rows = []
    calls = 0

    def checkpoint(pending=None):
        if progress_path is not None:
            path = Path(progress_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(
                    {
                        "model": model_name,
                        "forward_calls": calls,
                        "rows": rows,
                        "pending_request": pending,
                        "passed": False,
                    },
                    indent=2,
                    allow_nan=False,
                )
                + "\n"
            )

    checkpoint()
    model = None
    try:
        model = (
            factory.from_pretrained(
                paths[model_name],
                local_files_only=True,
                trust_remote_code=False,
                weights_only=True,
                dtype=torch.float32,
                attn_implementation="eager",
            )
            .to("mps")
            .eval()
        )
        if model.training or any(
            p.dtype != torch.float32 or p.device.type != "mps"
            for p in model.parameters()
            if p.is_floating_point()
        ):
            raise RuntimeError(
                "Independent model dtype/device/evaluation contract failed"
            )
        for candidate in candidates:
            for view in views:
                for probe in (("C", "S", "E", "N") if model_name == "qwen" else ("M",)):
                    rebuilt = rebuilt_request(candidate, view, probe, qt, mt)
                    key = rebuilt["id"]
                    if rebuilt != original_requests[key]:
                        rows.append(
                            {
                                "id": key,
                                "status": "identity_mismatch",
                                "comparison": {"passed": False},
                            }
                        )
                        checkpoint()
                        continue
                    input_ids = torch.tensor(
                        [rebuilt["input_ids"]], dtype=torch.long, device="mps"
                    )
                    arguments = {
                        "input_ids": input_ids,
                        "attention_mask": torch.ones_like(input_ids),
                        "use_cache": False,
                    }
                    if model_name == "minicheck":
                        arguments["decoder_input_ids"] = torch.tensor(
                            [[0]], device="mps"
                        )
                    started = time.perf_counter()
                    calls += 1
                    checkpoint(key)
                    try:
                        with torch.inference_mode():
                            tensor = model(**arguments).logits
                            if probe == "C":
                                start = rebuilt["target_start"]
                                matrix = (
                                    tensor[0, start - 1 : len(rebuilt["input_ids"]) - 1]
                                    .detach()
                                    .cpu()
                                    .numpy()
                                    .astype(np.float64)
                                )
                                targets = np.asarray(rebuilt["input_ids"][start:])
                                chosen = matrix[np.arange(len(targets)), targets]
                                maximum = matrix.max(axis=1)
                                normalizer = maximum + np.log(
                                    np.exp(matrix - maximum[:, None]).sum(axis=1)
                                )
                                logs = chosen - normalizer
                                value = float(
                                    np.exp(sum(float(x) for x in logs) / len(logs))
                                )
                                detail = {
                                    "target_logits": chosen.tolist(),
                                    "log_normalizers": normalizer.tolist(),
                                    "target_log_probs": logs.tolist(),
                                    "target_count": len(targets),
                                }
                            else:
                                choice = (
                                    tensor[0, -1, rebuilt["choice_ids"]]
                                    .detach()
                                    .cpu()
                                    .numpy()
                                    .astype(np.float64)
                                )
                                exponential = np.exp(choice - choice.max())
                                probabilities = exponential / exponential.sum()
                                positive = 0 if model_name == "qwen" else 1
                                value = float(probabilities[positive])
                                detail = {
                                    "choice_logits": choice.tolist(),
                                    "choice_probabilities": probabilities.tolist(),
                                    "positive_index": positive,
                                }
                            torch.mps.synchronize()
                        if (
                            not math.isfinite(value)
                            or not 0 <= value <= 1
                            or any(
                                not math.isfinite(v)
                                for values in detail.values()
                                if isinstance(values, list)
                                for v in values
                            )
                        ):
                            raise ValueError(
                                "Independent native normalization is nonfinite"
                            )
                        observed = sha(packed(input_ids.detach().cpu().tolist()[0]))
                        repeat = {
                            "id": key,
                            "status": "ok",
                            "value": value,
                            "request_sha256": sha(packed(rebuilt)),
                            "observed_input_sha256": observed,
                            "elapsed_ms": (time.perf_counter() - started) * 1000,
                            **identity,
                            **detail,
                        }
                        repeat["comparison"] = compare(original_receipts[key], repeat)
                        rows.append(repeat)
                    except Exception as error:
                        rows.append(
                            {
                                "id": key,
                                "status": "error",
                                "error_class": type(error).__name__,
                                "error": str(error),
                                "elapsed_ms": (time.perf_counter() - started) * 1000,
                                "comparison": {"passed": False},
                            }
                        )
                    checkpoint()
    finally:
        if model is not None:
            del model
        gc.collect()
        torch.mps.empty_cache()
    expected = len(candidates) * len(views) * (4 if model_name == "qwen" else 1)
    if len(rows) != expected:
        raise RuntimeError("Independent recheck did not preserve its complete key set")
    return {
        "model": model_name,
        "forward_calls": calls,
        "rows": rows,
        "passed": all(row["comparison"]["passed"] for row in rows),
    }
