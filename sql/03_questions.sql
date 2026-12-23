-- name: Q1 Delivered orders after cleaning, all 16 weeks
SELECT count(*) AS delivered_orders FROM orders;

-- name: Q2 Net GMV by city since launch
SELECT rank() OVER (ORDER BY sum(gmv - refund_gmv) DESC) AS rank, city, round(sum(gmv - refund_gmv), 2) AS net_gmv
FROM orders WHERE since_launch GROUP BY city ORDER BY rank;

-- name: Q3 Night share of orders since launch
SELECT round(100.0 * avg(is_night::INT), 2) AS night_share_pct FROM orders WHERE since_launch;

-- name: Q4 Average order value since launch
SELECT if(is_night,'night','day') AS period, round(avg(gmv), 2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- name: Q5 On-time % since launch
SELECT if(is_night,'night','day') AS period, round(100.0 * avg((delivered_minutes <= promised_minutes)::INT), 2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- name: Q6 Contribution margin per order since launch
SELECT if(is_night,'night','day') AS period,
  round((sum(variable_margin) - if(is_night, (SELECT sum(store_cost) FROM store_nights), 0)) / count(*), 2) AS margin_per_order
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY 1 DESC;

-- name: Q7 Night margin per order by city, most negative first
SELECT o.city, round((sum(o.variable_margin) - any_value(s.cost)) / count(*), 2) AS night_margin_per_order
FROM order_margin o JOIN (SELECT city, sum(store_cost) AS cost FROM store_nights GROUP BY city) s USING (city)
WHERE since_launch AND is_night GROUP BY o.city ORDER BY 2;

-- name: Q8 Night repeat rate
SELECT count(*) AS night_customers, round(100.0 * avg((n >= 2)::INT), 2) AS repeat_pct
FROM (SELECT customer_id, count(*) AS n FROM orders WHERE since_launch AND is_night GROUP BY 1);

-- name: Q9 Refund rate since launch
SELECT if(is_night,'night','day') AS period, round(100.0 * sum(refund_gmv) / sum(gmv), 2) AS refund_rate_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- name: Q10 Duplicate order rows removed
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows FROM raw_orders;

-- name: Q11 Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- name: Q12 Night orders per assigned user since launch
WITH a AS (
  SELECT e.experiment_group AS g, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders
  FROM experiment e LEFT JOIN orders o ON o.customer_id = e.customer_id AND o.since_launch AND o.is_night GROUP BY 1)
SELECT g AS experiment_group, users, night_orders, round(night_orders / users, 4) AS orders_per_user,
  round(100.0 * ((night_orders / users) / (SELECT night_orders / users FROM a WHERE g = 'control') - 1), 2) AS lift_vs_control_pct
FROM a ORDER BY 1;
