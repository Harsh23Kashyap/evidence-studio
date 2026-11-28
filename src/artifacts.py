import hashlib

from common import ROOT, read_json, runtime_paths, write_json

MODEL_INFO = {
    "qwen": {
        "repository": "Qwen/Qwen2.5-0.5B-Instruct",
        "revision": "7ae557604adf67be50417f59c2c2f167def9a775",
        "weight_file": "model.safetensors",
        "files": (
            "config.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "merges.txt",
            "vocab.json",
            "model.safetensors",
        ),
    },
    "minicheck": {
        "repository": "lytang/MiniCheck-Flan-T5-Large",
        "revision": "96eafd01cee2d16cf81aaa2fb226b14f422a37b3",
        "weight_file": "pytorch_model.bin",
        "files": (
            "config.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "spiece.model",
            "added_tokens.json",
            "generation_config.json",
            "pytorch_model.bin",
        ),
    },
}


def file_hash(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(16 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def capture():
    paths = runtime_paths()
    weights = {
        row["repository"]: row for row in read_json(ROOT / "sources/model-weights.json")
    }
    manifest = []
    for model, info in MODEL_INFO.items():
        for name in info["files"]:
            path = paths[model] / name
            value = file_hash(path)
            if (
                name == info["weight_file"]
                and value != weights[info["repository"]]["sha256"]
            ):
                raise ValueError(f"Unexpected {model} weight hash")
            manifest.append(
                {
                    "model": model,
                    "repository": info["repository"],
                    "revision": info["revision"],
                    "filename": name,
                    "bytes": path.stat().st_size,
                    "sha256": value,
                    "source_url": f'https://huggingface.co/{info["repository"]}/resolve/{info["revision"]}/{name}',
                }
            )
    write_json(ROOT / "sources/runtime-artifacts.json", manifest)
    return manifest


def verify_model(name):
    paths = runtime_paths()
    rows = [
        row
        for row in read_json(ROOT / "sources/runtime-artifacts.json")
        if row["model"] == name
    ]
    info = MODEL_INFO[name]
    if {row["filename"] for row in rows} != set(info["files"]):
        raise ValueError("Incomplete native artifact manifest")
    for row in rows:
        path = paths[name] / row["filename"]
        if path.stat().st_size != row["bytes"] or file_hash(path) != row["sha256"]:
            raise ValueError(f'Changed native artifact: {name}/{row["filename"]}')
    weight = next(row for row in rows if row["filename"] == info["weight_file"])
    return paths[name], {
        "model_repository": info["repository"],
        "model_revision": info["revision"],
        "weight_sha256": weight["sha256"],
        "config_sha256": next(
            row["sha256"] for row in rows if row["filename"] == "config.json"
        ),
    }
