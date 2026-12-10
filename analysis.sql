-- =====================================================================
-- Zomato Bangalore analysis (SQLite)
-- Tables: restaurants, restaurant_cuisines (built by run_analysis.py)
-- Run all: python run_analysis.py
-- Ratings use only rated restaurants (rate IS NOT NULL).
-- =====================================================================


-- name: 01_overview
SELECT
    COUNT(*)                                     AS restaurants,
    SUM(rate IS NOT NULL)                        AS rated_restaurants,
    ROUND(AVG(rate), 2)                          AS avg_rating,
    ROUND(AVG(approx_cost), 0)                   AS avg_cost_for_two,
    ROUND(100.0 * AVG(online_order), 1)          AS pct_online_order,
    ROUND(100.0 * AVG(book_table), 1)            AS pct_table_booking,
    COUNT(DISTINCT area)                         AS areas
FROM restaurants;


-- name: 02_rating_by_area
-- Average rating by area (areas with at least 50 rated restaurants)
SELECT
    area,
    COUNT(*)                     AS rated_restaurants,
    ROUND(AVG(rate), 2)          AS avg_rating,
    ROUND(AVG(approx_cost), 0)   AS avg_cost_for_two
FROM restaurants
WHERE rate IS NOT NULL AND area <> 'Unknown'
GROUP BY area
HAVING COUNT(*) >= 50
ORDER BY avg_rating DESC;


-- name: 03_cost_vs_rating
-- Does a higher price mean a higher rating?
SELECT
    cost_band,
    COUNT(*)                                       AS rated_restaurants,
    ROUND(AVG(rate), 2)                            AS avg_rating,
    ROUND(100.0 * AVG(CASE WHEN rate >= 4.0 THEN 1.0 ELSE 0 END), 1) AS pct_rated_4_plus
FROM restaurants
WHERE rate IS NOT NULL
GROUP BY cost_band
ORDER BY MIN(approx_cost);


-- name: 04_online_order_vs_rating
-- Do restaurants that take online orders rate higher?
SELECT
    CASE online_order WHEN 1 THEN 'Online order' ELSE 'No online order' END AS online_order,
    COUNT(*)                                       AS rated_restaurants,
    ROUND(AVG(rate), 2)                            AS avg_rating,
    ROUND(AVG(votes), 0)                           AS avg_votes,
    ROUND(AVG(approx_cost), 0)                     AS avg_cost_for_two,
    ROUND(100.0 * AVG(CASE WHEN rate >= 4.0 THEN 1.0 ELSE 0 END), 1) AS pct_rated_4_plus
FROM restaurants
WHERE rate IS NOT NULL
GROUP BY online_order;


-- name: 05_online_order_within_cost_band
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


-- name: 06_table_booking_vs_rating
SELECT
    CASE book_table WHEN 1 THEN 'Table booking' ELSE 'No table booking' END AS book_table,
    COUNT(*)                     AS rated_restaurants,
    ROUND(AVG(rate), 2)          AS avg_rating,
    ROUND(AVG(approx_cost), 0)   AS avg_cost_for_two
FROM restaurants
WHERE rate IS NOT NULL
GROUP BY book_table;


-- name: 07_top_cuisines_by_count
SELECT
    rc.cuisine,
    COUNT(*)                     AS restaurants,
    ROUND(AVG(r.rate), 2)        AS avg_rating,
    ROUND(AVG(r.approx_cost), 0) AS avg_cost_for_two
FROM restaurant_cuisines AS rc
JOIN restaurants AS r ON r.restaurant_id = rc.restaurant_id
GROUP BY rc.cuisine
ORDER BY restaurants DESC
LIMIT 15;


-- name: 08_top_cuisines_by_rating
-- Best-rated cuisines with at least 100 rated restaurants
SELECT
    rc.cuisine,
    COUNT(*)                     AS rated_restaurants,
    ROUND(AVG(r.rate), 2)        AS avg_rating,
    ROUND(AVG(r.approx_cost), 0) AS avg_cost_for_two
FROM restaurant_cuisines AS rc
JOIN restaurants AS r ON r.restaurant_id = rc.restaurant_id
WHERE r.rate IS NOT NULL
GROUP BY rc.cuisine
HAVING COUNT(*) >= 100
ORDER BY avg_rating DESC
LIMIT 15;


-- name: 09_best_affordable_areas
-- Best-rated areas for restaurants costing 600 or less for two (min 30 rated places)
WITH affordable AS (
    SELECT * FROM restaurants
    WHERE approx_cost <= 600 AND rate IS NOT NULL AND area <> 'Unknown'
)
SELECT
    area,
    COUNT(*)                     AS affordable_rated,
    ROUND(AVG(rate), 2)          AS avg_rating,
    ROUND(AVG(approx_cost), 0)   AS avg_cost_for_two,
    RANK() OVER (ORDER BY AVG(rate) DESC) AS rank
FROM affordable
GROUP BY area
HAVING COUNT(*) >= 30
ORDER BY avg_rating DESC
LIMIT 10;


-- name: 10_rest_type_rating
-- Restaurant types with at least 100 rated places
SELECT
    rest_type,
    COUNT(*)                     AS rated_restaurants,
    ROUND(AVG(rate), 2)          AS avg_rating,
    ROUND(AVG(approx_cost), 0)   AS avg_cost_for_two
FROM restaurants
WHERE rate IS NOT NULL
GROUP BY rest_type
HAVING COUNT(*) >= 100
ORDER BY avg_rating DESC;
