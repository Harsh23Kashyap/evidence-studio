import gc
import math
import os
import time

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "0"
os.environ["PYTORCH_MPS_FAST_MATH"] = "0"

from artifacts import verify_model
from common import canonical, digest


def validate_request(request):
    ids = request["input_ids"]
    if not isinstance(ids, list) or not ids or len(ids) > 512:
        raise ValueError("Invalid native token count")
    if any(type(token) is not int or token < 0 for token in ids):
        raise ValueError("Invalid native token ID")
    if request["tokens"] != len(ids) or request["input_sha256"] != digest(
        canonical(ids)
    ):
        raise ValueError("Native request token identity changed")
    if request["model"] == "qwen" and request["probe"] == "C":
        start = request["target_start"]
        if type(start) is not int or not 1 <= start < len(ids):
            raise ValueError("Invalid causal target start")
        if request["target_ids"] != ids[start:]:
            raise ValueError("Candidate targets differ from actual input suffix")
    elif request["model"] == "qwen" and request["probe"] in {"S", "E", "N"}:
        if request["choice_ids"] != [2704, 42903]:
            raise ValueError("Changed certainty verbalizers")
    elif request["model"] == "minicheck" and request["probe"] == "M":
        if request["choice_ids"] != [3, 209] or request["decoder_start_id"] != 0:
            raise ValueError("Changed T5 decoder contract")
    else:
        raise ValueError("Model/probe contract mismatch")


class NativeModel:
    def __init__(self, name):
        import torch
        from transformers import AutoModelForCausalLM, AutoModelForSeq2SeqLM

        if not torch.backends.mps.is_available():
            raise RuntimeError("The frozen MPS device is unavailable; no CPU fallback")
        self.name = name
        self.torch = torch
        torch.manual_seed(20261128)
        torch.set_num_threads(2)
        path, self.identity = verify_model(name)
        factory = AutoModelForCausalLM if name == "qwen" else AutoModelForSeq2SeqLM
        started = time.perf_counter()
        self.model = (
            factory.from_pretrained(
                path,
                local_files_only=True,
                trust_remote_code=False,
                weights_only=True,
                dtype=torch.float32,
                attn_implementation="eager",
            )
            .to("mps")
            .eval()
        )
        if any(
            p.dtype != torch.float32
            for p in self.model.parameters()
            if p.is_floating_point()
        ):
            raise RuntimeError("Model contains an unexpected floating parameter dtype")
        torch.mps.synchronize()
        self.load_ms = (time.perf_counter() - started) * 1000
        self.calls = 0

    def score(self, request):
        validate_request(request)
        if request["model"] != self.name:
            raise ValueError("Request sent to the wrong loaded model")
        torch = self.torch
        ids = torch.tensor([request["input_ids"]], dtype=torch.long, device="mps")
        mask = torch.ones_like(ids)
        observed_ids = ids.detach().cpu().tolist()[0]
        observed_hash = digest(canonical(observed_ids))
        started = time.perf_counter()
        self.calls += 1
        with torch.inference_mode():
            arguments = {"input_ids": ids, "attention_mask": mask, "use_cache": False}
            if self.name == "minicheck":
                arguments["decoder_input_ids"] = torch.zeros(
                    (1, 1), dtype=torch.long, device="mps"
                )
            output = self.model(**arguments).logits
            if request["probe"] == "C":
                start = request["target_start"]
                logits = output[0, start - 1 : -1].detach().cpu().double()
                targets = torch.tensor(request["target_ids"], dtype=torch.long)
                selected = logits.gather(1, targets[:, None]).squeeze(1)
                denominator = torch.logsumexp(logits, dim=1)
                log_probs = selected - denominator
                details = {
                    "target_logits": selected.tolist(),
                    "log_normalizers": denominator.tolist(),
                    "target_log_probs": log_probs.tolist(),
                    "target_count": len(targets),
                }
                value = math.exp(float(log_probs.mean()))
            else:
                pair = output[0, -1, request["choice_ids"]].detach().cpu().double()
                positive_index = 0 if self.name == "qwen" else 1
                probability = torch.softmax(pair, dim=0)
                value = float(probability[positive_index])
                details = {
                    "choice_logits": pair.tolist(),
                    "choice_probabilities": probability.tolist(),
                    "positive_index": positive_index,
                }
            torch.mps.synchronize()
        elapsed = (time.perf_counter() - started) * 1000
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("Nonfinite or out-of-range native probability")
        if not all(
            math.isfinite(v)
            for values in details.values()
            if isinstance(values, list)
            for v in values
        ):
            raise ValueError("Nonfinite native logit evidence")
        return {
            "id": request["id"],
            "status": "ok",
            "request_sha256": digest(canonical(request)),
            "observed_input_sha256": observed_hash,
            "tokens": len(observed_ids),
            "value": value,
            "elapsed_ms": elapsed,
            "device": "mps",
            "weight_dtype": "float32",
            "normalization_dtype": "CPU float64",
            "attention": "eager; all-one singleton mask; no cache",
            **self.identity,
            **details,
        }

    def close(self):
        del self.model
        gc.collect()
        self.torch.mps.empty_cache()
