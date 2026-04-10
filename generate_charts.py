"""
generate_charts.py
Creates visual chart outputs from the SQL query results.
Charts are saved both locally (outputs/charts/) and into the portfolio repo
images directory so the HTML page can reference them.

Usage:
    python generate_charts.py
"""

import os
import sqlite3
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "nz_building_consents.db")
LOCAL_OUT = os.path.join(BASE_DIR, "outputs", "charts")
PORTFOLIO_OUT = (
    r"C:\Users\mathu\OneDrive\Desktop\Job\mathurishan.github.io"
    r"\images\projects\sql\nz-building-consents"
)

os.makedirs(LOCAL_OUT, exist_ok=True)
os.makedirs(PORTFOLIO_OUT, exist_ok=True)

# Brand colour palette (matches a clean modern analytics look)
TEAL = "#2EBAAE"
NAVY = "#1F2D3D"
CORAL = "#E8674F"
GOLD = "#F2B544"
SLATE = "#52657A"
LIGHT_GREY = "#E9ECEF"

PALETTE = [TEAL, CORAL, GOLD, NAVY, SLATE, "#7B68A6", "#6BA368", "#C77DFF"]

# Global plot styling
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 15,
    "axes.titleweight": "bold",
    "axes.labelsize": 11,
    "axes.edgecolor": SLATE,
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": SLATE,
    "ytick.color": SLATE,
    "axes.labelcolor": NAVY,
    "axes.titlecolor": NAVY,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "savefig.dpi": 140,
    "savefig.bbox": "tight",
})


def save(fig, name):
    """Save a figure to both the local outputs and the portfolio repo."""
    local_path = os.path.join(LOCAL_OUT, name)
    portfolio_path = os.path.join(PORTFOLIO_OUT, name)
    fig.savefig(local_path)
    fig.savefig(portfolio_path)
    plt.close(fig)
    print(f"  Saved: {name}")


# ---------------------------------------------------------------------------
# Connect
# ---------------------------------------------------------------------------
conn = sqlite3.connect(DB_PATH)
print(f"Generating charts to:\n  {LOCAL_OUT}\n  {PORTFOLIO_OUT}\n")


# ---------------------------------------------------------------------------
# CHART 1: Regional Pipeline 2025 - Horizontal bar chart (HERO IMAGE)
# ---------------------------------------------------------------------------
print("Chart 1: Regional Pipeline 2025...")
rows = conn.execute("""
    SELECT r.region_name,
           ROUND(SUM(f.value_nzd) / 1e6, 1) AS value_m,
           SUM(f.number_of_consents) AS consents
    FROM fact_region_consents f
    JOIN dim_date d ON f.date_id = d.date_id
    JOIN dim_region r ON f.region_id = r.region_id
    JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
    WHERE d.year = 2025
      AND r.is_aggregate = 0
      AND bt.building_type_name = 'All buildings'
      AND f.consent_nature = 'New'
    GROUP BY r.region_name
    ORDER BY value_m DESC
""").fetchall()

regions = [r[0].replace(" Region", "") for r in rows]
values = [r[1] for r in rows]

fig, ax = plt.subplots(figsize=(11, 7))
colors = [TEAL if i == 0 else SLATE for i in range(len(regions))]
bars = ax.barh(regions[::-1], values[::-1], color=colors[::-1], edgecolor="white")

for bar, val in zip(bars, values[::-1]):
    ax.text(bar.get_width() + max(values) * 0.01,
            bar.get_y() + bar.get_height() / 2,
            f"${val:,.0f}M",
            va="center", fontsize=10, color=NAVY)

ax.set_xlabel("Total New Consent Value (NZD Millions)", fontsize=12)
ax.set_title("New Zealand Regional Building Pipeline 2025\nAuckland leads at $9.7B — more than double Canterbury",
             pad=18, loc="left")
ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f"${x:,.0f}M"))
ax.set_xlim(0, max(values) * 1.18)
ax.grid(axis="x", alpha=0.3, linestyle="--")
ax.set_axisbelow(True)
plt.tight_layout()
save(fig, "01_regional_pipeline_2025.png")


# ---------------------------------------------------------------------------
# CHART 2: Dwelling Type Mix Shift - Stacked area chart
# ---------------------------------------------------------------------------
print("Chart 2: Dwelling Type Mix Shift...")
rows = conn.execute("""
    SELECT d.year,
           bt.building_type_name,
           SUM(f.number_of_consents) AS consents
    FROM fact_region_consents f
    JOIN dim_date d ON f.date_id = d.date_id
    JOIN dim_region r ON f.region_id = r.region_id
    JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
    WHERE r.region_name = 'New Zealand'
      AND bt.building_type_name IN
          ('Houses', 'Apartments',
           'Townhouses, flats, units, and other dwellings',
           'Retirement village units')
      AND f.consent_nature = 'New'
      AND d.year BETWEEN 2015 AND 2025
    GROUP BY d.year, bt.building_type_name
    ORDER BY d.year
""").fetchall()

years = sorted(set(r[0] for r in rows))
types_order = ["Houses", "Townhouses, flats, units, and other dwellings",
               "Apartments", "Retirement village units"]
type_labels = ["Houses", "Townhouses & Units", "Apartments", "Retirement Village"]
data = {t: [0] * len(years) for t in types_order}
for year, t, c in rows:
    if t in data:
        data[t][years.index(year)] = c

# Convert to percentages
totals = np.array([sum(data[t][i] for t in types_order) for i in range(len(years))])
pct_data = {t: np.array(data[t]) / totals * 100 for t in types_order}

fig, ax = plt.subplots(figsize=(11, 6.5))
colors = [TEAL, CORAL, GOLD, SLATE]
ax.stackplot(years, *[pct_data[t] for t in types_order],
             labels=type_labels, colors=colors, alpha=0.92, edgecolor="white", linewidth=1)

ax.set_title("New Zealand Dwelling Type Mix Shift (2015–2025)\nHouses fell from 70% to 45% as townhouses surged from 14% to 44%",
             pad=18, loc="left")
ax.set_xlabel("Year", fontsize=12)
ax.set_ylabel("Share of New Dwelling Consents (%)", fontsize=12)
ax.set_xlim(years[0], years[-1])
ax.set_ylim(0, 100)
ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False, fontsize=10)
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_axisbelow(True)
plt.tight_layout()
save(fig, "02_dwelling_mix_shift.png")


# ---------------------------------------------------------------------------
# CHART 3: COVID Impact and Recovery - Bar chart
# ---------------------------------------------------------------------------
print("Chart 3: COVID Impact and Recovery...")
rows = conn.execute("""
    WITH monthly AS (
        SELECT d.year, f.number_of_consents,
            CASE
                WHEN d.year = 2019 THEN '1. Pre-COVID\n(2019)'
                WHEN d.year = 2020 THEN '2. COVID Trough\n(2020)'
                WHEN d.year BETWEEN 2021 AND 2022 THEN '3. Recovery\n(2021–22)'
                WHEN d.year BETWEEN 2023 AND 2025 THEN '4. Recent\n(2023–25)'
            END AS period_group
        FROM fact_region_consents f
        JOIN dim_date d ON f.date_id = d.date_id
        JOIN dim_region r ON f.region_id = r.region_id
        JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
        WHERE r.region_name = 'New Zealand'
          AND bt.building_type_name = 'All buildings'
          AND f.consent_nature = 'New'
          AND d.year BETWEEN 2019 AND 2025
    )
    SELECT period_group, ROUND(AVG(number_of_consents), 0)
    FROM monthly
    WHERE period_group IS NOT NULL
    GROUP BY period_group
    ORDER BY period_group
""").fetchall()

phases = [r[0] for r in rows]
avgs = [r[1] for r in rows]

fig, ax = plt.subplots(figsize=(10, 6.5))
colors = [SLATE, CORAL, TEAL, GOLD]
bars = ax.bar(phases, avgs, color=colors, edgecolor="white", linewidth=1.5, width=0.65)

for bar, v in zip(bars, avgs):
    ax.text(bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 60,
            f"{int(v):,}", ha="center", fontsize=12, color=NAVY, fontweight="bold")

ax.set_title("COVID Impact on Building Consents\nThe recovery surge (2021–22) overshot the pre-COVID baseline",
             pad=18, loc="left")
ax.set_ylabel("Avg Monthly New Consents", fontsize=12)
ax.set_ylim(0, max(avgs) * 1.18)
ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f"{int(x):,}"))
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_axisbelow(True)
plt.tight_layout()
save(fig, "03_covid_impact.png")


# ---------------------------------------------------------------------------
# CHART 4: YoY Growth Heatmap - regions vs years
# ---------------------------------------------------------------------------
print("Chart 4: YoY Growth Heatmap...")
rows = conn.execute("""
    WITH annual AS (
        SELECT r.region_name, d.year,
               SUM(f.number_of_consents) AS c
        FROM fact_region_consents f
        JOIN dim_date d ON f.date_id = d.date_id
        JOIN dim_region r ON f.region_id = r.region_id
        JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
        WHERE d.year BETWEEN 2020 AND 2025
          AND r.is_aggregate = 0
          AND bt.building_type_name = 'All buildings'
          AND f.consent_nature = 'New'
        GROUP BY r.region_name, d.year
    )
    SELECT region_name, year, c,
           LAG(c) OVER (PARTITION BY region_name ORDER BY year) AS prev
    FROM annual
""").fetchall()

# Build matrix: regions x years
yoy_data = {}
for name, year, c, prev in rows:
    if prev:
        yoy_data.setdefault(name, {})[year] = (c - prev) / prev * 100

# Sort regions by 2025 total consent activity for ordering
region_totals = conn.execute("""
    SELECT r.region_name, SUM(f.number_of_consents)
    FROM fact_region_consents f
    JOIN dim_date d ON f.date_id = d.date_id
    JOIN dim_region r ON f.region_id = r.region_id
    JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
    WHERE d.year = 2025 AND r.is_aggregate = 0
      AND bt.building_type_name = 'All buildings'
      AND f.consent_nature = 'New'
    GROUP BY r.region_name
    ORDER BY 2 DESC
""").fetchall()
region_order = [r[0] for r in region_totals]
years_yoy = sorted({y for d in yoy_data.values() for y in d})

matrix = np.array([[yoy_data.get(r, {}).get(y, np.nan) for y in years_yoy]
                   for r in region_order])

fig, ax = plt.subplots(figsize=(10, 8))
vmax = max(abs(np.nanmin(matrix)), abs(np.nanmax(matrix)))
im = ax.imshow(matrix, cmap="RdYlGn", aspect="auto",
               vmin=-vmax, vmax=vmax)

ax.set_xticks(range(len(years_yoy)))
ax.set_xticklabels(years_yoy)
ax.set_yticks(range(len(region_order)))
ax.set_yticklabels([r.replace(" Region", "") for r in region_order])

# Annotate cells
for i in range(len(region_order)):
    for j in range(len(years_yoy)):
        v = matrix[i, j]
        if not np.isnan(v):
            color = "white" if abs(v) > vmax * 0.55 else NAVY
            ax.text(j, i, f"{v:+.0f}%", ha="center", va="center",
                    color=color, fontsize=9, fontweight="bold")

ax.set_title("Year-over-Year Consent Growth by Region (2021–2025)\nGreen = growing, Red = shrinking",
             pad=18, loc="left")
ax.set_xlabel("Year", fontsize=12)

cbar = plt.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
cbar.set_label("YoY % Change", color=NAVY)
ax.tick_params(axis="both", which="both", length=0)
plt.tight_layout()
save(fig, "04_yoy_growth_heatmap.png")


# ---------------------------------------------------------------------------
# CHART 5: Top 10 Territorial Authorities - Horizontal bar chart
# ---------------------------------------------------------------------------
print("Chart 5: Top 10 Territorial Authorities...")
rows = conn.execute("""
    SELECT a.authority_name, r.region_name,
           ROUND(SUM(f.value_nzd) / 1e6, 1) AS value_m
    FROM fact_ta_consents f
    JOIN dim_date d ON f.date_id = d.date_id
    JOIN dim_authority a ON f.authority_id = a.authority_id
    JOIN dim_region r ON a.region_id = r.region_id
    JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
    WHERE d.year = 2025
      AND a.authority_name NOT IN ('New Zealand', 'Area Outside Territorial Authority')
      AND bt.building_type_name = 'All buildings'
      AND f.consent_nature = 'New'
    GROUP BY a.authority_name, r.region_name
    ORDER BY value_m DESC
    LIMIT 10
""").fetchall()

ta_names = [f"{r[0]} ({r[1].replace(' Region', '')})" for r in rows]
ta_values = [r[2] for r in rows]

fig, ax = plt.subplots(figsize=(11, 7))
# Hamilton highlight
colors = []
for n in ta_names:
    if "Hamilton" in n:
        colors.append(CORAL)
    elif "Auckland" in n:
        colors.append(TEAL)
    else:
        colors.append(SLATE)

bars = ax.barh(ta_names[::-1], ta_values[::-1], color=colors[::-1], edgecolor="white")
for bar, val in zip(bars, ta_values[::-1]):
    ax.text(bar.get_width() + max(ta_values) * 0.01,
            bar.get_y() + bar.get_height() / 2,
            f"${val:,.0f}M",
            va="center", fontsize=10, color=NAVY)

ax.set_title("Top 10 Territorial Authorities by 2025 Consent Value\nAuckland city alone outpaces every other TA combined",
             pad=18, loc="left")
ax.set_xlabel("Total New Consent Value (NZD Millions)", fontsize=12)
ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f"${x:,.0f}M"))
ax.set_xlim(0, max(ta_values) * 1.18)
ax.grid(axis="x", alpha=0.3, linestyle="--")
ax.set_axisbelow(True)
plt.tight_layout()
save(fig, "05_top_10_tas.png")


# ---------------------------------------------------------------------------
# CHART 6: Hamilton vs National - Line chart with moving averages
# ---------------------------------------------------------------------------
print("Chart 6: Hamilton vs National...")
rows = conn.execute("""
    WITH hamilton AS (
        SELECT d.date_id, d.year, d.month,
               f.number_of_consents AS h_c
        FROM fact_ta_consents f
        JOIN dim_date d ON f.date_id = d.date_id
        JOIN dim_authority a ON f.authority_id = a.authority_id
        JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
        WHERE a.authority_name = 'Hamilton City'
          AND bt.building_type_name = 'Dwelling units'
          AND f.consent_nature = 'New'
          AND d.year >= 2019
    ),
    national AS (
        SELECT d.date_id, f.number_of_consents AS n_c
        FROM fact_region_consents f
        JOIN dim_date d ON f.date_id = d.date_id
        JOIN dim_region r ON f.region_id = r.region_id
        JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
        WHERE r.region_name = 'New Zealand'
          AND bt.building_type_name = 'Dwelling units'
          AND f.consent_nature = 'New'
          AND d.year >= 2019
    )
    SELECT h.date_id, h.year, h.month, h.h_c, n.n_c
    FROM hamilton h JOIN national n ON h.date_id = n.date_id
    ORDER BY h.date_id
""").fetchall()

dates = [r[1] + (r[2] - 1) / 12 for r in rows]
ham = np.array([r[3] for r in rows])
nat = np.array([r[4] for r in rows])

# 3-month moving average
def mavg(x, w=3):
    out = np.full_like(x, np.nan, dtype=float)
    for i in range(len(x)):
        s = max(0, i - w + 1)
        out[i] = np.mean(x[s:i + 1])
    return out

ham_ma = mavg(ham)
nat_ma = mavg(nat)

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)

# Top: National
ax1.fill_between(dates, nat, alpha=0.15, color=TEAL)
ax1.plot(dates, nat, color=TEAL, alpha=0.4, linewidth=1, label="Monthly")
ax1.plot(dates, nat_ma, color=TEAL, linewidth=2.5, label="3-month moving avg")
ax1.set_ylabel("New Zealand", fontsize=12, color=NAVY, fontweight="bold")
ax1.set_title("Hamilton City vs New Zealand: New Dwelling Consents (2019–2025)\nHamilton's pipeline has cooled sharply since 2022, trailing the national rebound",
              pad=14, loc="left")
ax1.legend(loc="upper right", frameon=False)
ax1.grid(axis="y", alpha=0.3, linestyle="--")
ax1.set_axisbelow(True)
ax1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f"{int(x):,}"))

# Bottom: Hamilton
ax2.fill_between(dates, ham, alpha=0.15, color=CORAL)
ax2.plot(dates, ham, color=CORAL, alpha=0.4, linewidth=1, label="Monthly")
ax2.plot(dates, ham_ma, color=CORAL, linewidth=2.5, label="3-month moving avg")
ax2.set_ylabel("Hamilton City", fontsize=12, color=NAVY, fontweight="bold")
ax2.set_xlabel("Year", fontsize=12)
ax2.legend(loc="upper right", frameon=False)
ax2.grid(axis="y", alpha=0.3, linestyle="--")
ax2.set_axisbelow(True)
ax2.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f"{int(x):,}"))

plt.tight_layout()
save(fig, "06_hamilton_deep_dive.png")


# ---------------------------------------------------------------------------
# CHART 7: Supply Concentration - Top 3 share over time
# ---------------------------------------------------------------------------
print("Chart 7: Supply Concentration...")
rows = conn.execute("""
    WITH regional_annual AS (
        SELECT d.year, r.region_name,
               SUM(f.number_of_consents) AS c
        FROM fact_region_consents f
        JOIN dim_date d ON f.date_id = d.date_id
        JOIN dim_region r ON f.region_id = r.region_id
        JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
        WHERE r.is_aggregate = 0
          AND bt.building_type_name = 'Dwelling units'
          AND f.consent_nature = 'New'
          AND d.year BETWEEN 2015 AND 2025
        GROUP BY d.year, r.region_name
    ),
    ranked AS (
        SELECT year, region_name, c,
               RANK() OVER (PARTITION BY year ORDER BY c DESC) AS rk,
               SUM(c) OVER (PARTITION BY year) AS national_total
        FROM regional_annual
    )
    SELECT year,
           ROUND(SUM(CASE WHEN rk <= 3 THEN c ELSE 0 END) * 100.0
                 / MAX(national_total), 1) AS top3_pct,
           MAX(national_total) AS total
    FROM ranked
    GROUP BY year
    ORDER BY year
""").fetchall()

years_c = [r[0] for r in rows]
top3_pct = [r[1] for r in rows]

fig, ax = plt.subplots(figsize=(11, 6.5))
ax.fill_between(years_c, top3_pct, alpha=0.18, color=CORAL)
ax.plot(years_c, top3_pct, color=CORAL, linewidth=3, marker="o",
        markersize=9, markerfacecolor="white", markeredgewidth=2.5,
        markeredgecolor=CORAL)

for x, y in zip(years_c, top3_pct):
    ax.text(x, y + 0.6, f"{y:.1f}%", ha="center", fontsize=10,
            color=NAVY, fontweight="bold")

ax.set_title("Supply Concentration Risk: Top 3 Regions' Share of National Dwelling Consents\nAuckland + Canterbury + Waikato now control 70.9% of supply, up from 62.3% in 2017",
             pad=18, loc="left")
ax.set_xlabel("Year", fontsize=12)
ax.set_ylabel("Top 3 Regions Share (%)", fontsize=12)
ax.set_ylim(55, 78)
ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_axisbelow(True)
plt.tight_layout()
save(fig, "07_supply_concentration.png")


# ---------------------------------------------------------------------------
# CHART 8: Seasonal Pattern - Monthly average consents
# ---------------------------------------------------------------------------
print("Chart 8: Seasonal Pattern...")
rows = conn.execute("""
    SELECT d.month, d.month_name, d.is_summer,
           ROUND(AVG(f.number_of_consents), 0)
    FROM fact_region_consents f
    JOIN dim_date d ON f.date_id = d.date_id
    JOIN dim_region r ON f.region_id = r.region_id
    JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
    WHERE r.region_name = 'New Zealand'
      AND bt.building_type_name = 'All buildings'
      AND f.consent_nature = 'New'
      AND d.year BETWEEN 2015 AND 2025
    GROUP BY d.month, d.month_name, d.is_summer
    ORDER BY d.month
""").fetchall()

months = [r[1][:3] for r in rows]
avgs_m = [r[3] for r in rows]
is_sum = [r[2] for r in rows]
colors_s = [GOLD if s == 1 else TEAL for s in is_sum]

fig, ax = plt.subplots(figsize=(11, 6.5))
bars = ax.bar(months, avgs_m, color=colors_s, edgecolor="white", linewidth=1.2)

for bar, v in zip(bars, avgs_m):
    ax.text(bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 50,
            f"{int(v):,}", ha="center", fontsize=9, color=NAVY)

ax.set_title("Seasonal Pattern: Average Monthly Building Consents (2015–2025)\nNovember peaks at 3,931; January troughs at 2,594 due to NZ summer holidays",
             pad=18, loc="left")
ax.set_ylabel("Avg Monthly New Consents", fontsize=12)
ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f"{int(x):,}"))
ax.set_ylim(0, max(avgs_m) * 1.13)

# Legend
import matplotlib.patches as mpatches
sum_patch = mpatches.Patch(color=GOLD, label="NZ Summer (Nov–Mar)")
win_patch = mpatches.Patch(color=TEAL, label="Off-season (Apr–Oct)")
ax.legend(handles=[sum_patch, win_patch], loc="upper right", frameon=False)
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_axisbelow(True)
plt.tight_layout()
save(fig, "08_seasonal_pattern.png")


# ---------------------------------------------------------------------------
# CHART 9: Value quartile map - Premium vs Budget regions
# ---------------------------------------------------------------------------
print("Chart 9: Value Quartile Segmentation...")
rows = conn.execute("""
    WITH region_value AS (
        SELECT r.region_name,
               ROUND(SUM(f.value_nzd) / NULLIF(SUM(f.number_of_consents), 0), 0) AS avg_v
        FROM fact_region_consents f
        JOIN dim_date d ON f.date_id = d.date_id
        JOIN dim_region r ON f.region_id = r.region_id
        JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
        WHERE d.year BETWEEN 2023 AND 2025
          AND r.is_aggregate = 0
          AND bt.building_type_name = 'All buildings'
          AND f.consent_nature = 'New'
        GROUP BY r.region_name
    )
    SELECT region_name, avg_v,
           NTILE(4) OVER (ORDER BY avg_v) AS q
    FROM region_value
    ORDER BY avg_v DESC
""").fetchall()

names_q = [r[0].replace(" Region", "") for r in rows]
vals_q = [r[1] / 1000 for r in rows]  # Convert to thousands
quartiles = [r[2] for r in rows]
q_colors = {4: TEAL, 3: GOLD, 2: SLATE, 1: CORAL}
q_labels = {4: "Premium", 3: "Above Average", 2: "Below Average", 1: "Budget"}
colors_q = [q_colors[q] for q in quartiles]

fig, ax = plt.subplots(figsize=(11, 7))
bars = ax.barh(names_q[::-1], vals_q[::-1], color=colors_q[::-1], edgecolor="white")
for bar, val in zip(bars, vals_q[::-1]):
    ax.text(bar.get_width() + max(vals_q) * 0.01,
            bar.get_y() + bar.get_height() / 2,
            f"${val:,.0f}k",
            va="center", fontsize=10, color=NAVY)

ax.set_title("Regional Value Segmentation: Avg Consent Value (2023–2025)\nQuartiles classify regions from Premium to Budget construction markets",
             pad=18, loc="left")
ax.set_xlabel("Avg Value per Consent (NZD Thousands)", fontsize=12)
ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f"${int(x):,}k"))
ax.set_xlim(0, max(vals_q) * 1.18)

# Legend
patches = [mpatches.Patch(color=q_colors[q], label=q_labels[q]) for q in [4, 3, 2, 1]]
ax.legend(handles=patches, loc="lower right", frameon=False, title="Quartile")
ax.grid(axis="x", alpha=0.3, linestyle="--")
ax.set_axisbelow(True)
plt.tight_layout()
save(fig, "09_value_quartiles.png")


conn.close()
print("\nAll charts generated successfully.")
