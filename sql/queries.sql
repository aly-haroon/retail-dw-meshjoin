-- OLAP queries
-- data in the DW: 2010-12-01 to 2011-12-09
-- "loaded year" = 2011, "latest six months" = Jul-Dec 2011


-- Q1. top 5 products, weekday vs weekend, by month (2011)
WITH yearly AS (
    SELECT t.day_type, f.product_key, SUM(f.revenue) AS year_revenue,
           RANK() OVER (PARTITION BY t.day_type ORDER BY SUM(f.revenue) DESC) AS rnk
    FROM fact_sales f
    JOIN dim_time t ON t.time_key = f.time_key
    WHERE t.year = 2011
    GROUP BY t.day_type, f.product_key
)
SELECT y.day_type, y.rnk AS product_rank, p.product_id, p.product_name,
       t.month, t.month_name,
       ROUND(SUM(f.revenue), 2)      AS month_revenue,
       ROUND(y.year_revenue, 2)      AS year_revenue
FROM yearly y
JOIN fact_sales f  ON f.product_key = y.product_key
JOIN dim_time t    ON t.time_key = f.time_key
                  AND t.year = 2011 AND t.day_type = y.day_type
JOIN dim_product p ON p.product_key = y.product_key
WHERE y.rnk <= 5
GROUP BY y.day_type, y.rnk, p.product_id, p.product_name, t.month, t.month_name, y.year_revenue
ORDER BY y.day_type, y.rnk, t.month;


-- Q2. sales by gender and age group, by city category
SELECT c.gender, c.age_group, c.city_category,
       COUNT(*)                 AS transactions,
       ROUND(SUM(f.revenue), 2) AS total_purchase_amount
FROM fact_sales f
JOIN dim_customer c ON c.customer_key = f.customer_key
GROUP BY c.gender, c.age_group, c.city_category
ORDER BY c.gender, c.age_group, c.city_category;


-- Q3. category sales by occupation
SELECT p.product_category, c.occupation,
       ROUND(SUM(f.revenue), 2) AS total_sales
FROM fact_sales f
JOIN dim_product  p ON p.product_key  = f.product_key
JOIN dim_customer c ON c.customer_key = f.customer_key
GROUP BY p.product_category, c.occupation
ORDER BY p.product_category, total_sales DESC;


-- Q4. sales by gender and age group, per quarter (2011)
SELECT c.gender, c.age_group,
       ROUND(SUM(CASE WHEN t.quarter = 1 THEN f.revenue ELSE 0 END), 2) AS q1_2011,
       ROUND(SUM(CASE WHEN t.quarter = 2 THEN f.revenue ELSE 0 END), 2) AS q2_2011,
       ROUND(SUM(CASE WHEN t.quarter = 3 THEN f.revenue ELSE 0 END), 2) AS q3_2011,
       ROUND(SUM(CASE WHEN t.quarter = 4 THEN f.revenue ELSE 0 END), 2) AS q4_2011,
       ROUND(SUM(f.revenue), 2)                                         AS total_2011
FROM fact_sales f
JOIN dim_customer c ON c.customer_key = f.customer_key
JOIN dim_time     t ON t.time_key     = f.time_key
WHERE t.year = 2011
GROUP BY c.gender, c.age_group
ORDER BY c.gender, c.age_group;


-- Q5. top 5 occupations in each category
SELECT product_category, occupation_rank, occupation, total_sales
FROM (
    SELECT p.product_category, c.occupation,
           ROUND(SUM(f.revenue), 2) AS total_sales,
           RANK() OVER (PARTITION BY p.product_category
                        ORDER BY SUM(f.revenue) DESC) AS occupation_rank
    FROM fact_sales f
    JOIN dim_product  p ON p.product_key  = f.product_key
    JOIN dim_customer c ON c.customer_key = f.customer_key
    GROUP BY p.product_category, c.occupation
) ranked
WHERE occupation_rank <= 5
ORDER BY product_category, occupation_rank;


-- Q6. city category and marital status, last six months
SELECT t.year, t.month, t.month_name, c.city_category, c.marital_status,
       ROUND(SUM(f.revenue), 2) AS purchase_amount
FROM fact_sales f
JOIN dim_customer c ON c.customer_key = f.customer_key
JOIN dim_time     t ON t.time_key     = f.time_key
WHERE t.full_date BETWEEN '2011-07-01' AND '2011-12-09'
GROUP BY t.year, t.month, t.month_name, c.city_category, c.marital_status
ORDER BY t.year, t.month, c.city_category, c.marital_status;


-- Q7. average purchase by stay years and gender
SELECT c.stay_in_current_city_years, c.gender,
       COUNT(*)                 AS transactions,
       ROUND(AVG(f.revenue), 2) AS avg_purchase_amount
FROM fact_sales f
JOIN dim_customer c ON c.customer_key = f.customer_key
GROUP BY c.stay_in_current_city_years, c.gender
ORDER BY c.stay_in_current_city_years, c.gender;


-- Q8. city categories ranked in each category
SELECT p.product_category, c.city_category,
       ROUND(SUM(f.revenue), 2) AS revenue,
       RANK() OVER (PARTITION BY p.product_category
                    ORDER BY SUM(f.revenue) DESC) AS city_rank
FROM fact_sales f
JOIN dim_product  p ON p.product_key  = f.product_key
JOIN dim_customer c ON c.customer_key = f.customer_key
GROUP BY p.product_category, c.city_category
ORDER BY p.product_category, city_rank;


-- Q9. month-over-month growth per category (2011)
SELECT product_category, month, month_name, monthly_sales,
       ROUND((monthly_sales - prev_sales) / prev_sales * 100, 2) AS growth_pct
FROM (
    SELECT p.product_category, t.month, t.month_name,
           ROUND(SUM(f.revenue), 2) AS monthly_sales,
           LAG(SUM(f.revenue)) OVER (PARTITION BY p.product_category
                                     ORDER BY t.month) AS prev_sales
    FROM fact_sales f
    JOIN dim_product p ON p.product_key = f.product_key
    JOIN dim_time    t ON t.time_key    = f.time_key
    WHERE t.year = 2011
    GROUP BY p.product_category, t.month, t.month_name
) m
ORDER BY product_category, month;


-- Q10. weekend vs weekday by age group (2011)
SELECT c.age_group,
       ROUND(SUM(CASE WHEN t.day_type = 'Weekday' THEN f.revenue ELSE 0 END), 2) AS weekday_sales,
       ROUND(SUM(CASE WHEN t.day_type = 'Weekend' THEN f.revenue ELSE 0 END), 2) AS weekend_sales,
       ROUND(SUM(f.revenue), 2)                                                 AS total_sales
FROM fact_sales f
JOIN dim_customer c ON c.customer_key = f.customer_key
JOIN dim_time     t ON t.time_key     = f.time_key
WHERE t.year = 2011
GROUP BY c.age_group
ORDER BY c.age_group;


-- Q11. top 5 products each month, weekday vs weekend (2011)
SELECT month, month_name, day_type, product_rank, product_id, product_name, revenue
FROM (
    SELECT t.month, t.month_name, t.day_type, p.product_id, p.product_name,
           ROUND(SUM(f.revenue), 2) AS revenue,
           RANK() OVER (PARTITION BY t.month, t.day_type
                        ORDER BY SUM(f.revenue) DESC) AS product_rank
    FROM fact_sales f
    JOIN dim_product p ON p.product_key = f.product_key
    JOIN dim_time    t ON t.time_key    = f.time_key
    WHERE t.year = 2011
    GROUP BY t.month, t.month_name, t.day_type, p.product_id, p.product_name
) ranked
WHERE product_rank <= 5
ORDER BY month, day_type, product_rank;


-- Q12. quarterly growth per store (2011)
SELECT store_name, quarter, quarterly_revenue,
       ROUND((quarterly_revenue - prev_revenue) / prev_revenue * 100, 2) AS growth_pct
FROM (
    SELECT s.store_name, t.quarter,
           ROUND(SUM(f.revenue), 2) AS quarterly_revenue,
           LAG(SUM(f.revenue)) OVER (PARTITION BY s.store_name
                                     ORDER BY t.quarter) AS prev_revenue
    FROM fact_sales f
    JOIN dim_store s ON s.store_key = f.store_key
    JOIN dim_time  t ON t.time_key  = f.time_key
    WHERE t.year = 2011
    GROUP BY s.store_name, t.quarter
) q
ORDER BY store_name, quarter;


-- Q13. supplier share in each store, by product
SELECT s.store_name, sp.supplier_id, sp.supplier_name, p.product_name,
       ROUND(SUM(f.revenue), 2) AS product_revenue,
       ROUND(SUM(SUM(f.revenue)) OVER (PARTITION BY s.store_name, sp.supplier_id), 2)
                                AS supplier_revenue_in_store,
       ROUND(SUM(SUM(f.revenue)) OVER (PARTITION BY s.store_name, sp.supplier_id)
             / SUM(SUM(f.revenue)) OVER (PARTITION BY s.store_name) * 100, 2)
                                AS supplier_share_of_store_pct,
       ROUND(SUM(f.revenue)
             / SUM(SUM(f.revenue)) OVER (PARTITION BY s.store_name) * 100, 4)
                                AS product_share_of_store_pct
FROM fact_sales f
JOIN dim_store    s  ON s.store_key     = f.store_key
JOIN dim_supplier sp ON sp.supplier_key = f.supplier_key
JOIN dim_product  p  ON p.product_key   = f.product_key
GROUP BY s.store_name, sp.supplier_id, sp.supplier_name, p.product_name
ORDER BY s.store_name, sp.supplier_id, p.product_name;


-- Q14. product sales by season
SELECT p.product_id, p.product_name,
       ROUND(SUM(CASE WHEN t.season = 'Spring' THEN f.revenue ELSE 0 END), 2) AS spring_sales,
       ROUND(SUM(CASE WHEN t.season = 'Summer' THEN f.revenue ELSE 0 END), 2) AS summer_sales,
       ROUND(SUM(CASE WHEN t.season = 'Fall'   THEN f.revenue ELSE 0 END), 2) AS fall_sales,
       ROUND(SUM(CASE WHEN t.season = 'Winter' THEN f.revenue ELSE 0 END), 2) AS winter_sales,
       ROUND(SUM(f.revenue), 2)                                               AS total_sales
FROM fact_sales f
JOIN dim_product p ON p.product_key = f.product_key
JOIN dim_time    t ON t.time_key    = f.time_key
GROUP BY p.product_id, p.product_name
ORDER BY total_sales DESC;


-- Q15. monthly volatility per store and supplier
SELECT store_name, supplier_name, year, month, monthly_revenue,
       ROUND((monthly_revenue - prev_revenue) / prev_revenue * 100, 2) AS volatility_pct
FROM (
    SELECT s.store_name, sp.supplier_name, t.year, t.month,
           ROUND(SUM(f.revenue), 2) AS monthly_revenue,
           LAG(SUM(f.revenue)) OVER (PARTITION BY s.store_name, sp.supplier_name
                                     ORDER BY t.year, t.month) AS prev_revenue
    FROM fact_sales f
    JOIN dim_store    s  ON s.store_key     = f.store_key
    JOIN dim_supplier sp ON sp.supplier_key = f.supplier_key
    JOIN dim_time     t  ON t.time_key      = f.time_key
    GROUP BY s.store_name, sp.supplier_name, t.year, t.month
) v
ORDER BY store_name, supplier_name, year, month;


-- Q16. top 5 product pairs in the same cart
SELECT pa.product_id AS product_a_id, pa.product_name AS product_a,
       pb.product_id AS product_b_id, pb.product_name AS product_b,
       pairs.carts_together
FROM (
    SELECT a.product_key AS key_a, b.product_key AS key_b,
           COUNT(DISTINCT a.transaction_id) AS carts_together
    FROM fact_sales a
    JOIN fact_sales b ON b.transaction_id = a.transaction_id
                     AND b.product_key    > a.product_key
    GROUP BY a.product_key, b.product_key
    ORDER BY carts_together DESC
    LIMIT 5
) pairs
JOIN dim_product pa ON pa.product_key = pairs.key_a
JOIN dim_product pb ON pb.product_key = pairs.key_b
ORDER BY pairs.carts_together DESC;


-- Q17. yearly sales with ROLLUP (store, supplier, product)
SELECT CASE WHEN GROUPING(t.year)          = 1 THEN 'GRAND TOTAL'
            WHEN GROUPING(s.store_name)    = 1 THEN 'YEAR TOTAL'
            WHEN GROUPING(sp.supplier_name)= 1 THEN 'STORE SUBTOTAL'
            WHEN GROUPING(p.product_name)  = 1 THEN 'SUPPLIER SUBTOTAL'
            ELSE 'PRODUCT' END                  AS row_level,
       t.year, s.store_name, sp.supplier_name, p.product_name,
       ROUND(SUM(f.revenue), 2)                 AS revenue
FROM fact_sales f
JOIN dim_time     t  ON t.time_key      = f.time_key
JOIN dim_store    s  ON s.store_key     = f.store_key
JOIN dim_supplier sp ON sp.supplier_key = f.supplier_key
JOIN dim_product  p  ON p.product_key   = f.product_key
GROUP BY t.year, s.store_name, sp.supplier_name, p.product_name WITH ROLLUP
ORDER BY GROUPING(t.year), t.year,
         GROUPING(s.store_name), s.store_name,
         GROUPING(sp.supplier_name), sp.supplier_name,
         GROUPING(p.product_name), p.product_name;


-- Q18. H1 vs H2 vs full year per product (2011)
SELECT p.product_id, p.product_name,
       SUM(CASE WHEN t.half_year = 'H1' THEN f.quantity ELSE 0 END)           AS h1_quantity,
       ROUND(SUM(CASE WHEN t.half_year = 'H1' THEN f.revenue ELSE 0 END), 2)  AS h1_revenue,
       SUM(CASE WHEN t.half_year = 'H2' THEN f.quantity ELSE 0 END)           AS h2_quantity,
       ROUND(SUM(CASE WHEN t.half_year = 'H2' THEN f.revenue ELSE 0 END), 2)  AS h2_revenue,
       SUM(f.quantity)                                                       AS year_quantity,
       ROUND(SUM(f.revenue), 2)                                              AS year_revenue
FROM fact_sales f
JOIN dim_product p ON p.product_key = f.product_key
JOIN dim_time    t ON t.time_key    = f.time_key
WHERE t.year = 2011
GROUP BY p.product_id, p.product_name
ORDER BY year_revenue DESC;


-- Q19. revenue spikes (more than 2x the daily average)
WITH daily AS (
    SELECT f.product_key, t.full_date, SUM(f.revenue) AS day_revenue
    FROM fact_sales f
    JOIN dim_time t ON t.time_key = f.time_key
    GROUP BY f.product_key, t.full_date
),
with_avg AS (
    SELECT product_key, full_date, day_revenue,
           AVG(day_revenue) OVER (PARTITION BY product_key) AS avg_daily_revenue
    FROM daily
)
SELECT p.product_id, p.product_name, w.full_date,
       ROUND(w.day_revenue, 2)                       AS day_revenue,
       ROUND(w.avg_daily_revenue, 2)                 AS avg_daily_revenue,
       ROUND(w.day_revenue / w.avg_daily_revenue, 2) AS times_average
FROM with_avg w
JOIN dim_product p ON p.product_key = w.product_key
WHERE w.day_revenue > 2 * w.avg_daily_revenue
ORDER BY times_average DESC, p.product_id, w.full_date;


-- Q20. view STORE_QUARTERLY_SALES
DROP VIEW IF EXISTS STORE_QUARTERLY_SALES;

CREATE VIEW STORE_QUARTERLY_SALES AS
SELECT s.store_id, s.store_name, t.year, t.quarter,
       ROUND(SUM(f.revenue), 2) AS total_sales
FROM fact_sales f
JOIN dim_store s ON s.store_key = f.store_key
JOIN dim_time  t ON t.time_key  = f.time_key
GROUP BY s.store_id, s.store_name, t.year, t.quarter;

SELECT store_name, year, quarter, total_sales
FROM STORE_QUARTERLY_SALES
ORDER BY store_name, year, quarter;
