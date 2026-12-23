"""Second opinion. Recomputes all 12 answers in pandas straight from the raw CSVs, without using the SQL,
and compares them. Also shows what each cleaning mistake would have done to the results."""
import json
import duckdb
import numpy as np
import pandas as pd

R = "data/raw/"
RAW = pd.read_csv(R + "orders.csv", dtype=str, keep_default_na=False)
ST, EX = pd.read_csv(R + "stores.csv"), pd.read_csv(R + "experiment_assignment.csv")
RC, CS = pd.read_csv(R + "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order, json.load(open(R + "cost_sheet.json"))
LAUNCH, NIGHTS = pd.Timestamp("2026-09-28"), 56
STORE_COST = CS["night_store_cost_per_store_per_night_inr"] * ST.night_enabled.sum() * NIGHTS


def answers(dedupe="order_id", utc=True, tests=True, link_refunds=True, cancelled=True):
    """Each flag switches one cleaning step off, so its effect can be measured."""
    d = RAW.copy(); utc_rows = int(d.created_at.str.endswith("Z").sum())
    n0 = len(d)
    if dedupe == "order_id": d = d.drop_duplicates("order_id")
    elif dedupe == "identical rows": d = d.drop_duplicates()
    removed = n0 - len(d)
    t = pd.to_datetime(d.created_at.str[:19].str.replace("T", " "))
    if utc: t = t.where(~d.created_at.str.endswith("Z"), t + pd.Timedelta(hours=5, minutes=30))
    d["t"] = t
    for c in ("gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"): d[c] = pd.to_numeric(d[c])
    if tests: d = d[d.is_test != "True"]
    ref = d[d.status == "REFUNDED"]
    o = d[d.status.isin(["DELIVERED"] if cancelled else ["DELIVERED", "CANCELLED"])]
    o = o.merge(ST, on="store_id", suffixes=("_raw", ""))
    total = len(o)
    o = o[o.t >= LAUNCH]; o = o.assign(night=o.t.dt.hour < 4)
    p = lambda x: {"night": x[True], "day": x[False]}
    if link_refunds:
        r = -ref.assign(k=ref.order_id.str[:-2]).groupby("k").gmv.sum()
        o = o.assign(refund=o.order_id.map(r).fillna(0)); refunded = o.groupby("night").refund.sum()
        net = (o.gmv - o.refund).groupby(o.city).sum()
    else:
        rr = ref[ref.t >= LAUNCH].merge(ST, on="store_id", suffixes=("_raw", "")); refunded = -rr.gmv.groupby(rr.t.dt.hour < 4).sum()
        net = o.groupby("city").gmv.sum() + rr.groupby("city").gmv.sum()
    vm = CS["gross_margin_on_goods"] * (o.gmv - o.discount) + o.delivery_fee - o.t.dt.hour.map(RC) - CS["packaging_cost_per_order"]
    n = o.groupby("night").size(); m = vm.groupby(o.night).sum(); m[True] -= STORE_COST
    N = o[o.night]; cn = N.groupby("city").size()
    city = (vm[o.night].groupby(N.city).sum() - STORE_COST / 4) / cn
    per = N.groupby("customer_id").size(); users = EX.groupby("experiment_group").size()
    g = N.customer_id.map(EX.set_index("customer_id").experiment_group).value_counts() / users
    return dict(delivered=total, net_gmv=net.to_dict(), night_share=100 * o.night.mean(), aov=p(o.groupby("night").gmv.mean()),
                on_time=p(100 * (o.delivered_minutes <= o.promised_minutes).groupby(o.night).mean()), margin=p(m / n), city_margin=city.to_dict(),
                repeat=100 * (per >= 2).mean(), refund_rate=p(100 * refunded / o.groupby("night").gmv.sum()), duplicates=removed, utc_rows=utc_rows,
                per_user=g.to_dict(), lift=100 * (g["free_delivery"] / g["control"] - 1), night_orders=int(n[True]))


A = answers()
con = duckdb.connect("data/processed/zippto.duckdb", read_only=True); con.execute("SET threads=2")
import re
Q = [b.split("\n", 1) for b in re.split(r"-- name: ", open("sql/03_questions.sql").read())[1:]]
S = [con.sql(b[1].strip().rstrip(";")).df() for b in Q]
two = lambda df, col: dict(zip(df.period, df[col]))
pairs = [(S[0].iloc[0, 0], A["delivered"]), (dict(zip(S[1].city, S[1].net_gmv)), A["net_gmv"]), (S[2].iloc[0, 0], A["night_share"]), (two(S[3], "aov"), A["aov"]),
         (two(S[4], "on_time_pct"), A["on_time"]), (two(S[5], "margin_per_order"), A["margin"]), (dict(zip(S[6].city, S[6].night_margin_per_order)), A["city_margin"]),
         (S[7].repeat_pct[0], A["repeat"]), (two(S[8], "refund_rate_pct"), A["refund_rate"]), (S[9].iloc[0, 0], A["duplicates"]), (S[10].iloc[0, 0], A["utc_rows"]),
         ({**dict(zip(S[11].experiment_group, S[11].orders_per_user)), "lift": S[11].lift_vs_control_pct.max()}, {**A["per_user"], "lift": A["lift"]})]
for i, (sql, py) in enumerate(pairs, 1):
    a, b = (sql, py) if isinstance(sql, dict) else ({"": sql}, {"": py})
    assert a.keys() == b.keys() and all(abs(a[k] - b[k]) < 0.0051 for k in a), f"Q{i} differs: {sql} vs {py}"
print("All 12 answers match in SQL and pandas.")

cases = [("Correct cleaning", {}), ("Drop only identical rows", dict(dedupe="identical rows")), ("Keep all duplicates", dict(dedupe=None)),
         ("Treat UTC times as IST", dict(utc=False)), ("Keep test orders", dict(tests=False)), ("Date refunds by the refund row", dict(link_refunds=False)), ("Count cancelled orders", dict(cancelled=False))]
rows = []
for name, kw in cases:
    x = answers(**kw)
    rows.append((name, x["delivered"], x["night_orders"], x["night_share"], x["margin"]["night"], x["refund_rate"]["night"], x["lift"]))
imp = pd.DataFrame(rows, columns=["case", "delivered_orders", "night_orders", "night_share_pct", "night_margin", "night_refund_pct", "lift_pct"]).round(2)
imp.to_csv("outputs/cleaning_impact.csv", index=False); print(imp.to_string())
