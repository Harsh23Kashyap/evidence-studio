import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import ROOT, digest
from freeze import PRIVATE_INPUTS, environment, public_paths


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-commit", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[0-9a-f]{40}", args.input_commit) is None:
        raise ValueError("Pass an exact scientific input commit SHA")
    output = ROOT / "freeze.json"
    if output.exists():
        raise RuntimeError("Prospective freeze already exists; do not overwrite it")
    paths = public_paths()
    values = {}
    for name in paths:
        current = (ROOT / name).read_bytes()
        committed = subprocess.check_output(
            ["git", "show", args.input_commit + ":" + name], cwd=ROOT
        )
        if current != committed:
            raise ValueError(f"Scientific input was not committed exactly: {name}")
        values[name] = digest(current)
    manifest = {
        "input_commit": args.input_commit,
        "public_files": values,
        "private_inputs": {
            name: digest((ROOT / name).read_bytes()) for name in PRIVATE_INPUTS
        },
        "environment": environment(),
        "scope": "Prospective freeze before any HaluEval model forward; authored adapter observations are separate.",
    }
    with output.open("x") as handle:
        handle.write(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    print("Wrote prospective manifest", digest(output.read_bytes()))


if __name__ == "__main__":
    main()
