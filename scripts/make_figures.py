"""Standalone plots of existing validated evidence; no refitting or new inference."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parents[1]
result = json.loads((BASE / "results/study.json").read_text())
assert result["status"] == "complete"
folder = BASE / "website/figures"
folder.mkdir(parents=True, exist_ok=True)
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": "#292C31",
        "text.color": "#292C31",
        "xtick.color": "#626872",
        "ytick.color": "#626872",
        "axes.edgecolor": "#D5D7DB",
        "svg.hashsalt": "evidence-studio-v1",
    }
)
labels = {
    "l_ce": "Evidence calibrator",
    "l_cs": "Internal calibrator",
    "l_cn": "Neutral calibrator",
    "C": "Answer likelihood",
    "S": "Internal certainty",
    "E": "Evidence certainty",
    "N": "Neutral certainty",
    "CS": "Likelihood + internal",
    "CN": "Likelihood + neutral",
    "CE": "Likelihood + evidence",
    "copy": "Source word overlap",
    "short": "Shorter answer",
    "minicheck": "MiniCheck (QA wrapper)",
}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(folder / (name + ".svg"), metadata={"Date": None})
    fig.savefig(
        folder / (name + ".png"),
        dpi=170,
        metadata={"Software": "Matplotlib; original study aggregate"},
    )
    plt.close(fig)


order = sorted(
    labels, key=lambda name: -result["metrics"]["original"][name]["pair_rank"]
)
fig, ax = plt.subplots(figsize=(9, 6))
for i, name in enumerate(order):
    original = result["metrics"]["original"][name]["pair_rank"] * 100
    withheld = result["metrics"]["withheld"][name]["pair_rank"] * 100
    ax.plot([original, withheld], [i, i], color="#B9BEC5", linewidth=1.5, zorder=1)
    ax.scatter(
        [original],
        [i],
        color="#754B56",
        s=36,
        zorder=3,
        label="Source present" if i == 0 else None,
    )
    ax.scatter(
        [withheld],
        [i],
        facecolors="white",
        edgecolors="#3F6865",
        s=36,
        zorder=3,
        label="Source withheld" if i == 0 else None,
    )
ax.set_yticks(range(len(order)), [labels[n] for n in order])
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.set_xlabel("Paired ranking score (%) — 160 held-out question pairs")
ax.grid(axis="x", color="#ECEDEF")
ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.26), ncol=2)
ax.set_title("Evidence calibration ties the strongest controls", loc="left", pad=18)
save(fig, "paired-ranking")

fig, ax = plt.subplots(figsize=(9, 4.5))
names = ["C", "S", "E", "N", "minicheck"]
boxes = []
for name in names:
    summary = result["secondary_descriptive"]["score_changes"][name]
    q = summary["quantiles_0_25_50_75_100"]
    boxes.append(
        {
            "label": labels[name],
            "whislo": q[0],
            "q1": q[1],
            "med": q[2],
            "q3": q[3],
            "whishi": q[4],
            "mean": summary["mean_original_minus_withheld"],
            "fliers": [],
        }
    )
ax.bxp(
    boxes,
    orientation="horizontal",
    showmeans=True,
    patch_artist=True,
    boxprops={"facecolor": "#E8DEE1", "edgecolor": "#754B56"},
    medianprops={"color": "#754B56", "linewidth": 2},
    meanprops={
        "marker": "o",
        "markerfacecolor": "#3F6865",
        "markeredgecolor": "#3F6865",
        "markersize": 4,
    },
)
ax.axvline(0, color="#7A7F88", linewidth=1)
ax.set_xlabel("Original score minus source-withheld score — 320 test candidates")
ax.set_title(
    "Source sensitivity varies across the native measurements", loc="left", pad=18
)
ax.text(
    0,
    -0.22,
    "Whiskers: observed minimum/maximum. Box: middle 50%. Dot: mean.",
    transform=ax.transAxes,
    color="#626872",
    fontsize=9,
)
save(fig, "source-sensitivity")

fig, ax = plt.subplots(figsize=(8, 5))
test = [
    row
    for row in result["rows"]
    if row["split"] == "test" and row["view"] == "original"
]
for name, color in [("l_ce", "#754B56"), ("l_cs", "#7A7F88"), ("minicheck", "#3F6865")]:
    points = []
    for threshold in sorted({row["scores"][name] for row in test}, reverse=True):
        accepted = [row for row in test if row["scores"][name] >= threshold]
        points.append(
            (
                100 * len(accepted) / 320,
                100 * sum(row["gold"] == 0 for row in accepted) / len(accepted),
            )
        )
    ax.plot(*zip(*points), label=labels[name], color=color, linewidth=1.7)
ax.set(
    xlim=(0, 100),
    ylim=(0, 100),
    xlabel="Test candidates accepted (%)",
    ylabel="Accepted-candidate error (%)",
)
ax.grid(color="#ECEDEF")
ax.legend(frameon=False)
ax.set_title("Cutoff replay on the same balanced test candidates", loc="left", pad=18)
ax.text(
    0,
    -0.2,
    "Nonempty accepted sets only. Zero acceptance has undefined error, not zero error.",
    transform=ax.transAxes,
    color="#626872",
    fontsize=9,
)
save(fig, "risk-coverage")

fig, ax = plt.subplots(figsize=(6.5, 5))
ax.plot([0, 1], [0, 1], color="#7A7F88", linestyle="--", linewidth=1)
for view, color, marker in [("original", "#754B56", "o"), ("withheld", "#3F6865", "s")]:
    bins = result["secondary_descriptive"]["calibration"][view]["l_ce"]["bins"]
    bins = [b for b in bins if b["count"]]
    ax.scatter(
        [b["mean_score"] for b in bins],
        [b["publisher_right_rate"] for b in bins],
        color=color,
        marker=marker,
        s=35,
        label="Source present" if view == "original" else "Source withheld",
    )
ax.set(
    xlim=(0, 1),
    ylim=(0, 1),
    xlabel="Mean evidence-calibrator score in bin",
    ylabel="Publisher-right candidate fraction",
)
ax.legend(frameon=False)
ax.grid(color="#ECEDEF")
ax.set_title("Descriptive calibration on a balanced candidate set", loc="left", pad=18)
save(fig, "descriptive-calibration")
print("Saved four SVG/PNG figures from unchanged validated numerical evidence")
