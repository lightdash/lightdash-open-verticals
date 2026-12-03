"""Draws the homepage chart: the share of hospitals in the readmissions programme penalised each fiscal year.

The homepage shows it from GitHub (assets/homepage/readmission-penalties-by-year.png on main), so redraw it when CMS
publishes a new fiscal year (each August) and update the figures in lightdash/homepages/hospitals.yml at the same time.

The figures come from this query against the showcase's dataset:

    select fiscal_year, round(100 * countif(is_penalised) / count(*), 1) as pct_penalised
    from fct_readmission_penalties group by 1 order by 1

Run: uv run --with matplotlib python assets/homepage/draw_penalty_chart.py assets/homepage/readmission-penalties-by-year.png
"""

import logging
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027]
PCT = [81.9, 82.5, 82.6, 82.0, 74.7, 77.6, 78.6, 78.2, 80.2]
NAVY, INK, MUTED, GRID = "#1B2A4A", "#1F2937", "#6B7280", "#E5E7EB"
plt.rcParams["font.family"] = ["Inter", "Helvetica Neue", "Arial", "sans-serif"]
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=200)
fig.patch.set_facecolor("white")
ax.set_facecolor("white")
w = 0.62
for i, (y, p) in enumerate(zip(YEARS, PCT)):
    ax.bar(i, p, width=w, color=NAVY if y == YEARS[-1] else "#8A9BBF", linewidth=0)
    ax.text(
        i,
        p + 2.2,
        f"{p:.0f}%",
        ha="center",
        va="bottom",
        fontsize=13,
        color=INK if y == YEARS[-1] else MUTED,
        fontweight="bold" if y == YEARS[-1] else "normal",
    )
ax.set_xlim(-0.6, len(YEARS) - 0.4)
ax.set_ylim(0, 100)
ax.set_xticks(
    range(len(YEARS)), [f"FY {str(y)[2:]}" for y in YEARS], fontsize=12, color=MUTED
)
ax.set_yticks([0, 50, 100], ["0%", "50%", "100%"], fontsize=11, color=MUTED)
ax.yaxis.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
for spine in ax.spines.values():
    spine.set_visible(False)
ax.tick_params(length=0, pad=8)
ax.set_title(
    "Share of hospitals in the programme penalised, by fiscal year",
    loc="left",
    fontsize=14,
    color=INK,
    pad=14,
)
fig.text(
    0.067,
    0.01,
    "Source: CMS Hospital Readmissions Reduction Program",
    fontsize=10,
    color=MUTED,
)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(sys.argv[1], facecolor="white")
