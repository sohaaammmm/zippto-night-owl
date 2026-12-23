"""Data-quality log: every issue, rows affected, fix, running row count."""
import duckdb
import pandas as pd

con = duckdb.connect("data/processed/zippto.duckdb", read_only=True)
q = lambda s: con.sql(s).fetchall()[0][0]
raw = q("SELECT count(*) FROM raw_orders")
dup = raw - q("SELECT count(*) FROM deduped")
test = q("SELECT count(*) FROM deduped WHERE is_test")
ref = q("SELECT count(*) FROM refunds")
can = q("SELECT count(*) FROM deduped WHERE status='CANCELLED' AND NOT is_test")
city = q("SELECT count(*) FROM raw_orders WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')")
utc = q("SELECT count(*) FROM raw_orders WHERE created_at LIKE '%Z'")
testraw = q("SELECT count(*) FROM raw_orders WHERE is_test='True'")
n = raw; rows = []
def step(issue, affected, fix, removed=0):
    global n
    rows.append((issue, affected, fix, n, n - removed)); n -= removed
step("City spellings (13 raw values)", city, "Trim, lowercase, map to 4 names; checked against the store's city")
step("UTC timestamps (legacy_pos, 'Z' suffix)", utc, "Add 5h30m to get IST")
step("Duplicate orders", dup, "Keep one row per order_id; copies differ in spelling and time format", dup)
step(f"Test orders ({testraw} raw rows incl. copies)", test, "Drop is_test = True (customer C_TEST_QA, GMV ₹1)", test)
step("Refund rows (negative GMV, id ends '-R')", ref, "Move to a column on the parent order", ref)
step("Cancelled orders", can, "Drop: never delivered", can)
assert n == q("SELECT count(*) FROM orders")
# Integrity checks that should be zero
assert q("SELECT count(*) FROM orders WHERE city IS NULL OR experiment_group IS NULL") == 0
assert q("SELECT count(*) FROM orders o JOIN stores s USING(store_id) WHERE o.city <> s.city") == 0
assert q("SELECT count(*) FROM refunds r LEFT JOIN orders o USING(order_id) WHERE o.order_id IS NULL") == 0
assert q("SELECT count(*) FROM orders WHERE is_night AND NOT since_launch") == 0
df = pd.DataFrame(rows, columns=["issue", "rows_affected", "fix", "rows_before", "rows_after"])
df.to_csv("outputs/data_quality.csv", index=False); print(df.to_string())
