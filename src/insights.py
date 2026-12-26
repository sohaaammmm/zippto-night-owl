"""Customer segments, replacement of day orders, unusual days, and the inputs for the simulator."""
import duckdb
import numpy as np
import pandas as pd

con = duckdb.connect("data/processed/zippto.duckdb", read_only=True); q = lambda s: con.sql(s).df()
u = q("""SELECT e.customer_id, c.city, e.experiment_group='free_delivery' AS free,
 count(o.order_id) FILTER (WHERE NOT since_launch) AS pre, count(o.order_id) FILTER (WHERE since_launch AND NOT is_night) AS day_orders,
 count(o.order_id) FILTER (WHERE since_launch AND NOT is_night AND hr >= 17) AS evening_orders, count(o.order_id) FILTER (WHERE since_launch AND is_night) AS night_orders,
 coalesce(sum(variable_margin) FILTER (WHERE since_launch AND is_night), 0) AS night_margin, coalesce(sum(variable_margin) FILTER (WHERE since_launch AND NOT is_night), 0) AS day_margin,
 coalesce(sum(gmv - discount) FILTER (WHERE since_launch AND is_night), 0) AS night_net
FROM experiment e JOIN customers c USING (customer_id) LEFT JOIN order_margin o ON o.customer_id = e.customer_id GROUP BY 1, 2, 3""")


def lift(a, b):
    """Percent lift of a over b, with a delta-method 95% interval."""
    ma, mb, va, vb = a.mean(), b.mean(), a.var() / len(a), b.var() / len(b); s, r = np.sqrt(va / mb**2 + ma**2 * vb / mb**4), ma / mb - 1
    return [100 * r, 100 * (r - 1.96 * s), 100 * (r + 1.96 * s)]


# 1. Segments use only orders from before launch, so free delivery cannot have moved anyone between them.
u["segment"] = pd.cut(u.pre, [-1, 0, 3, 999], labels=["New or inactive", "Occasional", "Regular"]).astype(str)
rows = []
for s in ("New or inactive", "Occasional", "Regular"):
    d = u[u.segment == s]; F, C = d[d.free], d[~d.free]; n, m = lift(F.night_orders, C.night_orders), lift(F.night_margin, C.night_margin)
    rows.append(dict(segment=s, customers=len(d), tried_night_pct=100 * (d.night_orders > 0).mean(), night_orders=d.night_orders.mean(), day_orders=d.day_orders.mean(), orders_lift=n[0], orders_lo=n[1], orders_hi=n[2],
        margin_lift=m[0], margin_lo=m[1], margin_hi=m[2], day_value=d.day_margin.mean(), night_value=d.night_margin.mean()))
seg = pd.DataFrame(rows)

# 2. Did extra night orders replace day orders? Randomised groups, orders per assigned user, 8 weeks.
rows = []
for k in ("night_orders", "day_orders", "evening_orders"):
    a, b = u[u.free][k], u[~u.free][k]; e = 1.96 * np.sqrt(a.var() / len(a) + b.var() / len(b)); d = a.mean() - b.mean()
    rows.append(dict(measure=k, free=a.mean(), control=b.mean(), diff=d, lo=d - e, hi=d + e))
rep = pd.DataFrame(rows)

# 3. Repeat rate by group: of night customers, how many ordered at night twice or more, and what each was worth at night?
n = u[u.night_orders > 0]; a, b = n[n.free], n[~n.free]; pa, pb = (a.night_orders >= 2).mean(), (b.night_orders >= 2).mean(); e = 1.96 * np.sqrt(pa * (1 - pa) / len(a) + pb * (1 - pb) / len(b))
two = pd.DataFrame([dict(free=100 * pa, control=100 * pb, diff=100 * (pa - pb), lo=100 * (pa - pb - e), hi=100 * (pa - pb + e), free_value=a.night_margin.mean(), control_value=b.night_margin.mean())])

# 4. Unusual days: compare each day with the 14 days before it (median and median absolute deviation). Flag scores beyond 3.5.
day = q("""SELECT order_date AS date, count(*) FILTER (WHERE is_night) AS night_orders, count(*) FILTER (WHERE NOT is_night) AS day_orders, avg(margin) FILTER (WHERE is_night) AS night_margin,
 100 * avg((delivered_minutes <= promised_minutes)::INT) FILTER (WHERE is_night) AS night_on_time, 100 * avg((delivered_minutes <= promised_minutes)::INT) FILTER (WHERE NOT is_night) AS day_on_time,
 100 * sum(refund_gmv) FILTER (WHERE is_night) / sum(gmv) FILTER (WHERE is_night) AS night_refund_rate FROM order_margin GROUP BY 1 ORDER BY 1""")
rows, checks = [], 0
for k in day.columns[1:]:
    x = (day[day.date >= "2026-09-28"] if "night" in k else day)[["date", k]].reset_index(drop=True); w = x[k].astype(float).shift(1).rolling(14, min_periods=7)
    med, mad = w.median(), w.apply(lambda v: np.median(abs(v - np.median(v)))) * 1.4826; z = (x[k].astype(float) - med) / mad; checks += int(z.notna().sum())
    rows += [dict(date=str(x.date[i])[:10], measure=k, value=float(x[k][i]), usual=med[i], score=z[i]) for i in x.index[z.abs() > 3.5]]
odd = pd.DataFrame(rows).sort_values("date").assign(checks=checks)

# 5. Simulator inputs: what each city would order if every assigned user behaved like the group paying the fee.
c = u[~u.free].groupby("city").agg(users=("free", "size"), orders=("night_orders", "sum"), net=("night_net", "sum")); size = u.groupby("city").size()
sim = pd.DataFrame(dict(orders=c.orders / c.users * size, net_per_order=c.net / c.orders)).reset_index()

for nm, d in dict(segments=seg, replacement=rep, repeat_by_group=two, unusual_days=odd, simulator=sim).items():
    d.to_csv(f"outputs/{nm}.csv", index=False); print(f"\n== {nm}\n{d.round(3).to_string()}")
