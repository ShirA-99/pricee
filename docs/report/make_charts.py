"""Evaluation charts for the final report, read from backend/eval/results.md (the evaluation's own output).

Run: .venv\\Scripts\\python.exe make_charts.py   (writes assets/charts/*.png)
"""

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
RESULTS = HERE.parents[1] / "backend" / "eval" / "results.md"
OUT = HERE / "assets" / "charts"

# Reference palette (dataviz skill), light mode: categorical slots 1-3, text inks, hairline grid.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
BLUE_LIGHT = "#84b9f3"
INK, MUTED, GRID = "#191919", "#666666", "#e3e3e3"


def table(section: str) -> list[tuple[str, list[float]]]:
    """Rows (name, [P, R, F1, Acc, TP, FP, FN, TN]) of the markdown table under `## section`."""
    text = RESULTS.read_text(encoding="utf-8")
    block = text.split(f"## {section}", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in block.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 9 and re.fullmatch(r"[\d.]+", cells[1]):
            rows.append((cells[0], [float(c) for c in cells[1:]]))
    return rows


def style(ax: plt.Axes) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def threshold_sweep() -> None:
    rows = table("Threshold sweep (current calibration)")
    t = [float(name.split()[-1]) for name, _ in rows]
    series = [("Precision", BLUE, 0), ("Recall", ORANGE, 1), ("F1", AQUA, 2)]
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=200)
    style(ax)
    for label, color, i in series:
        values = [r[1][i] for r in rows]
        ax.plot(t, values, color=color, linewidth=2, marker="o", markersize=4.5,
                markeredgecolor="white", markeredgewidth=1.2, label=label, zorder=3)
        ax.annotate(label, (t[-1], values[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9, color=INK)
    ax.axvline(0.50, color=MUTED, linewidth=1, zorder=2)
    f1_at = dict(zip(t, (r[1][2] for r in rows), strict=True))[0.50]
    ax.annotate(f"Chosen threshold 0.50\nF1 = {f1_at:.3f}", (0.50, f1_at), xytext=(14, 30),
                textcoords="offset points", fontsize=8.5, color=INK,
                arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.8})
    ax.set_xlim(0.28, 1.02)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Match-confidence threshold", fontsize=9, color=MUTED)
    ax.set_ylabel("Score", fontsize=9, color=MUTED)
    ax.legend(loc="lower left", frameon=False, fontsize=9, ncol=3)
    fig.tight_layout()
    fig.savefig(OUT / "threshold_sweep.png")
    plt.close(fig)


def ablation() -> None:
    rows = table("Ablation (each at its best threshold)")
    names = [re.sub(r" @ [\d.]+$", "", name).replace("Doc formula 40/30/20/10", "Weighted 40/30/20/10")
             .replace("Doc formula", "Weighted 40/30/20/10") for name, _ in rows]
    f1 = [r[1][2] for r in rows]
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200)
    style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    # A dot plot, not bars: the axis is zoomed to 0.60-0.76, and bars would imply a zero baseline.
    y = list(range(len(rows)))[::-1]
    colors = [BLUE if i == len(rows) - 1 else BLUE_LIGHT for i in range(len(rows))]
    ax.hlines(y, 0.6, f1, color=GRID, linewidth=1, zorder=1)
    ax.scatter(f1, y, s=70, color=colors, edgecolor="white", linewidth=1.5, zorder=3)
    for yi, v in zip(y, f1, strict=True):
        ax.text(v + 0.003, yi, f"{v:.3f}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y, names, fontsize=8.5, color=INK)
    ax.set_xlim(0.6, 0.76)
    ax.set_xlabel("F1 score (173 labelled pairs, each configuration at its best threshold)", fontsize=9, color=MUTED)
    fig.tight_layout()
    fig.savefig(OUT / "ablation.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    threshold_sweep()
    ablation()
    print("charts written to", OUT)


if __name__ == "__main__":
    main()
