"""Check public page/data wiring without a browser or any model execution."""

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.local = []
        self.fragments = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for key in ("src", "href"):
            value = attrs.get(key, "")
            if value.startswith("#"):
                self.fragments.append(value[1:])
            elif value and "://" not in value and not value.startswith("data:"):
                self.local.append(value)


def main():
    page = Page()
    page.feed((BASE / "website/index.html").read_text())
    assert len(page.ids) == len(set(page.ids)), "Duplicate static page ID"
    assert set(page.fragments) <= set(page.ids)
    assert all((BASE / "website" / path).is_file() for path in page.local)
    for name in (
        "ui-content",
        "ui-edit-bar",
        "ui-editor-modal",
        "ui-toolbar",
        "ui-page-styles",
        "editor-help",
        "workbench",
    ):
        assert name in page.ids
    summary = json.loads((BASE / "website/data/summary.json").read_text())
    cases = json.loads((BASE / "website/data/cases.json").read_text())
    expected = hashlib.sha256((BASE / "results/study.json").read_bytes()).hexdigest()
    assert summary["measurement_sha256"] == cases["measurement_sha256"] == expected
    assert len(cases["pairs"]) == 160 and len({p["id"] for p in cases["pairs"]}) == 160
    forbidden = {
        "question",
        "knowledge",
        "document",
        "answer",
        "right_answer",
        "hallucinated_answer",
        "input_ids",
        "target_ids",
    }

    def check(value):
        if isinstance(value, dict):
            assert not forbidden.intersection(value)
            for item in value.values():
                check(item)
        elif isinstance(value, list):
            for item in value:
                check(item)

    check(cases)
    check(summary)
    runtime = ["index.html", "app.mjs", "model.mjs", "page-tools.js", "favicon.svg"]
    for folder in ("data", "fonts", "figures"):
        runtime += [
            str(path.relative_to(BASE / "website"))
            for path in sorted((BASE / "website" / folder).rglob("*"))
            if path.is_file()
        ]
    assert not any(
        "qa/" in name or name.startswith(("papers/", "sources/")) for name in runtime
    )
    for name in runtime:
        assert (BASE / "website" / name).stat().st_size < 5_000_000
    (BASE / "analysis/local/runtime-assets.json").write_text(
        json.dumps(runtime, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "result": "pass",
                "static_ids": len(page.ids),
                "runtime_files": len(runtime),
                "test_pairs": 160,
                "scope": "Static wiring, numeric payload/privacy-key boundary and byte inventory; not a browser render, accessibility or performance test",
            }
        )
    )


if __name__ == "__main__":
    main()
