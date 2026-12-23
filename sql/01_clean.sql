-- 01_clean.sql : raw CSVs -> one clean row per real order.
-- Order of steps matters: parse time -> drop duplicates -> drop test -> link refunds.

CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/raw/orders.csv', header=true, all_varchar=true);

CREATE OR REPLACE TABLE stores    AS SELECT * FROM read_csv('data/raw/stores.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data/raw/customers.csv', header=true);
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE costs     AS SELECT * FROM read_json('data/raw/cost_sheet.json');

-- 1. Types, IST timestamps, canonical city.
--    legacy_pos rows end in 'Z' (UTC) and need +5:30. app rows are already IST.
CREATE OR REPLACE TABLE typed AS
SELECT
  order_id, customer_id, store_id, rider_id, city AS raw_city,
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai'    THEN 'Mumbai'    WHEN 'bombay'    THEN 'Mumbai'
    WHEN 'gurugram'  THEN 'Gurugram'  WHEN 'gurgaon'   THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd'       THEN 'Hyderabad'
  END AS city,
  source_system, status,
  CASE WHEN created_at LIKE '%Z'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL '330 minutes'
       ELSE CAST(created_at AS TIMESTAMP) END AS created_ist,
  CAST(gmv AS DOUBLE) AS gmv, CAST(discount AS DOUBLE) AS discount,
  CAST(delivery_fee AS DOUBLE) AS delivery_fee, nullif(promo_code,'') AS promo_code,
  CAST(promised_minutes AS INT) AS promised_minutes,
  CAST(nullif(delivered_minutes,'') AS DOUBLE) AS delivered_minutes,
  lower(is_test) = 'true' AS is_test
FROM raw_orders;

-- 2. Duplicates: same order_id. City spelling and timestamp format can differ between
--    copies, so DISTINCT * would miss most of them. Refund ids end in '-R', so they
--    never collide with their parent order.
CREATE OR REPLACE TABLE deduped AS
SELECT * EXCLUDE rn FROM (
  SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY source_system, raw_city) AS rn FROM typed
) WHERE rn = 1;

-- 3. Refunds, keyed back to the parent order.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id, '-R$', '') AS order_id, -gmv AS refund_gmv, created_ist AS refund_ist
FROM deduped WHERE status = 'REFUNDED' AND NOT is_test;

-- 4. Clean delivered orders, each carrying its refund (if any).
CREATE OR REPLACE TABLE orders AS
SELECT d.* EXCLUDE (raw_city, is_test, status),
  hour(d.created_ist) AS hr,
  hour(d.created_ist) < 4 AS is_night,
  d.created_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  CAST(d.created_ist AS DATE) AS order_date,
  date_diff('day', DATE '2026-08-03', CAST(d.created_ist AS DATE)) // 7 + 1 AS week_no,
  coalesce(r.refund_gmv, 0) AS refund_gmv,
  e.experiment_group
FROM deduped d
LEFT JOIN refunds r USING (order_id)
LEFT JOIN experiment e USING (customer_id)
WHERE d.status = 'DELIVERED' AND NOT d.is_test;
