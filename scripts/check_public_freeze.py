"""Check the published scientific Git objects; excluded private inputs are not claimed."""

import hashlib
import json
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
frozen = json.loads((BASE / "freeze.json").read_text())
paths = (BASE / "FREEZE_INPUTS.txt").read_text().splitlines()
assert len(paths) == len(set(paths)) == 40
assert set(paths) == set(frozen["public_files"])
for name in paths:
    current = (BASE / name).read_bytes()
    assert hashlib.sha256(current).hexdigest() == frozen["public_files"][name], name
    committed = subprocess.check_output(
        ["git", "show", frozen["input_commit"] + ":" + name], cwd=BASE
    )
    assert committed == current, name
print(
    json.dumps(
        {
            "result": "pass",
            "scientific_paths": 40,
            "scope": "Public original Git objects and current scientific bytes only; private input and runtime environment validation remain local",
        }
    )
)
