-- 02_margin.sql : contribution margin.
-- net revenue = 22% x (GMV - discount) + delivery fee   (definition in cost_sheet.json)
-- margin      = net revenue - rider - packaging - night store cost
-- Refunds are NOT in this definition; margin_after_refunds is a sensitivity.

-- Every night-enabled store x every night since launch, including nights with no orders.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, n.night_date, c.night_store_cost_per_store_per_night_inr AS store_cost,
       count(o.order_id) AS orders
FROM stores s
CROSS JOIN (SELECT CAST(range AS DATE) AS night_date FROM range(DATE '2026-09-28', DATE '2026-11-23', INTERVAL 1 DAY)) n
CROSS JOIN costs c
LEFT JOIN orders o ON o.store_id = s.store_id AND o.order_date = n.night_date AND o.is_night
WHERE s.night_enabled
GROUP BY ALL;

CREATE OR REPLACE TABLE order_margin AS
SELECT o.*,
  CASE WHEN hr < 4 THEN '1. Night 00-04' WHEN hr < 12 THEN '2. Morning 06-12'
       WHEN hr < 17 THEN '3. Afternoon 12-17' WHEN hr < 22 THEN '4. Evening 17-22'
       ELSE '5. Late 22-24' END AS hour_band,
  c.gross_margin_on_goods * (gmv - discount) + delivery_fee AS net_revenue,
  rc.rider_cost_per_order AS rider_cost,
  c.packaging_cost_per_order AS packaging_cost,
  coalesce(sn.store_cost / sn.orders, 0) AS store_cost,
  c.gross_margin_on_goods * (gmv - discount) + delivery_fee
    - rc.rider_cost_per_order - c.packaging_cost_per_order AS variable_margin,
  c.gross_margin_on_goods * refund_gmv AS refund_margin_lost
FROM orders o CROSS JOIN costs c
JOIN rider_cost rc ON rc.hour = o.hr
LEFT JOIN store_nights sn ON o.is_night AND o.since_launch AND sn.store_id = o.store_id AND sn.night_date = o.order_date;
ALTER TABLE order_margin ADD COLUMN margin DOUBLE;
UPDATE order_margin SET margin = variable_margin - store_cost;
