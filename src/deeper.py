"""Extra checks: does the conclusion survive different costs, cities, methods and time?"""
import json
import duckdb
import numpy as np
import pandas as pd

con = duckdb.connect("data/processed/zippto.duckdb", read_only=True); q = lambda s: con.sql(s).df()
rng = np.random.default_rng(7); res = {}

# 1. Sensitivity: change one cost at a time. What value makes a night order break even?
n = q("SELECT count(*) n, avg(gmv-discount) net, avg(delivery_fee) fee, avg(rider_cost) rider, avg(packaging_cost) pack, avg(store_cost) store FROM order_margin WHERE is_night AND since_launch").iloc[0]
f = lambda gm=.22, rider=n.rider, store=n.store, fee=n.fee, vol=1.0: gm * n.net + fee - rider - n["pack"] - store / vol
base = f()
sens = pd.DataFrame([("Goods margin (22%)", f(gm=.20), f(gm=.24), "20%", "24%", f"{100*(.22-base/n.net):.1f}%"),
    ("Rider cost (₹58)", f(rider=n.rider*1.2), f(rider=n.rider*.8), "₹69.6", "₹46.4", f"₹{n.rider+base:.1f}"),
    ("Store cost per night (₹2,300)", f(store=n.store*1.2), f(store=n.store*.8), "₹2,760", "₹1,840", f"₹{2300*(1+base/n.store):,.0f}"),
    ("Orders per store-night (33)", f(vol=.8), f(vol=1.2), "26", "39", f"{n.n/896*n.store/(n.store+base):.0f}"),
    ("Average delivery fee (₹11.6)", f(fee=0), f(fee=25), "₹0", "₹25", f"₹{n.fee-base:.1f}")],
    columns=["driver", "margin_worse", "margin_better", "worse_value", "better_value", "break_even"])

# 2. Experiment: city by city, Holm correction, permutation test, break-even lift.
u = q("""SELECT e.customer_id, c.city, e.experiment_group='free_delivery' AS free, count(o.order_id) AS n, coalesce(sum(o.variable_margin),0) AS m
FROM experiment e JOIN customers c USING(customer_id) LEFT JOIN order_margin o ON o.customer_id=e.customer_id AND o.is_night AND o.since_launch GROUP BY ALL""")
rows = []
for c, d in [("All cities", u), *u.groupby("city")]:
    a, b = d[d.free], d[~d.free]; r = {"city": c}
    for k, nm in (("n", "orders"), ("m", "margin")):
        ma, mb, va, vb = a[k].mean(), b[k].mean(), a[k].var() / len(a), b[k].var() / len(b); se = np.sqrt(va / mb**2 + ma**2 * vb / mb**4)
        r |= {f"{nm}_lift": 100 * (ma / mb - 1), f"{nm}_lo": 100 * (ma / mb - 1 - 1.96 * se), f"{nm}_hi": 100 * (ma / mb - 1 + 1.96 * se)}
    rows.append(r)
city = pd.DataFrame(rows)
v, g = u.n.to_numpy(float), u.free.to_numpy(); obs = v[g].mean() - v[~g].mean()
perm = np.array([(lambda s: v[s].mean() - v[~s].mean())(rng.permutation(g)) for _ in range(2000)])
res["perm_p"] = float((1 + (abs(perm) >= abs(obs)).sum()) / 2001)
E = pd.read_csv("outputs/experiment.csv"); E = E[E.metric != "total_margin"].sort_values("p").reset_index(drop=True)
E["p_holm"] = np.minimum(1, np.maximum.accumulate(E.p * (len(E) - E.index)))
vm = u.groupby("free").m.sum() / u.groupby("free").n.sum()
res["break_even_lift_pct"] = float(100 * (vm[False] / vm[True] - 1))
b = u[~u.free].n; res["mde_pct"] = float(100 * 2.8 * np.sqrt(b.var() * (1 / g.sum() + 1 / (~g).sum())) / b.mean())

# 3. Habit: of people whose first night order was in weeks 9-12, how many came back within 28 days?
ret = q("""WITH f AS (SELECT customer_id, any_value(experiment_group) g, min(created_ist) t0 FROM orders WHERE is_night AND since_launch GROUP BY 1)
SELECT g AS experiment_group, count(*) AS new_night_customers, 100*avg(back::INT) AS came_back_pct FROM (
 SELECT f.*, EXISTS(SELECT 1 FROM orders o WHERE o.customer_id=f.customer_id AND o.is_night AND o.created_ist>f.t0 AND o.created_ist<=f.t0+INTERVAL 28 DAY) AS back
 FROM f WHERE t0 < TIMESTAMP '2026-10-26') GROUP BY 1 ORDER BY 1""")

# 4. Incremental revenue per assigned user. GMV is what customers spend; net revenue is what Zippto keeps (22% of goods after discount, plus the fee).
r = q("""SELECT e.experiment_group='free_delivery' AS free,
 coalesce(sum(o.gmv) FILTER (o.is_night),0) AS night_gmv, coalesce(sum(o.net_revenue) FILTER (o.is_night),0) AS night_net_revenue,
 coalesce(sum(o.variable_margin) FILTER (o.is_night),0) AS night_margin, coalesce(sum(o.gmv),0) AS all_gmv, coalesce(sum(o.net_revenue),0) AS all_net_revenue
FROM experiment e LEFT JOIN order_margin o ON o.customer_id=e.customer_id AND o.since_launch GROUP BY e.customer_id, 1""")
rows = []
for k in r.columns[1:]:
    a, b = r[r.free][k], r[~r.free][k]; ma, mb, va, vb = a.mean(), b.mean(), a.var() / len(a), b.var() / len(b); se, sr = np.sqrt(va + vb), np.sqrt(va / mb**2 + ma**2 * vb / mb**4)
    rows.append(dict(metric=k, free=ma, control=mb, diff=ma - mb, lo=ma - mb - 1.96 * se, hi=ma - mb + 1.96 * se, lift_pct=100 * (ma / mb - 1), lift_lo=100 * (ma / mb - 1 - 1.96 * sr), lift_hi=100 * (ma / mb - 1 + 1.96 * sr)))
rev = pd.DataFrame(rows)

# 5. Depth of habit: of night customers, how many ordered at night 2+ times, and in 4 or more of the 8 weeks?
hab = q("""SELECT g AS experiment_group, count(*) AS night_customers, 100*avg((n>=2)::INT) AS ordered_twice_pct, 100*avg((w>=4)::INT) AS four_weeks_pct
FROM (SELECT experiment_group g, customer_id, count(*) n, count(DISTINCT week_no) w FROM orders WHERE is_night AND since_launch GROUP BY ALL) GROUP BY 1
UNION ALL SELECT 'all', count(*), 100*avg((n>=2)::INT), 100*avg((w>=4)::INT) FROM (SELECT customer_id, count(*) n, count(DISTINCT week_no) w FROM orders WHERE is_night AND since_launch GROUP BY ALL) ORDER BY 1""")

# 6. The recommended plan (everyone pays the fee, today's 4 night stores per city): 8-week value, 95% interval, and what refunds would take off.
c = q("""SELECT c.city, e.experiment_group='control' AS paid, coalesce(sum(o.variable_margin),0) AS m, coalesce(sum(o.refund_margin_lost),0) AS refunds
FROM experiment e JOIN customers c USING(customer_id) LEFT JOIN order_margin o ON o.customer_id=e.customer_id AND o.is_night AND o.since_launch GROUP BY e.customer_id, 1, 2""")
rows = []
for nm, cs in (("Bengaluru and Mumbai", ["Bengaluru", "Mumbai"]), ("Gurugram and Hyderabad", ["Gurugram", "Hyderabad"])):
    v = var = lost = 0
    for x in cs:
        d = c[c.city == x]; k = d[d.paid]; v += k.m.mean() * len(d) - 4 * 56 * 2300; var += len(d)**2 * k.m.var() / len(k); lost += k.refunds.mean() * len(d)
    rows.append(dict(cities=nm, value=v, lo=v - 1.96 * np.sqrt(var), hi=v + 1.96 * np.sqrt(var), refunds=lost))
plan = pd.DataFrame(rows)

for nm, d in dict(sensitivity=sens, experiment_by_city=city, experiment_holm=E[["metric", "lift_pct", "p", "p_holm"]], night_retention=ret, revenue=rev, night_habit=hab, plan=plan).items():
    d.to_csv(f"outputs/{nm}.csv", index=False); print(f"\n== {nm}\n{d.round(4).to_string()}")
json.dump(res, open("outputs/deeper.json", "w"), indent=2); print(res)
