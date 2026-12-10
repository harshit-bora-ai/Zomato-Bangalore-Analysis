# Zomato Bangalore Restaurant Analysis

**Python (pandas) · SQL · Data cleaning · Power BI (DAX)**

> **Question:** What separates highly rated restaurants in Bangalore? Do online ordering, price and location matter?

![Dashboard](dashboard.png)

---

## Key findings

### 1. Restaurants that take online orders rate higher
| | Rated restaurants | Average rating | Rated 4.0+ |
|---|---|---|---|
| Online order | 5,726 | **3.65** | 23.9% |
| No online order | 3,754 | **3.59** | 21.2% |

Difference: **+0.07 stars** (95% CI +0.05 to +0.09). Within price bands, 4 of 5 show the same direction (Under 300: +0.11, 300-600: +0.13, 601-1000: +0.11, 1001-2000: +0.13, Over 2000: -0.02). The exception, Over 2000, rests on only 4 rated restaurants that take online orders. The gap inside price bands (about +0.12) is larger than the overall gap, because the most expensive, highest-rated restaurants rarely take online orders (4% in the Over 2000 band vs 61% in 601-1000).

![Online ordering vs rating](online_vs_rating.png)

### 2. Pricier restaurants rate higher
Average rating goes from **3.54** for places under ₹300 for two to **4.14** for places over ₹2,000. The overall correlation is weak (Spearman ρ = **0.28**): price tells you something, but plenty of cheap places rate well. Restaurants with table booking average **4.11** vs **3.57** without, largely because table booking marks upscale dining.

![Rating by cost](rating_by_cost.png)

### 3. Where to eat well on a budget
For ₹600 or less for two (areas with at least 30 rated places), the best-rated areas are **Koramangala 5th Block** (3.81, 157 places), **Residency Road** (3.75, 40 places), **Jayanagar** (3.72, 229 places). Across all price levels, **Lavelle Road** has the highest average rating (4.08). The best-rated cuisine with 100+ rated restaurants is **European** (4.18).

![Top areas](top_areas.png)

| KPI | Value |
|---|---|
| Unique restaurants (after cleaning) | 12,499 |
| Rated restaurants | 9,480 |
| Average rating | 3.63 / 5 |
| Average cost for two | ₹488 |
| % taking online orders | 52.0% |

---

## Data cleaning: before and after
The raw Kaggle file has **51,717 rows**, but each restaurant appears several times (once per listing type and neighbourhood), and the key numeric columns are stored as text.

|                    | Before                     | After                                  |
|:-------------------|:---------------------------|:---------------------------------------|
| Rows               | 51,717                     | 12,499                                 |
| Columns            | 17                         | 17                                     |
| Null cells         | 37,700                     | 3,019 (blank ratings only, on purpose) |
| `rate` type        | text ("4.1/5", "NEW", "-") | number (float)                         |
| `approx_cost` type | text ("1,200")             | number (int)                           |

**Steps** (full detail with nulls and data types per column: [`cleaning_report.md`](cleaning_report.md)):
1. Dropped columns not needed for the analysis: url, phone, dish_liked, reviews_list, menu_item
2. `rate`: "4.1/5" → 4.1 (number). 2,208 "NEW" and 69 "-" values set to blank, not 0, so they don't drag averages down. Added an `is_new` flag.
3. `approx_cost`: removed thousands commas ("1,200" → 1200) and converted to a number
4. `online_order`, `book_table`: Yes/No → 1/0
5. Dropped 39,218 duplicate name + address rows. The same restaurant is listed once per listing type and neighbourhood; the row with the most votes was kept.
6. Missing values: 24 cuisines → 'Unknown'; 90 costs → median of the same area and restaurant type (flagged in `cost_imputed`); 11 areas → 'Unknown'; ratings left blank on purpose
7. Added `restaurant_id`, `primary_cuisine` and `cost_band`, plus a `restaurant_cuisines` table (28,833 rows, 107 cuisines) so each cuisine is counted, not just the first one listed

---

## Method
1. **pandas**: cleaning as above → [`zomato_clean.csv`](zomato_clean.csv) and [`restaurant_cuisines.csv`](restaurant_cuisines.csv).
2. **SQL (SQLite)**: 10 queries in [`analysis.sql`](analysis.sql): average rating by area; cost band vs rating; online order vs rating, overall and **within each price band** (to separate the online effect from price); table booking; top cuisines by count and by rating (`JOIN`); best-rated affordable areas (CTE + `RANK()`); restaurant types. All outputs: [`sql_results.md`](sql_results.md).
3. **Dashboard**: KPI cards (Average Rating, Average Cost for Two, % Online Order) and four views. The Power BI measures are in [`DAX_measures.dax`](DAX_measures.dax), built for area and cuisine slicers.

### SQL example: does the online-order effect hold within each price band?
```sql
-- Same comparison inside each price band (is it really online ordering, or price?)
SELECT
    cost_band,
    ROUND(AVG(CASE WHEN online_order = 1 THEN rate END), 2) AS avg_rating_online,
    ROUND(AVG(CASE WHEN online_order = 0 THEN rate END), 2) AS avg_rating_offline,
    ROUND(AVG(CASE WHEN online_order = 1 THEN rate END)
        - AVG(CASE WHEN online_order = 0 THEN rate END), 2) AS difference,
    SUM(online_order = 1) AS n_online,
    SUM(online_order = 0) AS n_offline
FROM restaurants
WHERE rate IS NOT NULL
GROUP BY cost_band
ORDER BY MIN(approx_cost);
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
