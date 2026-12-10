# Cleaning report: before and after

|                    | Before                     | After                                  |
|:-------------------|:---------------------------|:---------------------------------------|
| Rows               | 51,717                     | 12,499                                 |
| Columns            | 17                         | 17                                     |
| Null cells         | 37,700                     | 3,019 (blank ratings only, on purpose) |
| `rate` type        | text ("4.1/5", "NEW", "-") | number (float)                         |
| `approx_cost` type | text ("1,200")             | number (int)                           |

## Steps
1. Dropped columns not needed for the analysis: url, phone, dish_liked, reviews_list, menu_item
2. `rate`: "4.1/5" → 4.1 (number). 2,208 "NEW" and 69 "-" values set to blank, not 0, so they don't drag averages down. Added an `is_new` flag.
3. `approx_cost`: removed thousands commas ("1,200" → 1200) and converted to a number
4. `online_order`, `book_table`: Yes/No → 1/0
5. Dropped 39,218 duplicate name + address rows. The same restaurant is listed once per listing type and neighbourhood; the row with the most votes was kept.
6. Missing values: 24 cuisines → 'Unknown'; 90 costs → median of the same area and restaurant type (flagged in `cost_imputed`); 11 areas → 'Unknown'; ratings left blank on purpose
7. Added `restaurant_id`, `primary_cuisine` and `cost_band`, plus a `restaurant_cuisines` table (28,833 rows, 107 cuisines) so each cuisine is counted, not just the first one listed

## Before: raw file (long review/menu text columns not loaded)
|                             | dtype   |   nulls |   null_% |
|:----------------------------|:--------|--------:|---------:|
| url                         | str     |       0 |      0   |
| address                     | str     |       0 |      0   |
| name                        | str     |       0 |      0   |
| online_order                | str     |       0 |      0   |
| book_table                  | str     |       0 |      0   |
| rate                        | str     |    7775 |     15   |
| votes                       | str     |       0 |      0   |
| phone                       | str     |    1208 |      2.3 |
| location                    | str     |      21 |      0   |
| rest_type                   | str     |     227 |      0.4 |
| dish_liked                  | str     |   28078 |     54.3 |
| cuisines                    | str     |      45 |      0.1 |
| approx_cost(for two people) | str     |     346 |      0.7 |
| listed_in(type)             | str     |       0 |      0   |
| listed_in(city)             | str     |       0 |      0   |

## After: zomato_clean.csv
|                 | dtype   |   nulls |   null_% |
|:----------------|:--------|--------:|---------:|
| restaurant_id   | int64   |       0 |      0   |
| address         | string  |       0 |      0   |
| name            | string  |       0 |      0   |
| online_order    | Int64   |       0 |      0   |
| book_table      | Int64   |       0 |      0   |
| rate            | Float64 |    3019 |     24.2 |
| votes           | int64   |       0 |      0   |
| area            | string  |       0 |      0   |
| rest_type       | string  |       0 |      0   |
| cuisines        | string  |       0 |      0   |
| approx_cost     | int64   |       0 |      0   |
| listed_in_type  | string  |       0 |      0   |
| listed_in_city  | string  |       0 |      0   |
| is_new          | int64   |       0 |      0   |
| cost_imputed    | int64   |       0 |      0   |
| primary_cuisine | object  |       0 |      0   |
| cost_band       | string  |       0 |      0   |
