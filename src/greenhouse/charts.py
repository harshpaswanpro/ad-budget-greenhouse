"""Four charts for the README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, SOFT, WEAK, STRONG = "#10243f", "#5b6b80", "#c4472b", "#1f7a4d"


def _axes(title: str, note: str, wide: float = 9, tall: float = 4.4):
    fig, ax = plt.subplots(figsize=(wide, tall), dpi=150)
    fig.subplots_adjust(top=0.8, bottom=0.15, left=0.09, right=0.96)
    fig.text(0.02, 0.93, title, fontsize=14, fontweight="bold", color=INK)
    fig.text(0.02, 0.865, note, fontsize=10, color=SOFT)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#c5cedb")
    ax.tick_params(colors=SOFT, length=0)
    ax.set_axisbelow(True)
    return fig, ax


def _save(fig, out: Path) -> None:
    fig.savefig(out, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def draw(found: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rep = found["repetition"]
    names = [str(r["nth"]) for r in rep[:-1]] + [f"{rep[-1]['nth']}+"]
    fig, ax = _axes("Showing the same ad again pays less each time",
                    "Value earned per unit of spend, by how many times the person had been shown the campaign. Click rate in brackets")
    bars = ax.bar(names, [r["roas"] for r in rep], color=[STRONG] + [WEAK if i == len(rep) - 1 else "#8fa3bd" for i in range(1, len(rep))], width=0.72)
    for b, r in zip(bars, rep, strict=True):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08, f"{r['roas']:.1f}\n({r['ctr']:.0f}%)", ha="center", fontsize=9, color=INK)
    ax.set_ylim(0, max(r["roas"] for r in rep) * 1.2)
    ax.set_xlabel("Ad number for this person", color=SOFT)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    _save(fig, out / "repeats.png")

    fig, ax = _axes("For big campaigns, waiting costs money", "Extra value for the month from the same budget, by the day it was moved. Average of groups of ten campaigns")
    for name, colour, label in (("big", INK, "100 biggest"), ("small", WEAK, "Numbers 301 to 500")):
        t = [x for x in found["timing"] if x["size"] == name]
        days = [x["day"] for x in t]
        ax.fill_between(days, [x["gain"] - x["margin"] for x in t], [x["gain"] + x["margin"] for x in t], color=colour, alpha=0.12, linewidth=0)
        ax.plot(days, [x["gain"] for x in t], color=colour, linewidth=2.2, marker="o", markersize=7)
        top = max(t, key=lambda x: x["gain"]) if name == "small" else t[0]
        ax.text(top["day"], top["gain"] + (-2.5 if name == "small" else 1.2), label, color=colour, fontweight="bold", ha="left")
    ax.set_ylim(0, None)
    ax.set_xticks([x["day"] for x in found["timing"] if x["size"] == "big"])
    ax.set_yticks([0, 5, 10, 15], ["0", "+5%", "+10%", "+15%"])
    ax.set_xlabel("Day the budget was moved", color=SOFT)
    _save(fig, out / "timing.png")

    fig, ax = _axes("Weak campaigns recover a little, strong ones cool down", "Value per unit of spend for five equal groups, ranked on days 1 to 15")
    for g in found["groups"]:
        colour = WEAK if g["group"] == 1 else STRONG if g["group"] == 5 else "#8fa3bd"
        ax.plot([0, 1], [g["before"], g["after"]], color=colour, linewidth=2.2, marker="o", markersize=8)
        ax.text(-0.03, g["before"], f"{g['before']:.1f}", ha="right", va="center", color=INK)
        ax.text(1.03, g["after"], f"{g['after']:.1f}", ha="left", va="center", color=INK)
    ax.text(1.13, found["groups"][0]["after"], "weakest fifth", va="center", color=WEAK, fontweight="bold")
    ax.text(1.13, found["groups"][-1]["after"], "strongest fifth", va="center", color=STRONG, fontweight="bold")
    ax.set_xlim(-0.2, 1.55)
    ax.set_ylim(0, None)
    ax.set_xticks([0, 1], ["Days 1 to 15", "Days 16 to 30"])
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    _save(fig, out / "groups.png")

    fig, ax = _axes("One day of data is a poor judge", "Of the campaigns that looked weakest, the share still below the middle on days 16 to 30. A guess scores 50%")
    e = found["early"]
    ax.axhline(50, color=WEAK, linewidth=1.5, linestyle=(0, (4, 3)))
    ax.text(e[-1]["days"], 51, "guessing", ha="right", color=WEAK)
    ax.plot([x["days"] for x in e], [x["right_share"] for x in e], color=INK, linewidth=2.2, marker="o", markersize=7)
    for x in e:
        ax.text(x["days"], x["right_share"] + 1.8, f"{x['right_share']:.0f}%", ha="center", color=INK)
    ax.set_ylim(45, 95)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xticks([x["days"] for x in e])
    ax.set_xlabel("Days of data", color=SOFT)
    _save(fig, out / "early.png")
