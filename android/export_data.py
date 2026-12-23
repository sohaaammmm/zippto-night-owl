"""Pack every clean order into 14 bytes so the phone can filter exactly, offline. Run from the repo root."""
import base64, json
import duckdb
import numpy as np
import pandas as pd

d = duckdb.sql("""SELECT customer_id, store_id, city, experiment_group, hr, week_no, gmv, margin,
  delivered_minutes <= promised_minutes AS ok FROM 'data/processed/orders.parquet' ORDER BY store_id, week_no, hr, order_id""").df()
stores = sorted(d.store_id.unique()); cust = pd.factorize(d.customer_id)[0]
rows = np.zeros(len(d), dtype=[("cust", "<u2"), ("store", "u1"), ("hr", "u1"), ("week", "u1"), ("flags", "u1"), ("gmv", "<f4"), ("margin", "<f4")])
rows["cust"], rows["store"], rows["hr"], rows["week"] = cust, d.store_id.map({s: i for i, s in enumerate(stores)}), d.hr, d.week_no
rows["flags"] = d.ok.astype(int) + 2 * (d.experiment_group == "free_delivery")
rows["gmv"], rows["margin"] = d.gmv, d.margin
assert cust.max() < 65536 and rows.itemsize == 14
rec = lambda f: json.loads(pd.read_csv(f"outputs/{f}.csv").to_json(orient="records"))
meta = dict(stores=[[s, d.city[d.store_id == s].iloc[0]] for s in stores], weekly=rec("weekly_lift"), exp=rec("experiment"),
            plan=rec("city_scenarios"), res=json.load(open("outputs/results.json")))
open("android/assets/data.js", "w").write(f"const META={json.dumps(meta)};const RAW='{base64.b64encode(rows.tobytes()).decode()}';")
print(len(d), "orders packed")
