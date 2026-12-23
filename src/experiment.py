"""Experiment readout + bonus analyses. Unit of analysis = assigned customer (intention to treat)."""
import json
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

con = duckdb.connect("data/processed/zippto.duckdb", read_only=True)
u = con.sql("""
SELECT e.customer_id, e.experiment_group AS g, c.city,
  count(o.order_id) FILTER (NOT since_launch) AS pre_orders,
  coalesce(sum(gmv) FILTER (NOT since_launch), 0) AS pre_gmv,
  count(o.order_id) FILTER (since_launch AND is_night) AS night_orders,
  count(o.order_id) FILTER (since_launch AND NOT is_night) AS day_orders,
  coalesce(sum(gmv) FILTER (since_launch AND is_night), 0) AS night_gmv,
  coalesce(sum(variable_margin) FILTER (since_launch AND is_night), 0) AS night_margin,
  coalesce(sum(variable_margin) FILTER (since_launch), 0) AS total_margin,
  count(o.order_id) FILTER (since_launch AND is_night AND week_no <= 12) AS n_first4,
  count(o.order_id) FILTER (since_launch AND is_night AND week_no > 12) AS n_last4
FROM experiment e JOIN customers c USING (customer_id) LEFT JOIN order_margin o USING (customer_id)
GROUP BY ALL""").df()
u["converted"] = (u.night_orders > 0).astype(int)
F, C = u[u.g == "free_delivery"], u[u.g == "control"]


def diff(col, f=F, c=C):
    """Welch difference in means + delta-method CI for the % lift."""
    a, b = f[col].astype(float), c[col].astype(float)
    va, vb, ma, mb = a.var() / len(a), b.var() / len(b), a.mean(), b.mean()
    se, rel = np.sqrt(va + vb), ma / mb - 1
    ser = np.sqrt(va / mb**2 + ma**2 * vb / mb**4)
    return dict(metric=col, free=ma, control=mb, diff=ma - mb, lo=ma - mb - 1.96 * se, hi=ma - mb + 1.96 * se,
                lift_pct=100 * rel, lift_lo=100 * (rel - 1.96 * ser), lift_hi=100 * (rel + 1.96 * ser),
                p=2 * stats.norm.sf(abs(ma - mb) / se))


def ratio(num, den):
    """Per-order metric (AOV, margin/order): orders cluster by user, so use the delta method."""
    r = {}
    for k, d in (("free", F), ("control", C)):
        x, y = d[num].astype(float), d[den].astype(float)
        R = x.sum() / y.sum()
        r[k] = (R, (x - R * y).var() / len(d) / y.mean() ** 2)
    (a, va), (b, vb) = r["free"], r["control"]
    se = np.sqrt(va + vb); rel = a / b - 1; ser = np.sqrt(va / b**2 + a**2 * vb / b**4)
    return dict(metric=f"{num}/{den}", free=a, control=b, diff=a - b, lo=a - b - 1.96 * se, hi=a - b + 1.96 * se,
                lift_pct=100 * rel, lift_lo=100 * (rel - 1.96 * ser), lift_hi=100 * (rel + 1.96 * ser),
                p=2 * stats.norm.sf(abs(a - b) / se))


res = {}
res["srm_p"] = stats.chisquare([len(F), len(C)]).pvalue
res["city_balance_p"] = stats.chi2_contingency(pd.crosstab(u.city, u.g))[1]
balance = pd.DataFrame([diff("pre_orders"), diff("pre_gmv")])
main = pd.DataFrame([diff("converted"), diff("night_orders"), ratio("night_orders", "converted"),
                     ratio("night_gmv", "night_orders"), ratio("night_margin", "night_orders"),
                     diff("night_margin"), diff("day_orders"), diff("total_margin")])

wk = con.sql("""SELECT customer_id, week_no, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY ALL""").df()
rows = []
for w in range(9, 17):
    t = u[["customer_id", "g"]].merge(wk[wk.week_no == w], on="customer_id", how="left").fillna({"n": 0})
    rows.append({"week_no": w, **diff("n", t[t.g == "free_delivery"], t[t.g == "control"])})
weekly = pd.DataFrame(rows)
# Novelty: does each user's (last 4 - first 4 weeks) change differ by arm? Plus a weighted slope on weekly lifts.
u["change"] = u.n_last4 - u.n_first4
F, C = u[u.g == "free_delivery"], u[u.g == "control"]
nov = diff("change", F, C)
halves = pd.DataFrame([diff("n_first4", F, C), diff("n_last4", F, C)])
wt = 1 / ((weekly.lift_hi - weekly.lift_lo) / 3.92) ** 2
x = weekly.week_no - np.average(weekly.week_no, weights=wt)
slope = (wt * x * weekly.lift_pct).sum() / (wt * x**2).sum()
res |= dict(novelty_diff=nov["diff"], novelty_p=nov["p"], slope_pp_per_week=slope,
            slope_p=2 * stats.norm.sf(abs(slope) * np.sqrt((wt * x**2).sum())))

# Bonus 1: do night users order more by day? Before/after vs never-night users (observational).
u["day_change"] = u.day_orders - u.pre_orders
hab = u.groupby("converted")[["pre_orders", "day_orders", "day_change"]].mean()
d1, d0 = u[u.converted == 1].day_change, u[u.converted == 0].day_change
se = np.sqrt(d1.var() / len(d1) + d0.var() / len(d0)); d = d1.mean() - d0.mean()
res["habit"] = dict(did=d, lo=d - 1.96 * se, hi=d + 1.96 * se, night_users_pre=hab.loc[1, "pre_orders"],
                    night_users_post=hab.loc[1, "day_orders"], others_pre=hab.loc[0, "pre_orders"], others_post=hab.loc[0, "day_orders"])

# Policy arithmetic over the 8 weeks: actual vs fee charged to everyone (control behaviour x all users).
cost = con.sql("SELECT sum(store_cost) FROM store_nights").fetchall()[0][0]
vm = u.groupby("g").night_margin.sum(); n = u.groupby("g").night_orders.sum()
res["policy"] = dict(store_cost=cost, actual=vm.sum() - cost, fee_for_all=vm["control"] / len(C) * len(u) - cost,
                     free_for_all=vm["free_delivery"] / len(F) * len(u) - cost,
                     breakeven_fee=2300 / (vm["control"] / n["control"]), breakeven_now=2300 / (vm.sum() / n.sum()),
                     breakeven_free=2300 / (vm["free_delivery"] / n["free_delivery"]))
cc = u.groupby(["city", "g"]).agg(users=("g", "size"), vm=("night_margin", "sum"), n=("night_orders", "sum")).reset_index()
tot = u.groupby("city").size(); c = cc[cc.g == "control"].set_index("city")
city = pd.DataFrame({"fee_for_all_margin": c.vm / c.users * tot, "orders_per_night": c.n / c.users * tot / 56})
for k in (4, 3, 2, 1):
    city[f"net_{k}_stores"] = city.fee_for_all_margin - k * 56 * 2300
city["demand_kept_to_break_even_2_stores_pct"] = 100 * 2 * 56 * 2300 / city.fee_for_all_margin

# Bonus 2: 4-week forecast of daily night orders. Pick the model on a 2-week holdout.
day = con.sql("SELECT night_date AS ds, sum(orders) AS y FROM store_nights GROUP BY 1 ORDER BY 1").df()
day["t"] = range(len(day)); day["dow"] = pd.to_datetime(day.ds).dt.dayofweek


def fc(tr, te, model):
    if model == "flat mean, last 14 days": return np.full(len(te), tr.y.tail(14).mean())
    if model == "weekday mean, last 4 weeks": return te.dow.map(tr.tail(28).groupby("dow").y.mean()).values
    X = lambda d: np.column_stack([np.ones(len(d)), d.t] + [(d.dow == k).astype(float) for k in range(1, 7)])
    return np.exp(X(te) @ np.linalg.lstsq(X(tr), np.log(tr.y.astype(float)), rcond=None)[0])


models = ["flat mean, last 14 days", "weekday mean, last 4 weeks", "log-linear trend + weekday"]
tr, te = day[:42], day[42:]
hold = {m: float(np.mean(np.abs(fc(tr, te, m) - te.y) / te.y) * 100) for m in models}
best = min(hold, key=hold.get)
fut = pd.DataFrame({"t": range(56, 84)}); fut["ds"] = pd.date_range("2026-11-23", periods=28); fut["dow"] = fut.ds.dt.dayofweek
fut["forecast"] = fc(day, fut, best)
sd = (te.y - fc(tr, te, best)).std(); fut["lo"], fut["hi"] = fut.forecast - 1.96 * sd, fut.forecast + 1.96 * sd
res["forecast"] = dict(holdout_mape=hold, model=best, weekly_totals=fut.forecast.groupby(fut.index // 7).sum().round().tolist())

for name, df in dict(balance=balance, experiment=main, weekly_lift=weekly, halves=halves, city_scenarios=city.reset_index(), forecast=fut).items():
    df.to_csv(f"outputs/{name}.csv", index=False)
    print(f"\n== {name}\n{df.round(4).to_string()}" if name != "forecast" else "")
json.dump(res, open("outputs/results.json", "w"), indent=2, default=float)
print(json.dumps(res, indent=2, default=float))
