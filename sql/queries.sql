-- AeroInsight SQL analysis queries
-- Run against aeroinsight.db. All rankings aggregate airport-level rows.
-- `monthly_traffic` holds the measures; join `airports` when a readable airport
-- name is needed instead of its numeric foreign key.

-- 1. Compare both years' totals for each month and domestic/international group.
SELECT month, traffic_type,
       SUM(passengers_2026) AS passengers_2026,
       SUM(passengers_2025) AS passengers_2025,
       SUM(movements_2026) AS movements_2026,
       SUM(movements_2025) AS movements_2025
FROM monthly_traffic
GROUP BY month, traffic_type
ORDER BY CASE month WHEN 'August' THEN 1 ELSE 2 END, traffic_type;

-- 2. Rank airports by combined August and September 2026 passenger volume.
SELECT a.airport_name,
       SUM(t.passengers_2026) AS passengers_aug_sep_2026
FROM airports a JOIN monthly_traffic t ON t.airport_id = a.airport_id
GROUP BY a.airport_id, a.airport_name
ORDER BY passengers_aug_sep_2026 DESC
LIMIT 10;

-- 3. Rank airports by combined August and September 2026 aircraft movements.
SELECT a.airport_name,
       SUM(t.movements_2026) AS movements_aug_sep_2026
FROM airports a JOIN monthly_traffic t ON t.airport_id = a.airport_id
GROUP BY a.airport_id, a.airport_name
ORDER BY movements_aug_sep_2026 DESC
LIMIT 10;

-- 4. Show the 2026 passenger split between domestic and international traffic.
SELECT month, traffic_type, SUM(passengers_2026) AS passengers_2026
FROM monthly_traffic
GROUP BY month, traffic_type
ORDER BY month, traffic_type;

-- 5. Calculate September's absolute and percentage change from August.
-- NULLIF avoids division by zero if the August total is zero.
WITH monthly AS (
 SELECT month, SUM(passengers_2026) AS passengers
 FROM monthly_traffic GROUP BY month
)
SELECT a.passengers AS august_passengers,
       s.passengers AS september_passengers,
       s.passengers - a.passengers AS absolute_change,
       ROUND(100.0 * (s.passengers - a.passengers) / NULLIF(a.passengers,0), 2) AS change_pct
FROM monthly a CROSS JOIN monthly s
WHERE a.month='August' AND s.month='September';

-- 6. Show source-reported year-on-year percentages with each airport's counts.
SELECT a.airport_name, t.month, t.traffic_type,
       t.passengers_2025, t.passengers_2026, t.passengers_yoy_change_pct,
       t.movements_2025, t.movements_2026, t.movements_yoy_change_pct
FROM monthly_traffic t JOIN airports a ON a.airport_id=t.airport_id
ORDER BY t.month, a.airport_name, t.traffic_type;

-- 7. Compare each airport's summed traffic types, then rank by absolute increase.
-- The conditional MAX expressions pivot the two monthly rows into columns.
WITH airport_month AS (
 SELECT airport_id, month, SUM(passengers_2026) AS passengers
 FROM monthly_traffic GROUP BY airport_id, month
), pivoted AS (
 SELECT airport_id,
        MAX(CASE WHEN month='August' THEN passengers END) AS august_passengers,
        MAX(CASE WHEN month='September' THEN passengers END) AS september_passengers
 FROM airport_month GROUP BY airport_id
)
SELECT a.airport_name, p.august_passengers, p.september_passengers,
       p.september_passengers-p.august_passengers AS change_passengers
FROM pivoted p JOIN airports a ON a.airport_id=p.airport_id
ORDER BY change_passengers DESC LIMIT 10;

-- 8. Calculate each airport's international share across both months.
-- Exclude airports with zero total passengers to avoid an undefined percentage.
SELECT a.airport_name,
       SUM(CASE WHEN t.traffic_type='international' THEN t.passengers_2026 ELSE 0 END) AS international_passengers,
       SUM(t.passengers_2026) AS all_passengers,
       ROUND(100.0 * SUM(CASE WHEN t.traffic_type='international' THEN t.passengers_2026 ELSE 0 END)
             / NULLIF(SUM(t.passengers_2026),0), 2) AS international_share_pct
FROM airports a JOIN monthly_traffic t ON t.airport_id=a.airport_id
GROUP BY a.airport_id, a.airport_name
HAVING all_passengers > 0
ORDER BY international_share_pct DESC;
