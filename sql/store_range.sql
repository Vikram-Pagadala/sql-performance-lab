-- Half-open date range: avoids ambiguity around the end date.
SELECT p.category, s.region, COUNT(*) AS orders,
       SUM(f.quantity) AS units, SUM(f.revenue_cents) AS revenue_cents
FROM fact_sales AS f
JOIN dim_product AS p ON p.product_id = f.product_id
JOIN dim_store AS s ON s.store_id = f.store_id
WHERE f.store_id = :store_id
  AND f.sale_date >= :start_date AND f.sale_date < :end_date
GROUP BY p.category, s.region
ORDER BY p.category, s.region;
