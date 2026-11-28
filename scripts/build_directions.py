"""Private layout directions, using only owned adapter examples and real metadata."""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
fixture = json.loads((BASE / "sources/authored-fixture-validation.json").read_text())
candidates = json.loads((BASE / "data/authored-fixtures.json").read_text())
values = {row["id"]: row["value"] for row in fixture["production"]}
labels = {
    "C": "Answer likelihood",
    "S": "Internal certainty",
    "E": "Evidence certainty",
    "N": "Neutral wording",
    "M": "MiniCheck",
}


def chart():
    parts = [
        '<svg viewBox="0 0 620 300" role="img" aria-label="Actual owned fictional adapter example: two candidates across five confidence measurements">'
    ]
    for i, (key, label) in enumerate(labels.items()):
        x = 118 + 100 * i
        parts.append(f'<text x="{x}" y="34" text-anchor="middle">{key}</text>')
        parts.append(f'<line x1="{x}" y1="60" x2="{x}" y2="250" class="track"/>')
        for j, candidate in enumerate(candidates):
            value = values[candidate["id"] + ":original:" + key]
            y = 250 - 190 * value
            parts.append(
                f'<circle cx="{x + (j * 2 - 1) * 9}" cy="{y}" r="7" class="point p{j}"/>'
            )
    for value, y in ((1, 60), (0.5, 155), (0, 250)):
        parts.append(f'<text x="36" y="{y + 5}">{value:g}</text>')
    parts.append("</svg>")
    return "".join(parts)


STYLES = """
@import url('../../fonts/instrument-sans/font-face.css');
@import url('../../fonts/public-sans/font-face.css');
*{box-sizing:border-box}body{margin:0;background:var(--surface);color:var(--ink);font:18px/1.5 "Public Sans",sans-serif}main{max-width:1440px;margin:auto;padding:32px}.mast{display:flex;justify-content:space-between;gap:24px;align-items:center;padding:0 0 40px}.mast strong{font-size:20px;font-weight:600}.mast nav{display:flex;gap:32px;font-size:14px}.hero{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:64px;align-items:center;min-height:560px}h1{font:500 64px/1.03 "Instrument Sans",sans-serif;letter-spacing:-.035em;max-width:10ch;margin:16px 0 24px}p{max-width:44ch;color:var(--muted)}.eyebrow{font-size:14px;color:var(--muted)}button{font:500 16px/1.3 inherit;background:var(--accent);color:var(--on);border:1px solid var(--accent);border-radius:8px;padding:16px 24px;cursor:pointer;margin:16px 0}.specimen{border:1px solid var(--line);border-radius:16px;background:var(--raised);padding:24px;position:relative}.source{border-bottom:1px solid var(--line);padding:0 0 24px;margin-bottom:24px}.source p{font-size:16px;margin:8px 0}.source span{font-size:14px;color:var(--muted)}svg{width:100%;display:block;color:var(--ink)}svg text{font:16px "Public Sans",sans-serif;fill:currentColor}.track{stroke:var(--line);stroke-width:2}.point{stroke:var(--raised);stroke-width:2}.p0{fill:var(--accent)}.p1{fill:var(--muted)}.legend{display:flex;flex-wrap:wrap;gap:12px 24px;font-size:14px}.legend span:first-child{color:var(--accent)}.caption{font-size:13px;color:var(--muted);margin-top:24px}.footer{margin-top:56px;display:flex;gap:32px;border-top:1px solid var(--line);padding-top:24px;font-size:14px;color:var(--muted)}.footer b{display:block;font-size:24px;color:var(--ink);font-weight:500}.light{--surface:#F6F6F7;--raised:#FFFFFF;--ink:#292C31;--muted:#626872;--accent:#754B56;--on:#FFFFFF;--line:#D5D7DB}.desk{--surface:#252A2E;--raised:#30363B;--ink:#F1F3F4;--muted:#B5BDC5;--accent:#9DB3C6;--on:#252A2E;--line:#59636C}.desk .hero{grid-template-columns:1fr;gap:32px;min-height:0}.desk h1{font:500 52px/1.1 Menlo,monospace;max-width:24ch}.desk .hero>div:first-child{display:grid;grid-template-columns:1fr 1fr;align-items:center;gap:32px}.desk .hero .eyebrow{grid-column:1/-1}.desk .hero h1{margin-top:0}.desk .specimen{display:grid;grid-template-columns:260px 1fr;gap:32px}.desk .source{border:0;margin:0;padding:0;align-self:center}.desk .caption{grid-column:1/-1;margin:0}.room{--surface:#FFFFFF;--raised:#FBFAF8;--ink:#38332D;--muted:#6D665D;--accent:#786347;--on:#FFFFFF;--line:#CFC9C1}.room .hero{grid-template-columns:300px 1fr;gap:48px;align-items:start}.room h1{font:400 48px/1.08 Georgia,serif;max-width:8ch}.room .specimen{border-radius:4px}.room .hero>div:first-child{border-right:1px solid var(--line);padding-right:32px}.room .source p{font:24px/1.4 Georgia,serif}.room .mast{padding-bottom:64px}@media(max-width:760px){main{padding:20px}.mast{padding-bottom:24px}.mast nav{gap:16px}.hero,.desk .hero,.room .hero{grid-template-columns:minmax(0,1fr);gap:24px;min-height:0}.hero h1,.desk .hero h1,.room .hero h1{font-size:44px;max-width:11ch}.desk .hero>div:first-child,.desk .specimen{display:block}.room .hero>div:first-child{border:0;padding:0}.specimen{padding:20px}.footer{gap:24px;flex-wrap:wrap}.source{margin-bottom:12px;padding-bottom:16px}.caption{margin-top:16px}}
"""


def main():
    root = BASE / "website/qa/directions"
    root.mkdir(parents=True, exist_ok=True)
    for mode, title in [
        ("light", "Light table"),
        ("desk", "Signal desk"),
        ("room", "Reading room"),
    ]:
        html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — private design direction</title><style>{STYLES}</style><body class="{mode}"><main><header class="mast"><strong>Evidence Studio</strong><nav><span>Experiment</span><span>Method</span><span>Repository</span></nav></header><section class="hero"><div><div class="eyebrow">{title} · design direction</div><h1>Does confidence follow evidence?</h1><div><p>Keep the candidate fixed. Remove its source. Compare what the measurements do.</p><button onclick="document.querySelector('.specimen').scrollIntoView({{behavior:'smooth',block:'center'}})">Compare the two views</button></div></div><figure class="specimen"><div class="source"><span>Owned adapter example</span><p>“The Vela relay uses copper.”</p><span>Source: The Vela relay uses copper. The Luma gauge uses glass.</span></div>{chart()}<div class="legend"><span>Candidate: copper</span><span>Candidate: silver</span></div><figcaption class="caption">Actual fictional adapter values, not benchmark results. C: likelihood · S: internal · E: evidence · N: neutral · M: MiniCheck</figcaption></figure></section><div class="footer"><span><b>160 pairs</b>Fixed held-out questions</span><span><b>12 controls</b>Primary comparator maximum</span><span><b>Source present / withheld</b>Fixed two-view design</span></div></main></body></html>"""
        (root / (mode + ".html")).write_text(html)
    print("Built three private design directions; fictional native adapter values only")


if __name__ == "__main__":
    main()
