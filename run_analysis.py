"""run_analysis.py: the whole Zomato Bangalore project in one script.

    pip install -r requirements.txt
    python run_analysis.py

Put the Kaggle download next to this script, either as zomato.csv or as the
zip file Kaggle gives you (archive.zip); there's no need to unzip it.

The script cleans the data, loads it into SQLite, runs every query in
analysis.sql, draws the charts and dashboard, and writes a finished README
with the real numbers. Everything to upload to GitHub ends up in upload/.
"""

import re
import shutil
import sqlite3
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "upload"
OUT.mkdir(exist_ok=True)
BAND_ORDER = ["Under 300", "300-600", "601-1000", "1001-2000", "Over 2000"]


def find_input() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    for name in ["zomato.csv", "archive.zip", "zomato-bangalore-restaurants.zip"]:
        if (HERE / name).exists():
            return HERE / name
    zips = sorted(HERE.glob("*.zip"))
    if zips:
        return zips[0]
    sys.exit("Put zomato.csv (or the Kaggle zip) in this folder, then run again.\n"
             "Download: https://www.kaggle.com/datasets/himanshupoddar/zomato-bangalore-restaurants")


def profile(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"dtype": df.dtypes.astype(str), "nulls": df.isna().sum(),
                         "null_%": (100 * df.isna().mean()).round(1)})


# =================================================================== 1. CLEAN
src = find_input()
print(f"Reading {src.name} (the full file takes about a minute)...")
raw = pd.read_csv(src, usecols=lambda c: c not in {"reviews_list", "menu_item"},
                  dtype=str, keep_default_na=True)
raw_full_cols = 17  # Kaggle file has 17 columns; 2 long text ones skipped while reading
rows_before = len(raw)
before = profile(raw)
nulls_before = int(raw.isna().sum().sum())
steps = []
step = lambda s: (print("  -", s), steps.append(s))

df = raw.rename(columns={"approx_cost(for two people)": "approx_cost",
                         "listed_in(type)": "listed_in_type",
                         "listed_in(city)": "listed_in_city",
                         "location": "area"}).copy()
df = df.drop(columns=[c for c in ["url", "phone", "dish_liked"] if c in df])
step("Dropped columns not needed for the analysis: url, phone, dish_liked, reviews_list, menu_item")

rate_text = df["rate"].astype("string").str.strip()
n_new, n_dash = int((rate_text == "NEW").sum()), int((rate_text == "-").sum())
df["is_new"] = (rate_text == "NEW").fillna(False).astype(int)
df["rate"] = pd.to_numeric(rate_text.str.replace(r"\s*/\s*5$", "", regex=True)
                           .replace({"NEW": pd.NA, "-": pd.NA}), errors="coerce")
step(f'`rate`: "4.1/5" → 4.1 (number). {n_new:,} "NEW" and {n_dash:,} "-" values set to blank, '
     f"not 0, so they don't drag averages down. Added an `is_new` flag.")

df["approx_cost"] = pd.to_numeric(df["approx_cost"].astype("string")
                                  .str.replace(",", "", regex=False).str.strip(), errors="coerce")
step('`approx_cost`: removed thousands commas ("1,200" → 1200) and converted to a number')

for col in ["online_order", "book_table"]:
    df[col] = df[col].astype("string").str.strip().str.lower().map({"yes": 1, "no": 0}).astype("Int64")
step("`online_order`, `book_table`: Yes/No → 1/0")

df["votes"] = pd.to_numeric(df["votes"], errors="coerce").fillna(0).astype(int)
for col in ["name", "address", "area", "rest_type", "cuisines", "listed_in_type", "listed_in_city"]:
    df[col] = df[col].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)

df = df.dropna(subset=["name", "address"])
dupes = int(df.duplicated(subset=["name", "address"]).sum())
df = (df.sort_values("votes", ascending=False)
        .drop_duplicates(subset=["name", "address"], keep="first")
        .sort_values(["area", "name"]).reset_index(drop=True))
step(f"Dropped {dupes:,} duplicate name + address rows. The same restaurant is listed once per "
     f"listing type and neighbourhood; the row with the most votes was kept.")

n_cuis = int(df["cuisines"].isna().sum())
df["cuisines"] = df["cuisines"].fillna("Unknown")
n_cost = int(df["approx_cost"].isna().sum())
df["cost_imputed"] = df["approx_cost"].isna().astype(int)
df["approx_cost"] = (df["approx_cost"]
                     .fillna(df.groupby(["area", "rest_type"])["approx_cost"].transform("median"))
                     .fillna(df["approx_cost"].median()).round().astype(int))
n_area = int(df["area"].isna().sum())
df["area"] = df["area"].fillna("Unknown")
df["rest_type"] = df["rest_type"].fillna("Unknown")
step(f"Missing values: {n_cuis:,} cuisines → 'Unknown'; {n_cost:,} costs → median of the same area and "
     f"restaurant type (flagged in `cost_imputed`); {n_area:,} areas → 'Unknown'; "
     f"ratings left blank on purpose")

df.insert(0, "restaurant_id", np.arange(1, len(df) + 1))
df["primary_cuisine"] = df["cuisines"].str.split(",").str[0].str.strip()
df["cost_band"] = pd.cut(df["approx_cost"], bins=[0, 300, 600, 1000, 2000, np.inf],
                         labels=BAND_ORDER).astype("string")
cuis = df[["restaurant_id"]].assign(cuisine=df["cuisines"].str.split(",")).explode("cuisine")
cuis["cuisine"] = cuis["cuisine"].str.strip()
cuis = cuis[cuis["cuisine"] != ""]
step(f"Added `restaurant_id`, `primary_cuisine` and `cost_band`, plus a `restaurant_cuisines` table "
     f"({len(cuis):,} rows, {cuis['cuisine'].nunique()} cuisines) so each cuisine is counted, "
     f"not just the first one listed")

after = profile(df)
nulls_after = int(df.isna().sum().sum())
df.to_csv(OUT / "zomato_clean.csv", index=False)
cuis.to_csv(OUT / "restaurant_cuisines.csv", index=False)
print(f"Cleaned: {rows_before:,} rows → {len(df):,} restaurants")

# =================================================================== 2. SQL
con = sqlite3.connect(":memory:")
df.to_sql("restaurants", con, index=False)
cuis.to_sql("restaurant_cuisines", con, index=False)
sql_text = (HERE / "analysis.sql").read_text(encoding="utf-8")
blocks = re.split(r"^-- name: (\S+)\s*$", sql_text, flags=re.M)[1:]
Q, QTEXT = {}, {}
sql_md = ["# SQL results", "", "Every query in [`analysis.sql`](analysis.sql) with its output, "
          "generated by `run_analysis.py`.", ""]
for name, query in zip(blocks[0::2], blocks[1::2]):
    Q[name] = pd.read_sql_query(query, con)
    QTEXT[name] = query.strip()
    title = name[3:].replace("_", " ").capitalize()
    sql_md += [f"## {name[:2]}. {title}", "```sql", query.strip(), "```",
               Q[name].head(20).to_markdown(index=False), ""]
(OUT / "sql_results.md").write_text("\n".join(sql_md), encoding="utf-8")
print(f"Ran {len(Q)} SQL queries")

# =================================================================== 3. NUMBERS
rated = df[df["rate"].notna()]
on, off = rated.loc[rated.online_order == 1, "rate"], rated.loc[rated.online_order == 0, "rate"]
diff = on.mean() - off.mean()
se = np.sqrt(on.var() / len(on) + off.var() / len(off))
ci = (diff - 1.96 * se, diff + 1.96 * se)
band = rated.groupby(["cost_band", "online_order"])["rate"].mean().unstack().reindex(BAND_ORDER)
band.columns = ["offline", "online"]
band = band.dropna()
band["diff"] = band["online"] - band["offline"]
by_cost = rated.groupby("cost_band")["rate"].agg(["count", "mean"]).reindex(BAND_ORDER).dropna()
rho = rated["approx_cost"].corr(rated["rate"], method="spearman")
tb = rated.groupby("book_table")["rate"].mean()
aff = (rated[(rated.approx_cost <= 600) & (rated.area != "Unknown")].groupby("area")["rate"]
       .agg(["count", "mean"]).query("count >= 30").sort_values("mean", ascending=False))
top_areas = (rated[rated.area != "Unknown"].groupby("area")["rate"].agg(["count", "mean"])
             .query("count >= 50").sort_values("mean", ascending=False))
top_cuis = Q["07_top_cuisines_by_count"]
kpi = {"restaurants": len(df), "rated": len(rated), "avg_rating": rated["rate"].mean(),
       "avg_cost": df["approx_cost"].mean(), "pct_online": 100 * df["online_order"].mean()}

# =================================================================== 4. CHARTS
BLUE, ORANGE, INK, GREY, LINE = "#257de0", "#f47230", "#191919", "#666666", "#e5e5e5"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#cccccc", "xtick.color": GREY, "ytick.color": GREY,
                     "axes.titlesize": 11.5, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "axes.titlecolor": INK})
lo_y = max(0, min(band[["online", "offline"]].min().min(), by_cost["mean"].min()) - 0.4)
hi_y = max(band[["online", "offline"]].max().max(), by_cost["mean"].max()) + 0.25


def online_chart(ax):
    x = np.arange(len(band))
    ax.bar(x - 0.2, band["online"], 0.38, color=BLUE, label="Online order")
    ax.bar(x + 0.2, band["offline"], 0.38, color=ORANGE, label="No online order")
    ax.set_xticks(x, band.index)
    ax.set_ylim(lo_y, hi_y)
    ax.set_xlabel("Cost for two (₹)")
    ax.legend(frameon=False, loc="upper left", ncol=2)
    ax.set_title("Average rating: online ordering vs not, by price")


def cost_chart(ax):
    ax.bar(by_cost.index, by_cost["mean"], color=BLUE, width=0.6)
    for i, v in enumerate(by_cost["mean"]):
        ax.text(i, v + 0.02, f"{v:.2f}", ha="center", color=INK)
    ax.set_ylim(lo_y, hi_y)
    ax.set_xlabel("Cost for two (₹)")
    ax.set_title("Average rating by cost for two")


def areas_chart(ax, n=10):
    t = top_areas.head(n).iloc[::-1]
    ax.barh(t.index, t["mean"], color=BLUE, height=0.6)
    for y, v in enumerate(t["mean"]):
        ax.text(v + 0.01, y, f"{v:.2f}", va="center", color=INK, fontsize=9)
    ax.set_xlim(max(0, t["mean"].min() - 0.3), t["mean"].max() + 0.15)
    ax.set_title(f"Top {n} areas by average rating (50+ rated places)")


def cuisine_chart(ax, n=10):
    t = top_cuis.head(n).iloc[::-1]
    ax.barh(t["cuisine"], t["restaurants"], color=BLUE, height=0.6)
    for y, (v, r) in enumerate(zip(t["restaurants"], t["avg_rating"])):
        ax.text(v * 1.01, y, f"{v:,}  |  {r:.2f}★", va="center", color=INK, fontsize=9)
    ax.set_xlim(0, t["restaurants"].max() * 1.3)
    ax.set_title(f"Top {n} cuisines by number of restaurants (label: count | rating)")


for fname, fn, size in [("online_vs_rating.png", online_chart, (8, 3.6)),
                        ("rating_by_cost.png", cost_chart, (7, 3.4)),
                        ("top_areas.png", areas_chart, (7.5, 4))]:
    fig, ax = plt.subplots(figsize=size)
    fn(ax)
    fig.tight_layout()
    fig.savefig(OUT / fname, dpi=150)
    plt.close(fig)

fig = plt.figure(figsize=(16, 10), facecolor="white")
gs = fig.add_gridspec(3, 4, height_ratios=[0.55, 1.7, 1.7], hspace=0.55, wspace=0.45,
                      left=0.125, right=0.98, top=0.9, bottom=0.07)
fig.text(0.125, 0.955, "Zomato Bangalore Restaurants", fontsize=19, weight="bold", color=INK)
fig.text(0.125, 0.925, f"{kpi['restaurants']:,} unique restaurants after cleaning "
         f"({rows_before:,} raw listings) · {kpi['rated']:,} rated", fontsize=11, color=GREY)
for i, (label, value) in enumerate([("Average Rating", f"{kpi['avg_rating']:.2f} / 5"),
                                    ("Average Cost for Two", f"₹{kpi['avg_cost']:,.0f}"),
                                    ("% Online Order", f"{kpi['pct_online']:.1f}%"),
                                    ("Restaurants", f"{kpi['restaurants']:,}")]):
    ax = fig.add_subplot(gs[0, i]); ax.set_axis_off()
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, color="#f4f7fb", zorder=0))
    ax.text(0.06, 0.68, label, transform=ax.transAxes, color=GREY, fontsize=11)
    ax.text(0.06, 0.18, value, transform=ax.transAxes, color=INK, fontsize=24, weight="bold")
online_chart(fig.add_subplot(gs[1, :2]))
cost_chart(fig.add_subplot(gs[1, 2:]))
areas_chart(fig.add_subplot(gs[2, :2]))
cuisine_chart(fig.add_subplot(gs[2, 2:]))
fig.savefig(OUT / "dashboard.png", dpi=110)
plt.close(fig)
print("Charts and dashboard saved")

# =================================================================== 5. REPORTS
summary = pd.DataFrame({
    "": ["Rows", "Columns", "Null cells", "`rate` type", "`approx_cost` type"],
    "Before": [f"{rows_before:,}", raw_full_cols, f"{nulls_before:,}",
               'text ("4.1/5", "NEW", "-")', 'text ("1,200")'],
    "After": [f"{len(df):,}", df.shape[1], f"{nulls_after:,} (blank ratings only, on purpose)"
              if nulls_after == int(df['rate'].isna().sum()) else f"{nulls_after:,}",
              "number (float)", "number (int)"],
})
(OUT / "cleaning_report.md").write_text("\n".join([
    "# Cleaning report: before and after", "",
    summary.to_markdown(index=False), "", "## Steps", *[f"{i}. {s}" for i, s in enumerate(steps, 1)], "",
    "## Before: raw file (long review/menu text columns not loaded)", before.to_markdown(), "",
    "## After: zomato_clean.csv", after.to_markdown(), ""]), encoding="utf-8")

# ---- sentences that follow whatever the data says
significant = not (ci[0] <= 0 <= ci[1])
online_head = (f"Restaurants that take online orders rate {'higher' if diff > 0 else 'lower'}"
               if significant else "Online ordering makes almost no difference to rating")
counts = rated.groupby(["cost_band", "online_order"]).size().unstack().reindex(band.index)
share = (100 * df.groupby("cost_band")["online_order"].mean()).reindex(BAND_ORDER).dropna()
agree = band[np.sign(band["diff"]) == np.sign(diff)]
band_txt = ", ".join(f"{b}: {d:+.2f}" for b, d in band["diff"].items())
online_note = f"Within price bands, {len(agree)} of {len(band)} show the same direction ({band_txt})."
for b in band.index.difference(agree.index):
    n_on = int(counts.loc[b, 1]) if 1 in counts.columns else 0
    if n_on < 30:
        online_note += f" The exception, {b}, rests on only {n_on} rated restaurants that take online orders."
wavg = float((band["diff"] * counts.sum(axis=1)).sum() / counts.sum(axis=1).sum())
if abs(wavg) > abs(diff) + 0.02:
    top_band = share.index[-1]
    online_note += (f" The gap inside price bands (about {wavg:+.2f}) is larger than the overall gap, because the "
                    f"most expensive, highest-rated restaurants rarely take online orders "
                    f"({share.iloc[-1]:.0f}% in the {top_band} band vs {share.max():.0f}% in {share.idxmax()}).")
strength = "weak" if abs(rho) < 0.3 else "moderate" if abs(rho) < 0.5 else "strong"
price_head = ("Price barely predicts rating" if abs(rho) < 0.1 else
              f"{'Pricier' if rho > 0 else 'Cheaper'} restaurants rate higher")
cost_first, cost_last = by_cost.iloc[0], by_cost.iloc[-1]
aff3 = aff.head(3)
aff_txt = ", ".join(f"**{a}** ({r['mean']:.2f}, {int(r['count'])} places)" for a, r in aff3.iterrows())
top_area = top_areas.index[0]
best_cuisine = Q["08_top_cuisines_by_rating"].iloc[0]

DAX = """// Power BI measures (tables: restaurants, restaurant_cuisines)
Restaurants = DISTINCTCOUNT ( restaurants[restaurant_id] )
Average Rating = AVERAGE ( restaurants[rate] )            // blanks (unrated) are skipped
Average Cost for Two = AVERAGE ( restaurants[approx_cost] )
% Online Order = DIVIDE ( SUM ( restaurants[online_order] ), [Restaurants] )
% Rated 4+ =
DIVIDE (
    CALCULATE ( [Restaurants], restaurants[rate] >= 4 ),
    CALCULATE ( [Restaurants], NOT ISBLANK ( restaurants[rate] ) )
)
// Calculated column for readable labels
Online Order = IF ( restaurants[online_order] = 1, "Online", "Offline" )
"""
(OUT / "DAX_measures.dax").write_text(DAX, encoding="utf-8")

readme = f"""# Zomato Bangalore Restaurant Analysis

**Python (pandas) · SQL · Data cleaning · Power BI (DAX)**

> **Question:** What separates highly rated restaurants in Bangalore? Do online ordering, price and location matter?

![Dashboard](dashboard.png)

---

## Key findings

### 1. {online_head}
| | Rated restaurants | Average rating | Rated 4.0+ |
|---|---|---|---|
| Online order | {len(on):,} | **{on.mean():.2f}** | {100*(on >= 4).mean():.1f}% |
| No online order | {len(off):,} | **{off.mean():.2f}** | {100*(off >= 4).mean():.1f}% |

Difference: **{diff:+.2f} stars** (95% CI {ci[0]:+.2f} to {ci[1]:+.2f}). {online_note}

![Online ordering vs rating](online_vs_rating.png)

### 2. {price_head}
Average rating goes from **{cost_first['mean']:.2f}** for places under ₹300 for two to **{cost_last['mean']:.2f}** \
for places over ₹2,000. The overall correlation is {strength} (Spearman ρ = **{rho:.2f}**): price tells you \
something, but plenty of cheap places rate well. Restaurants with table booking average \
**{tb.get(1, np.nan):.2f}** vs **{tb.get(0, np.nan):.2f}** without, largely because table booking marks upscale dining.

![Rating by cost](rating_by_cost.png)

### 3. Where to eat well on a budget
For ₹600 or less for two (areas with at least 30 rated places), the best-rated areas are {aff_txt}. \
Across all price levels, **{top_area}** has the highest average rating ({top_areas.iloc[0]['mean']:.2f}). \
The best-rated cuisine with 100+ rated restaurants is **{best_cuisine['cuisine']}** ({best_cuisine['avg_rating']:.2f}).

![Top areas](top_areas.png)

| KPI | Value |
|---|---|
| Unique restaurants (after cleaning) | {kpi['restaurants']:,} |
| Rated restaurants | {kpi['rated']:,} |
| Average rating | {kpi['avg_rating']:.2f} / 5 |
| Average cost for two | ₹{kpi['avg_cost']:,.0f} |
| % taking online orders | {kpi['pct_online']:.1f}% |

---

## Data cleaning: before and after
The raw Kaggle file has **{rows_before:,} rows**, but each restaurant appears several times (once per listing type and neighbourhood), and the key numeric columns are stored as text.

{summary.to_markdown(index=False)}

**Steps** (full detail with nulls and data types per column: [`cleaning_report.md`](cleaning_report.md)):
""" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)) + f"""

---

## Method
1. **pandas**: cleaning as above → [`zomato_clean.csv`](zomato_clean.csv) and [`restaurant_cuisines.csv`](restaurant_cuisines.csv).
2. **SQL (SQLite)**: {len(Q)} queries in [`analysis.sql`](analysis.sql): average rating by area; cost band vs rating; online order vs rating, overall and **within each price band** (to separate the online effect from price); table booking; top cuisines by count and by rating (`JOIN`); best-rated affordable areas (CTE + `RANK()`); restaurant types. All outputs: [`sql_results.md`](sql_results.md).
3. **Dashboard**: KPI cards (Average Rating, Average Cost for Two, % Online Order) and four views. The Power BI measures are in [`DAX_measures.dax`](DAX_measures.dax), built for area and cuisine slicers.

### SQL example: does the online-order effect hold within each price band?
```sql
{QTEXT['05_online_order_within_cost_band']}
```

## Data
[Zomato Bangalore Restaurants (Kaggle)](https://www.kaggle.com/datasets/himanshupoddar/zomato-bangalore-restaurants), scraped from Zomato. The raw file (~550 MB) is not in this repo; download it and run the script to reproduce everything.

## Reproduce
```bash
pip install -r requirements.txt
# put zomato.csv (or the Kaggle zip) next to run_analysis.py
python run_analysis.py
```

## Files
| File | Purpose |
|---|---|
| `run_analysis.py` | Whole pipeline: clean → SQL → charts → this README |
| `analysis.sql` | All SQL queries |
| `sql_results.md` | Every query with its output |
| `cleaning_report.md` | Before/after: rows, nulls, data types |
| `zomato_clean.csv`, `restaurant_cuisines.csv` | Cleaned data |
| `dashboard.png` + 3 charts | Visuals |
| `DAX_measures.dax` | Power BI measures |
"""
(OUT / "README.md").write_text(readme, encoding="utf-8")

# copy the project files so upload/ is complete on its own
for f in ["run_analysis.py", "analysis.sql", "requirements.txt"]:
    shutil.copy(HERE / f, OUT / f)
(OUT / ".gitignore").write_text("zomato.csv\n*.zip\nupload/\n__pycache__/\n.DS_Store\n", encoding="utf-8")

print(f"\nDone. Upload everything inside: {OUT}")
for f in sorted(OUT.iterdir()):
    print(f"  {f.name:<28} {f.stat().st_size/1024:>8,.0f} KB")
