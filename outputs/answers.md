# Answer table

## Q1 Delivered orders after cleaning, all 16 weeks

| delivered_orders |
|---|
| 316981 |

```sql
SELECT count(*) AS delivered_orders FROM orders;
```

## Q2 Net GMV by city since launch

| rank | city | net_gmv |
|---|---|---|
| 1 | Bengaluru | 32123771.74 |
| 2 | Mumbai | 29164027.49 |
| 3 | Gurugram | 17017372.66 |
| 4 | Hyderabad | 16815852.52 |

```sql
SELECT rank() OVER (ORDER BY sum(gmv - refund_gmv) DESC) AS rank, city, round(sum(gmv - refund_gmv), 2) AS net_gmv
FROM orders WHERE since_launch GROUP BY city ORDER BY rank;
```

## Q3 Night share of orders since launch

| night_share_pct |
|---|
| 16.89 |

```sql
SELECT round(100.0 * avg(is_night::INT), 2) AS night_share_pct FROM orders WHERE since_launch;
```

## Q4 Average order value since launch

| period | aov |
|---|---|
| night | 475.08 |
| day | 575.3 |

```sql
SELECT if(is_night,'night','day') AS period, round(avg(gmv), 2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5 On-time % since launch

| period | on_time_pct |
|---|---|
| night | 80.31 |
| day | 66.58 |

```sql
SELECT if(is_night,'night','day') AS period, round(100.0 * avg((delivered_minutes <= promised_minutes)::INT), 2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6 Contribution margin per order since launch

| period | margin_per_order |
|---|---|
| night | -21.52 |
| day | 97.17 |

```sql
SELECT if(is_night,'night','day') AS period,
  round((sum(variable_margin) - if(is_night, (SELECT sum(store_cost) FROM store_nights), 0)) / count(*), 2) AS margin_per_order
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY 1 DESC;
```

## Q7 Night margin per order by city, most negative first

| city | night_margin_per_order |
|---|---|
| Hyderabad | -52.14 |
| Gurugram | -50.65 |
| Mumbai | -9.41 |
| Bengaluru | -1.77 |

```sql
SELECT o.city, round((sum(o.variable_margin) - any_value(s.cost)) / count(*), 2) AS night_margin_per_order
FROM order_margin o JOIN (SELECT city, sum(store_cost) AS cost FROM store_nights GROUP BY city) s USING (city)
WHERE since_launch AND is_night GROUP BY o.city ORDER BY 2;
```

## Q8 Night repeat rate

| night_customers | repeat_pct |
|---|---|
| 8968 | 85.72 |

```sql
SELECT count(*) AS night_customers, round(100.0 * avg((n >= 2)::INT), 2) AS repeat_pct
FROM (SELECT customer_id, count(*) AS n FROM orders WHERE since_launch AND is_night GROUP BY 1);
```

## Q9 Refund rate since launch

| period | refund_rate_pct |
|---|---|
| night | 2.72 |
| day | 1.81 |

```sql
SELECT if(is_night,'night','day') AS period, round(100.0 * sum(refund_gmv) / sum(gmv), 2) AS refund_rate_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q10 Duplicate order rows removed

| duplicate_rows |
|---|
| 3702 |

```sql
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows FROM raw_orders;
```

## Q11 Raw rows stamped in UTC

| utc_rows |
|---|
| 102224 |

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12 Night orders per assigned user since launch

| experiment_group | users | night_orders | orders_per_user | lift_vs_control_pct |
|---|---|---|---|---|
| control | 20902 | 13589 | 0.6501 | 0.0 |
| free_delivery | 21098 | 15754 | 0.7467 | 14.85 |

```sql
WITH a AS (
  SELECT e.experiment_group AS g, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders
  FROM experiment e LEFT JOIN orders o ON o.customer_id = e.customer_id AND o.since_launch AND o.is_night GROUP BY 1)
SELECT g AS experiment_group, users, night_orders, round(night_orders / users, 4) AS orders_per_user,
  round(100.0 * ((night_orders / users) / (SELECT night_orders / users FROM a WHERE g = 'control') - 1), 2) AS lift_vs_control_pct
FROM a ORDER BY 1;
```
