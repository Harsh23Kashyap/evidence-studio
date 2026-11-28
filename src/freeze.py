import hashlib
import importlib.metadata
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

from common import ROOT, digest

PACKAGES = (
    "torch",
    "transformers",
    "numpy",
    "tokenizers",
    "safetensors",
    "jinja2",
    "sentencepiece",
    "huggingface-hub",
)
PRIVATE_INPUTS = (
    "sources/local/HaluEval/data/qa_data.json",
    "data/private/candidates.json",
    "data/private/requests.jsonl",
)


def environment():
    return {
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "packages": {name: importlib.metadata.version(name) for name in PACKAGES},
        "installed_distributions": dict(
            sorted(
                (
                    distribution.metadata["Name"].casefold().replace("_", "-"),
                    distribution.version,
                )
                for distribution in importlib.metadata.distributions()
            )
        ),
        "forward": "float32 MPS; eager attention; singleton all-one mask; no cache",
        "normalization": "CPU float64",
    }


def public_paths(base=ROOT):
    lines = (base / "FREEZE_INPUTS.txt").read_text().splitlines()
    paths = [line for line in lines if line and not line.startswith("#")]
    if len(paths) != len(set(paths)):
        raise ValueError("Duplicate scientific freeze path")
    for name in paths:
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or (base / path).is_symlink():
            raise ValueError("Unsafe scientific freeze path")
    return paths


def verify(base=ROOT):
    base = Path(base)
    path = base / "freeze.json"
    if not path.is_file():
        raise RuntimeError(
            "No prospective scientific freeze; source inference is blocked"
        )
    manifest = json.loads(path.read_text())
    if re.fullmatch(r"[0-9a-f]{40}", manifest["input_commit"]) is None:
        raise ValueError("Scientific input commit must be an exact Git SHA")
    top = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=base, text=True
    ).strip()
    if Path(top).resolve() != base.resolve():
        raise ValueError(
            "Scientific freeze must belong to this isolated project repository"
        )
    committed_manifest = subprocess.check_output(
        ["git", "show", "HEAD:freeze.json"], cwd=base
    )
    if committed_manifest != path.read_bytes():
        raise ValueError(
            "Prospective manifest is not committed exactly before source inference"
        )
    commits = subprocess.check_output(
        [
            "git",
            "log",
            "--reverse",
            "--format=%H",
            "--diff-filter=A",
            "--",
            "freeze.json",
        ],
        cwd=base,
        text=True,
    ).splitlines()
    if len(commits) != 1:
        raise ValueError("Prospective manifest history is ambiguous")
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", manifest["input_commit"], commits[0]],
        cwd=base,
        check=True,
    )
    if manifest["environment"] != environment():
        raise ValueError("Frozen scientific environment changed")
    names = public_paths(base)
    if set(names) != set(manifest["public_files"]):
        raise ValueError("Scientific freeze inventory changed")
    for name in names:
        current = (base / name).read_bytes()
        if digest(current) != manifest["public_files"][name]:
            raise ValueError(f"Changed scientific input: {name}")
        committed = subprocess.check_output(
            ["git", "show", manifest["input_commit"] + ":" + name], cwd=base
        )
        if hashlib.sha256(committed).hexdigest() != manifest["public_files"][name]:
            raise ValueError("Scientific Git-object identity mismatch")
    if set(manifest["private_inputs"]) != set(PRIVATE_INPUTS):
        raise ValueError("Private scientific input inventory changed")
    for name in PRIVATE_INPUTS:
        if digest((base / name).read_bytes()) != manifest["private_inputs"][name]:
            raise ValueError(f"Private source/token input changed: {name}")
    if sys.version_info[:3] != (3, 11, 14):
        raise ValueError("Unexpected Python interpreter")
    return manifest | {
        "manifest_sha256": digest(path.read_bytes()),
        "manifest_commit": commits[0],
    }
