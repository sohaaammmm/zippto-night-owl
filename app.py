"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
import importlib, json, re, urllib.request
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import ui
if not hasattr(ui, "TWINKLE"): importlib.reload(ui)  # Streamlit Cloud can keep an old ui.py in memory after an update
from ui import NIGHT, DAY, BAD, GOOD, GREY

st.set_page_config("Zippto Night Owl", "🌙", layout="wide")
st.html(ui.CSS); st.html(ui.TWINKLE, unsafe_allow_javascript=True); st.logo(ui.LOGO, size="large")
PAIR = {"Night": NIGHT, "Day": DAY}


@st.cache_resource
def db():
    con = duckdb.connect()
    con.execute("CREATE TABLE orders AS SELECT * EXCLUDE (source_system, rider_id) FROM 'data/processed/orders.parquet'")
    con.execute("SET enable_external_access=false; SET lock_configuration=true")
    return con


@st.cache_data
def out(name):
    return pd.read_csv(f"outputs/{name}.csv")


q = lambda sql, p=None: db().cursor().execute(sql, p or []).df()
R, X = json.load(open("outputs/results.json")), json.load(open("outputs/deeper.json"))
rs = lambda v, d=0: ("−" if v < 0 else "") + f"₹{abs(v):,.{d}f}"
lakh = lambda v: ("−" if v < 0 else "") + f"₹{abs(v)/1e5:.2f} lakh"
pct = lambda v, d=1: ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.{d}f}%"


def show(fig, h=340):
    bars = any(t.type in ("bar", "waterfall") for t in fig.data); fig = ui.constellation(fig)
    if bars: fig.layout.title.text += "<br><span style='font-size:11px;color:#9aa1ab'>The bright star marks the value. Small stars are decoration.</span>"
    keys = any(t.showlegend is not False and t.name for t in fig.data)  # leave room for the legend under the title, so they never overlap on a phone
    fig.update_layout(margin=dict(l=16, r=18, t=108 if keys else 70 if bars else 54, b=14), height=h + 54, legend_title=None, legend=dict(orientation="h", y=1.02, x=0, xanchor="left", yanchor="bottom"), title=dict(font=dict(size=16, weight=400), x=.015, y=1, yref="container", yanchor="top", pad_t=26 if bars else 16), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "scrollZoom": False, "doubleClick": False})


def table(df, **cfg):
    st.dataframe(df, hide_index=True, width="stretch", column_config=cfg)


def decision():
    t = q("SELECT avg(margin) m, avg(variable_margin) vm, avg(store_cost) sc FROM orders WHERE is_night AND since_launch").iloc[0]
    day = q("SELECT avg(margin) m FROM orders WHERE NOT is_night AND since_launch").m[0]
    sn = q("SELECT city, order_date, store_id, count(*) n FROM orders WHERE is_night AND since_launch GROUP BY ALL ORDER BY order_date, store_id")
    c = q("SELECT city, avg(margin) m, count(*) n, count(*) / count(DISTINCT (store_id, order_date)) per, 100 * per * avg(variable_margin) / 2300 pct, 100 * avg((delivered_minutes <= promised_minutes)::INT) ot FROM orders WHERE is_night AND since_launch GROUP BY 1 ORDER BY m DESC")
    need, w, s = R["policy"]["breakeven_now"], out("weekly_lift"), out("city_scenarios").set_index("city")
    e, v = out("experiment").set_index("metric"), out("revenue").set_index("metric")
    hb, back, plan = out("night_habit").set_index("experiment_group"), out("night_retention").set_index("experiment_group").came_back_pct, out("plan").set_index("cities")
    keep, stop, h, be = ["Bengaluru", "Mumbai"], ["Gurugram", "Hyderabad"], R["habit"], X["break_even_lift_pct"]
    two, off, p = s.loc[keep], s.loc[stop], plan.loc["Bengaluru and Mumbai"]; gm, kept, per = v.loc["night_gmv"], v.loc["night_net_revenue"], e.loc["night_orders/converted"]
    fee_need = R["policy"]["breakeven_fee"]; sign = lambda x: "neg" if x < 0 else "pos"

    st.title("Modify night delivery: charge the fee, keep two cities, pause two")
    glance = [("Is it profitable?", "No, burning cash"), ("Does free delivery add orders?", "Yes, but it fades"), ("Is a habit forming?", "At night yes, by day no"), ("Does free earn more revenue?", f"No, {abs(kept.lift_pct):.1f}% less"), ("Continue, modify or stop?", "Modify")]
    st.html('<div class="no"><div class="glance">' + "".join(f"<div><span>{a}</span><b>{b}</b></div>" for a, b in glance) + "</div></div>")

    left, right = st.columns([2.6, 1], gap="medium")
    with left:
        small = lambda tag, kind, cities, text: f'<div class="pan half"><span class="tag {kind}">{tag}</span><div>{ui.burst(tuple(sn[sn.city.isin(cities)].n), need, "Orders per store each night in " + " and ".join(cities), 320)}</div><div><b>{" and ".join(cities)}</b><span class="mut">{text}</span></div></div>'
        st.html(f'''<div class="no"><div class="pan hot"><span class="tag bad">LOSING MONEY</span><div class="hero"><div>{ui.burst(tuple(sn.n), need, "Every store-night since launch, by number of orders")}</div>
<div><div style="font-size:18px;font-weight:300">Night service, midnight to 4 AM</div><div class="duo"><div><div class="big neg">{rs(t.m, 2)}</div><span class="mut">Margin per night order. Day earns {rs(day, 2)}</span></div><div><div class="big neg">{lakh(R["policy"]["actual"])}</div><span class="mut">Night result over 8 weeks</span></div></div>
<div class="duo"><div><div class="big">{sn.n.mean():.0f}</div><span class="mut">Orders per store each night</span></div><div><div class="big">{need:.0f}</div><span class="mut">Orders needed to break even today</span></div></div></div></div>
<div class="foot">Each dot is one store on one night. Further out means more orders. {(sn.n >= need).sum()} of {len(sn)} reached the dashed break-even ring.</div></div>
<div class="pair">{small("KEEP", "good", keep, f"With the ₹25 fee, these two make <span class='nw'>{lakh(p.value)}</span> over 8 weeks.")}{small("PAUSE", "bad", stop, f"Even with the fee, these two lose <span class='nw'>{lakh(-off.net_4_stores.sum())}</span> over 8 weeks. Trial one store each before leaving for good.")}</div>
<div class="sec">City health</div><div class="pan scroll" style="margin:0"><table class="ht"><tr><th>CITY</th><th>BREAK-EVEN</th><th>DECISION</th><th>MARGIN</th><th>ORDERS A NIGHT</th><th>ON TIME</th><th>WITH THE FEE</th></tr>
{"".join(f'<tr><td>{r.city}</td><td>{ui.dial(r.pct)}</td><td><span class="act nw">{"Keep, charge fee" if r.city in keep else "Pause, then trial"}</span></td><td class="{sign(r.m)}">{rs(r.m, 2)}</td><td class="nw">{r.per:.0f} per store</td><td>{r.ot:.1f}%</td><td class="{sign(s.net_4_stores[r.city])}">{lakh(s.net_4_stores[r.city])}</td></tr>' for r in c.itertuples())}</table></div>
<p class="mut">The dial shows orders per store as a share of what that city needs to cover its night store cost today. The last column is the 8-week result once everyone pays the fee.</p></div>''')
    with right:
        trace = [("", f"A night order leaves {rs(t.vm, 2)} after rider and packaging"), ("", f"Night store cost takes {rs(t.sc, 2)}"), ("bad", f"Result: {rs(t.m, 2)} on the average night order"), ("bad", f"Free delivery needed {be:.0f}% more orders. It averaged {e.lift_pct.night_orders:.1f}%"), ("win", "Charge the fee and keep the two busier cities")]
        al = out("unusual_days").iloc[-1]
        st.html(f'''<div class="no"><div class="pan rail"><h3>Free delivery lift by week</h3>{ui.steps(w.week_no.tolist(), w.lift_pct.tolist())}
<div class="tri"><div><small class="lab">Best</small><span>{w.lift_pct.max():.0f}%</span></div><div><small class="lab">Average</small><span>{e.lift_pct.night_orders:.1f}%</span></div><div><small class="lab">Needed</small><span class="neg">{be:.0f}%</span></div></div></div>
<div class="pan rail"><h3>Reasoning trace</h3>{"".join(f'<div class="tr {k}"><i>{i:02d}</i><p>{x}</p></div>' for i, (k, x) in enumerate(trace, 1))}</div>
<div class="pan rail" style="margin:0"><h3>Latest alert</h3><div class="tr bad" style="grid-template-columns:52px 1fr"><i>{pd.Timestamp(al.date):%d %b}</i><p>Night orders fell to {al.value:.0f}. The usual was {al.usual:.0f}</p></div></div></div>''')
        st.page_link(PG["weekly"], label="Open the weekly report", icon=":material/summarize:")
        st.page_link(PG["planner"], label="Test your own plan", icon=":material/tune:")
        with open("docs/cfo_memo.pdf", "rb") as f: st.download_button("Download the CFO memo (PDF)", f.read(), "cfo_memo.pdf", icon=":material/download:", width="stretch")
    st.subheader("Five questions, five decisions")

    def card(col, head, answer, body, act, why, page, label):
        with col.container(border=True, height="stretch"):
            st.html(f'<div class="no card"><div><h2 class="qh">{head}</h2><p class="ans">{answer}</p>{body}</div></div>'); st.html(ui.do(act, why)); st.page_link(PG[page], label=label, icon=":material/arrow_forward:")
    a, b = st.columns(2, gap="medium")
    card(a, "1. Is midnight delivery profitable or burning cash?", f"<b>Burning cash.</b> Each order covers its rider and packaging, but not its share of the night store cost.",
        ui.bars([("What a night order makes after rider and packaging", rs(t.vm, 2), 100 * t.vm / t.sc, NIGHT), ("Night store cost per order", rs(t.sc, 2), 100, BAD)]),
        "run nights only where a store can fill up", f"Once everyone pays the fee, a store needs about {fee_need:.0f} orders a night to break even, not {need:.0f}.", "economics", "See where the money goes on each order")
    card(b, "2. Does free delivery increase order frequency?", f"<b>Yes, but it wears off.</b> Night customers ordered {per.free:.2f} times with free delivery and {per.control:.2f} times when paying. It didn't clearly bring in new people.",
        ui.bars([("Night orders per night customer, free delivery", f"{per.free:.2f}", 100, NIGHT), ("Night orders per night customer, paying ₹25", f"{per.control:.2f}", 100 * per.control / per.free, GREY)]),
        "end the free delivery offer", f"It needed {be:.0f}% more orders to pay for the waived ₹25 fee. Even its best week fell well short.", "experiment", "See the experiment")
    a, b = st.columns(2, gap="medium")
    card(a, "3. Are users developing a repeat-order habit?", f"<b>At night, yes. By day, no.</b> Most come back, but only a quarter order in half the weeks or more. Their day orders didn't grow: {h['night_users_pre']:.2f} each before launch, {h['night_users_post']:.2f} after.",
        ui.bars([("Night customers who ordered 2 or more times", f"{hb.ordered_twice_pct['all']:.0f}%", hb.ordered_twice_pct["all"], NIGHT), ("New customers back within 28 days, free delivery", f"{back.free_delivery:.0f}%", back.free_delivery, NIGHT), ("New customers back within 28 days, paying ₹25", f"{back.control:.0f}%", back.control, NIGHT), ("Ordered at night in 4 or more of the 8 weeks", f"{hb.four_weeks_pct['all']:.0f}%", hb.four_weeks_pct["all"], GREY)]),
        "charge for the habit, don't subsidise it", f"{back.control:.0f}% of paying customers came back anyway. Nights must pay for themselves, because they aren't bringing in extra day orders.", "customers", "See customers and habits")
    card(b, "4. Does the experiment create incremental revenue compared with users who pay delivery fees?", "<b>Customers spend more, but Zippto keeps less.</b> Averages per assigned user over 8 weeks, night orders only.",
        f'''{ui.bars([("Spent (GMV), free delivery", rs(gm.free, 2), 100, NIGHT), ("Spent (GMV), paying ₹25", rs(gm.control, 2), 100 * gm.control / gm.free, GREY)])}<p style="margin:0 0 16px"><span class="pos">+{rs(gm["diff"], 2)}</span> per user <span class="mut">(95% range <span class="nw">+{rs(gm.lo, 2)}</span> to <span class="nw">+{rs(gm.hi, 2)}</span>)</span></p>
{ui.bars([("Kept (net revenue), free delivery", rs(kept.free, 2), 100 * kept.free / kept.control, NIGHT), ("Kept (net revenue), paying ₹25", rs(kept.control, 2), 100, GREY)])}<p style="margin:0"><span class="neg">{rs(kept["diff"], 2)}</span> per user <span class="mut">(95% range <span class="nw">{rs(kept.lo, 2)}</span> to <span class="nw">{rs(kept.hi, 2)}</span>)</span></p>''',
        "judge night offers on what Zippto keeps", f"Net revenue is 22% of goods sold plus the fee. The extra orders brought in less than the fees given up. After rider and packaging, each free-delivery user was worth {rs(-v['diff'].night_margin, 2)} less.", "experiment", "See the experiment")
    st.space("small")

    opts = [("Continue", "Carry on as today", R["policy"]["actual"], "Loses money every week"), ("Modify", "Charge ₹25 and run Bengaluru and Mumbai only", p.value, f"95% range {lakh(p.lo)} to {lakh(p.hi)}"), ("Discontinue", "Close nights in all four cities", 0, "Ends the loss, but gives up the two cities that can cover their costs together")]
    st.html(f'''<div class="no"><h2 class="qh">5. Should Zippto continue, modify or discontinue midnight delivery?</h2><p class="ans"><b>Modify it.</b> It stops the loss and still serves customers in the two busiest cities.</p>
<div class="three">{"".join(f'<div class="pan rail{" pick" if n == "Modify" else ""}"><h3>{n}{" (recommended)" if n == "Modify" else ""}</h3><div class="big {sign(x) if x else ""}">{lakh(x) if x else "₹0"}</div><p>{d}</p><span class="mut">{y}</span></div>' for n, d, x, y in opts)}</div>
<p class="mut" style="margin:0">Values cover 8 weeks and assume everyone orders like the group that paid the fee.</p></div>''')
    st.html(ui.do(f"keep a night store open only if it averages {fee_need:.0f} orders a night", f"That is break-even with the fee. Bengaluru should reach {two.orders_per_night.Bengaluru / 4:.0f} and Mumbai just under {two.orders_per_night.Mumbai / 4:.0f}, so watch Mumbai. Gurugram and Hyderabad would manage about {off.orders_per_night.mean() / 4:.0f} each with four stores, but a single store could pass if it kept under half of the city's orders."))
    st.subheader("What to do next")
    st.markdown(f"1. **Now:** charge the ₹25 fee on every night order, and pause Gurugram and Hyderabad.\n2. **Next 8 weeks:** close one night store each in Bengaluru and Mumbai as a pilot. If every order moves to the other stores, the plan is worth {lakh(two.net_3_stores.sum())} instead of {lakh(p.value)}.\n3. **Then:** trial one night store each in Gurugram and Hyderabad before leaving for good.")
    st.caption(f"The recommended plan is close to break-even, not a big profit. Counting refunds would take off about {lakh(p.refunds)}. The larger gain depends on the store pilot.")
    st.subheader("Explore the evidence")
    tiles = [("experiment", "Is the test fair, and what changed?"), ("economics", "Where the money goes"), ("customers", "Groups, habits and value"), ("places", "Where and when nights work"), ("planner", "Test your own plan"), ("weekly", "Week by week, with alerts"), ("explore", "Filter every order"), ("answers", "The 12 business questions")]
    for i in range(0, 8, 4):
        for box, (k, d) in zip(st.columns(4), tiles[i:i + 4]):
            with box.container(border=True, height="stretch"): st.page_link(PG[k]); st.caption(d)


def explore():
    st.title("Explore the numbers")
    bands = q("SELECT DISTINCT hour_band FROM orders ORDER BY 1").hour_band.tolist()
    c1, c2, c3, c4 = st.columns(4)
    city = c1.multiselect("City", ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"], placeholder="All cities")
    band = c2.multiselect("Hour band", bands, format_func=lambda b: b[3:], placeholder="All hours")
    grp = c3.multiselect("Experiment group", ["control", "free_delivery"], format_func=lambda g: g.replace("_", " ").capitalize(), placeholder="Both groups")
    wk = c4.slider("Week (night launch = week 9)", 1, 16, (9, 16))
    where, p = "week_no BETWEEN ? AND ?", list(wk)
    for col, v in (("city", city), ("hour_band", band), ("experiment_group", grp)):
        if v: where += f" AND {col} IN ({','.join('?' * len(v))})"; p += v
    M = "count(*) AS orders, sum(gmv) AS gmv, avg(gmv) AS aov, avg(margin) AS margin_per_order, 100*avg((delivered_minutes<=promised_minutes)::INT) AS on_time_pct"
    t = q(f"SELECT {M} FROM orders WHERE {where}", p).iloc[0]
    if not t.orders:
        st.info("No orders match these filters. Night orders start in week 9, so try a later week."); return
    rep = q(f"SELECT 100*avg((n>=2)::INT) r FROM (SELECT count(*) n FROM orders WHERE {where} GROUP BY customer_id)", p).r[0]
    for box, (l, v) in zip(st.columns(6), [("Orders", f"{t.orders:,.0f}"), ("GMV", f"₹{t.gmv/1e7:,.2f} Cr"), ("AOV", f"₹{t.aov:,.0f}"), ("Margin per order", rs(t.margin_per_order, 2)), ("Repeat rate", f"{rep:.1f}%"), ("On-time", f"{t.on_time_pct:.1f}%")]):
        box.metric(l, v)
    st.caption("Delivered orders, IST. Repeat rate is customers with 2 or more orders in this selection. Margin includes night store cost and leaves out refunds.")
    names = {"margin_per_order": "Margin per order (₹)", "orders": "Orders", "gmv": "GMV (₹)", "aov": "AOV (₹)", "on_time_pct": "On-time %"}
    m = st.selectbox("Chart", list(names), format_func=names.get)
    a, b = st.columns(2); P = "if(is_night,'Night','Day') AS period"
    with a: show(px.line(q(f"SELECT week_no, {P}, {M} FROM orders WHERE {where} GROUP BY ALL ORDER BY 1", p), x="week_no", y=m, color="period", markers=True, title=f"{names[m]} by week", labels={"week_no": "Week", m: names[m]}, color_discrete_map=PAIR))
    with b: show(px.bar(q(f"SELECT hr, {P}, {M} FROM orders WHERE {where} GROUP BY ALL ORDER BY 1", p), x="hr", y=m, color="period", title=f"{names[m]} by hour", labels={"hr": "Hour (IST)", m: names[m]}, color_discrete_map=PAIR))
    st.subheader("Drill down"); st.write("Select a city row to see its stores, then a store row to see its orders.")
    N = st.column_config.NumberColumn
    cfg = dict(city="City", store_id="Store", orders=N("Orders", format="localized"), gmv=N("GMV ₹", format="%.0f"), aov=N("AOV ₹", format="%.2f"), margin_per_order=N("Margin per order ₹", format="%.2f"), on_time_pct=N("On-time %", format="%.1f"))
    pick = lambda df, key: st.dataframe(df, hide_index=True, width="stretch", column_config=cfg, on_select="rerun", selection_mode="single-row", key=key).selection.rows
    cd = q(f"SELECT city, {M} FROM orders WHERE {where} GROUP BY 1 ORDER BY margin_per_order", p)
    if r := pick(cd, "city"):
        cty = cd.city[r[0]]; st.markdown(f"**{cty} stores**")
        sd = q(f"SELECT store_id, {M} FROM orders WHERE {where} AND city=? GROUP BY 1 ORDER BY margin_per_order", p + [cty])
        if s := pick(sd, f"store_{cty}"):
            sid = sd.store_id[s[0]]; st.markdown(f"**{sid}, latest 500 orders**")
            od = q(f"SELECT order_id, created_ist, experiment_group, gmv, discount, delivery_fee, rider_cost, store_cost, margin FROM orders WHERE {where} AND store_id=? ORDER BY created_ist DESC LIMIT 500", p + [sid])
            table(od); st.download_button("Download these orders (CSV)", od.to_csv(index=False), f"{sid}.csv")


def economics():
    st.title("Where the money goes on each order")
    side = st.radio("Orders", ["Night", "Day"], horizontal=True)
    r = q("SELECT avg(gmv-discount)*0.22 goods, avg(delivery_fee) fee, -avg(rider_cost) rider, -avg(packaging_cost) pack, -avg(store_cost) store, avg(margin) m FROM orders WHERE since_launch AND is_night=?", [side == "Night"]).iloc[0]
    v = [r.goods, r.fee, r.rider, r["pack"], r.store, r.m]
    fig = go.Figure(go.Waterfall(x=["22% of goods sold", "Delivery fee", "Rider", "Packaging", "Night store", "Margin"], y=v, measure=["relative"] * 5 + ["total"], text=[rs(i, 2) for i in v], textposition="outside",
        increasing_marker_color=GREY, decreasing_marker_color=DAY, totals_marker_color=GOOD if r.m > 0 else BAD, connector_line_color="#4a4f57", cliponaxis=False))
    fig.update_layout(title=f"{side} order: {rs(r.m, 2)} margin", yaxis_title="₹ per order"); show(fig, 400)
    st.write("A night order covers its own rider and packaging, with ₹48.71 to spare. It can't cover ₹70.23 of store cost." if side == "Night" else "Day orders carry no night store cost, and most have a cheaper rider.")
    st.subheader("Margin per order by city and time of day")
    d = q("SELECT hour_band, city, avg(margin) m FROM orders WHERE since_launch GROUP BY ALL").pivot(index="hour_band", columns="city", values="m")
    d.index = [i[3:] for i in d.index]; st.dataframe(d.style.format(lambda x: rs(x, 2)).map(lambda x: f"color:{BAD if x < 0 else GOOD}"), width="stretch")
    st.subheader("What would it take to break even?")
    s = out("sensitivity"); s["margin_worse"], s["margin_better"] = s.margin_worse.map(lambda x: rs(x, 2)), s.margin_better.map(lambda x: rs(x, 2))
    s["worse"], s["better"] = s.worse_value + " → " + s.margin_worse, s.better_value + " → " + s.margin_better
    table(s[["driver", "worse", "better", "break_even"]], driver="If only this changed (today)", worse="If worse", better="If better", break_even="Break-even value")
    st.caption("Night margin per order, changing one input at a time. No change of this size turns nights profitable by itself.")
    st.html(ui.do("charge the fee and run fewer night stores", "No single fix is enough. The ₹25 fee takes the average night order to −₹8.10, and fuller stores have to close the rest of the gap."))


def experiment():
    st.title("Did free delivery work?")
    st.write(f"It brought more orders but less money. It needed **{X['break_even_lift_pct']:.0f}%** more orders to pay for the waived ₹25 fee. It averaged **14.9%**, and its best week reached **37%**.")
    st.subheader("Can we trust the test?")
    chk = [("Pass", "Group sizes", f"21,098 and 20,902 users (p = {R['srm_p']:.2f})"), ("Pass", "Same city mix", f"No real difference (p = {R['city_balance_p']:.2f})"), ("Pass", "Same habits before", "Equal orders before launch (p = 0.83)"), ("Pass", "Right fee charged", "Free paid ₹0, control paid ₹25, every time"), ("Watch", "Effect holds up", "No. It fades from 37% to about zero"), ("Watch", "Groups kept apart", "They share riders and stores")]
    st.html('<div class="no"><div class="chk">' + "".join(f'<div class="pan"><span class="act {k.lower()}">{k}</span><b>{n}</b><span class="mut">{d}</span></div>' for k, n, d in chk) + "</div></div>")
    a, b = st.columns(2); w, c = out("weekly_lift"), out("experiment_by_city")
    with a:
        fig = px.bar(w, x="week_no", y="lift_pct", error_y=w.lift_hi - w.lift_pct, error_y_minus=w.lift_pct - w.lift_lo, title="Extra night orders by week", labels={"week_no": "Week", "lift_pct": "Lift, %"})
        fig.update_traces(marker_color=NIGHT); show(fig)
    with b:
        k = pd.concat([c.assign(x="Night orders", l=c.orders_lift, lo=c.orders_lo, hi=c.orders_hi), c.assign(x="Night margin", l=c.margin_lift, lo=c.margin_lo, hi=c.margin_hi)])
        fig = px.scatter(k, x="l", y="city", color="x", error_x=k.hi - k.l, error_x_minus=k.l - k.lo, title="More orders, less margin", labels={"l": "Change per user, %", "city": ""}, color_discrete_map={"Night orders": NIGHT, "Night margin": DAY})
        fig.update_traces(marker_size=11); fig.add_vline(0, line_color=GREY); show(fig)
    st.caption("Lines show 95% confidence intervals. Hyderabad's extra orders could be chance, because its interval includes zero.")
    st.html(ui.do("end free delivery in every city", "Night margin per user fell in all four cities, so there is no city where the offer is worth keeping."))
    e = out("experiment").merge(out("experiment_holm")[["metric", "p_holm"]], on="metric")
    nm = {"converted": "Placed any night order", "night_orders": "Night orders per user", "night_orders/converted": "Orders per night customer", "night_gmv/night_orders": "Night order value ₹", "night_margin/night_orders": "Margin per night order ₹ (before store cost)", "night_margin": "Night margin per user ₹ (before store cost)", "day_orders": "Day orders per user"}
    tw = out("repeat_by_group").iloc[0]; verdict = lambda l, h: "Real increase" if l > 0 else "Real decrease" if h < 0 else "No clear change"
    st.subheader("Scorecard")
    sc = pd.DataFrame(dict(Metric=e.metric.map(nm), Verdict=[verdict(l, h) if p < .05 else "No clear change" for l, h, p in zip(e.lift_lo, e.lift_hi, e.p_holm)], Free=e.free.map("{:,.3f}".format), Control=e.control.map("{:,.3f}".format), Change=e.lift_pct.map(pct), CI=[f"{pct(l)} to {pct(h)}" for l, h in zip(e.lift_lo, e.lift_hi)], p=e.p_holm.map(lambda x: "<0.001" if x < .001 else f"{x:.2f}")))
    sc.loc[len(sc)] = ["Night customers who ordered again", verdict(tw.lo, tw.hi), f"{tw.free:.1f}%", f"{tw.control:.1f}%", f"{tw['diff']:+.1f} points", f"{tw.lo:+.1f} to {tw.hi:+.1f} points", "–"]
    table(sc, Control="Paying ₹25", CI="95% interval", p="p (Holm-adjusted)")
    st.caption("All 42,000 assigned users count, whether or not they ordered. The last row was added later and covers night customers only, so it has no adjusted p-value. \"Real\" means the result is unlikely to be chance.")
    st.subheader("Did free delivery bring in more revenue?")
    v = out("revenue"); vn = {"night_gmv": "Night: what customers spent (GMV)", "night_net_revenue": "Night: what Zippto kept (net revenue)", "night_margin": "Night: margin before store cost", "all_gmv": "Day and night: what customers spent", "all_net_revenue": "Day and night: what Zippto kept"}
    table(pd.DataFrame(dict(Metric=v.metric.map(vn), Free=v.free.map(lambda x: rs(x, 2)), Control=v.control.map(lambda x: rs(x, 2)), Change=v["diff"].map(lambda x: rs(x, 2)), CI=[f"{rs(l, 2)} to {rs(h, 2)}" for l, h in zip(v.lo, v.hi)])), Metric="Per assigned user, 8 weeks", Control="Paying ₹25", CI="95% interval")
    st.caption("Net revenue is 22% of goods sold after discounts, plus the delivery fee. Across day and night together, free delivery made no clear difference to what Zippto kept.")
    st.html(ui.do("judge offers on what Zippto keeps", "Free delivery raises sales, so a GMV report would call it a success. Net revenue and margin show it isn't."))
    l, r = st.columns(2)
    with l:
        st.subheader("Why trust it")
        st.markdown(f"- The four checks at the top pass.\n- A permutation test with 2,000 shuffles agrees (p < 0.001).\n- The drop from the first to the last 4 weeks is itself significant (p < 0.001).")
    with r:
        st.subheader("Why it could be wrong")
        st.markdown(f"- Both groups share riders and stores, so extra free orders may have slowed control deliveries.\n- Eight weeks may miss a slow habit.\n- Changes in night orders smaller than about {X['mde_pct']:.0f}% are too small for this test to catch reliably.")


LABEL = dict(delivered_orders="Delivered orders", rank="Rank", city="City", net_gmv="Net GMV", night_share_pct="Night share", period="Orders", aov="Average order value", on_time_pct="On-time", margin_per_order="Margin per order",
    night_margin_per_order="Night margin per order", night_customers="Night customers", repeat_pct="Ordered 2 or more times", refund_rate_pct="Refund rate", duplicate_rows="Duplicate rows removed", utc_rows="Rows in UTC",
    experiment_group="Group", users="Assigned users", night_orders="Night orders", orders_per_user="Night orders per user", lift_vs_control_pct="Lift over control")


def pretty(col, v):
    """Format a raw answer for reading. The exact values stay in outputs/answers.md."""
    if col in ("city", "period", "experiment_group"): return v.replace("_", " ").capitalize()
    x = float(v)
    if col.endswith("_pct"): return f"{x:.2f}%"
    if col in ("net_gmv", "aov") or "margin" in col: return rs(x, 2)
    return f"{x:.4f}" if col == "orders_per_user" else f"{x:,.0f}"


def answers():
    st.title("The 12 business questions")
    st.success("Each answer was calculated twice, once in SQL and once in pandas from the raw files. All 12 match.")
    for i, b in enumerate(open("outputs/answers.md").read().split("\n## ")[1:]):
        title, body = b.split("\n", 1); t, sql = body.split("```sql\n"); n, name = title.split(" ", 1)
        cells = [[c.strip() for c in line.strip("|").split("|")] for line in t.strip().split("\n")]
        if i % 2 == 0: cols = st.columns(2)  # a new pair each time keeps 1 to 12 in order on a phone
        with cols[i % 2].container(border=True):
            st.markdown(f"**{n[1:]}. {name}**")
            if len(cells) == 3 and len(cells[0]) == 1: st.markdown(f"## {pretty(cells[0][0], cells[2][0])}")
            else: st.table(pd.DataFrame([[pretty(c, v) for c, v in zip(cells[0], r)] for r in cells[2:]], columns=[LABEL[c] for c in cells[0]]).set_index(LABEL[cells[0][0]]))
            with st.expander("Show the query"): st.code(sql.split("```")[0].strip(), "sql")


def quality():
    st.title("How the data was cleaned")
    d = out("data_quality")
    st.write("340,249 raw rows became 316,981 delivered orders.")
    f = d[d.rows_before != d.rows_after]
    fig = go.Figure(go.Waterfall(x=["Raw rows"] + [i.split(" (")[0] for i in f.issue] + ["Clean orders"], y=[340249, *(f.rows_after - f.rows_before), 0], measure=["absolute"] + ["relative"] * len(f) + ["total"],
        text=[f"{i:,}" for i in [340249, *(f.rows_after - f.rows_before), 316981]], textposition="outside", decreasing_marker_color=DAY, totals_marker_color=NIGHT, connector_line_color="#4a4f57", cliponaxis=False))
    fig.update_yaxes(range=[300000, 345000]); fig.update_layout(title="Rows removed at each step"); show(fig); st.caption("The axis starts at 300,000.")
    N = st.column_config.NumberColumn
    st.table(pd.DataFrame({"Issue": d.issue, "Rows affected": d.rows_affected.map("{:,}".format), "Fix": d.fix, "Before": d.rows_before.map("{:,}".format), "After": d.rows_after.map("{:,}".format)}).set_index("Issue"))
    st.subheader("What if a step had been skipped?")
    st.write("Time zones matter most: leaving them unfixed hides 5,506 night orders and makes nights look 59% worse than they are.")
    table(out("cleaning_impact"), case="Case", delivered_orders=N("Delivered orders", format="localized"), night_orders=N("Night orders", format="localized"), night_share_pct=N("Night share %", format="%.2f"), night_margin=N("Night margin ₹", format="%.2f"), night_refund_pct=N("Night refund %", format="%.2f"), lift_pct=N("Lift %", format="%.2f"))


PRESETS = {"Recommended plan": (25, 0, 4, 0, 0, 4), "Fee in all four cities": (25, 0, 4, 4, 4, 4), "Free delivery for everyone": (0, 15, 4, 4, 4, 4), "One store in the weaker cities": (25, 0, 4, 1, 1, 4)}
CITIES = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]


def planner():
    st.title("Simulate a business decision")
    st.write("Change the fee, the costs or the number of stores and see the night result over 8 weeks. It starts from how customers who paid the ₹25 fee behaved.")
    S = st.session_state
    def load():
        if S.get("preset"):
            fee, lift, *n = PRESETS[S.preset]; S.update(fee=fee, lift=lift, rider=58, store=2300, goods=22, kept=90, **{f"n_{c}": v for c, v in zip(CITIES, n)})
    if "fee" not in S: S.preset = "Recommended plan"; load()
    st.pills("Start from", list(PRESETS), key="preset", on_change=load)
    a, b, c = st.columns(3)
    fee = a.slider("Delivery fee per order", 0, 50, step=5, format="₹%d", key="fee"); lift = a.slider("Change in night orders", -50, 70, step=1, format="%d%%", key="lift", help="Compared with customers paying the ₹25 fee. The free delivery test measured +15% on average.")
    rider = b.slider("Rider cost per order", 30, 80, step=1, format="₹%d", key="rider"); store = b.slider("Cost per store per night", 1000, 3500, step=50, format="₹%d", key="store")
    goods = c.slider("Margin on goods", 15, 30, step=1, format="%d%%", key="goods"); kept = c.slider("Orders kept where you close stores", 40, 100, step=5, format="%d%%", key="kept", help="A guess: this data can't show it.")
    e = out("experiment").set_index("metric").lift_pct.night_orders
    if fee < 25: st.caption(f"At ₹{fee}, the test suggests about {e * (25 - fee) / 25:+.0f}% orders. That is a straight line between the two fees tested, ₹0 and ₹25.")
    elif fee > 25: st.caption(f"No fee above ₹25 was tested, so the effect of ₹{fee} on orders is your own guess. Try a negative change in orders.")
    s, tot, res = out("simulator").set_index("city"), 0, []
    for box, city in zip(st.columns(4), CITIES):
        n = box.number_input(f"{city} night stores", 0, 4, key=f"n_{city}", help="0 pauses the city.")
        per = goods / 100 * s.net_per_order[city] + fee - rider - 7; o = s.orders[city] * (1 + lift / 100) * (kept / 100 if n < 4 else 1) if n else 0
        v = o * per - n * 56 * store; tot += v; need = store / per if per > 0 else None
        res.append(dict(City=city, Result=lakh(v) if n else "Paused", Orders=f"{o / 56 / n:.1f}" if n else "–", Need=f"{need:.1f}" if need else "Never", Verdict="Paused" if not n else "Makes money" if v > 0 else "Loses money"))
    x, y = st.columns([1, 2], gap="medium")
    x.metric("Night result over 8 weeks", lakh(tot), f"{lakh(tot - R['policy']['actual'])} against today".replace("−", "-"))
    with y: table(pd.DataFrame(res), Result="8-week result", Orders="Orders per store a night", Need="Needed to break even")
    st.html(ui.do("worth a pilot" if tot > 0 else "don't run this plan as it stands", ("If these assumptions hold, it makes money and beats closing nights completely." if tot > 0 else "Closing nights completely would cost less.") + (" But it needs more orders per store than any store has handled in one night so far (66)." if any(r["Orders"] != "–" and float(r["Orders"]) > 66 for r in res) else "")))
    st.caption("A simulation, not a measured result. Packaging stays at ₹7 an order, basket size stays the same, and refunds are left out.")


def customers():
    st.title("Who orders at night, and are they worth it?")
    g, rp, tw = out("segments"), out("replacement").set_index("measure"), out("repeat_by_group").iloc[0]
    st.subheader("Customer groups")
    st.write("Customers are grouped by their orders in the 8 weeks before launch: none (new or inactive), 1 to 3 (occasional), and 4 or more (regular).")
    a, b = st.columns(2)
    with a:
        k = pd.concat([g.assign(x="Night orders", l=g.orders_lift, lo=g.orders_lo, hi=g.orders_hi), g.assign(x="Night margin", l=g.margin_lift, lo=g.margin_lo, hi=g.margin_hi)])
        fig = px.scatter(k, x="l", y="segment", color="x", error_x=k.hi - k.l, error_x_minus=k.l - k.lo, title="What free delivery did in each group", labels={"l": "Change per user, %", "segment": ""}, color_discrete_map={"Night orders": NIGHT, "Night margin": DAY})
        fig.update_traces(marker_size=11); fig.add_vline(0, line_color=GREY); show(fig, 300)
    with b:
        k = g.melt("segment", ["day_orders", "night_orders"]); k["variable"] = k.variable.map({"day_orders": "Day", "night_orders": "Night"})
        show(px.bar(k, x="segment", y="value", color="variable", barmode="group", text=k.value.map("{:.2f}".format), title="Orders per customer, 8 weeks", labels={"value": "Orders", "segment": ""}, color_discrete_map=PAIR).update_traces(textposition="outside", cliponaxis=False), 300)
    table(pd.DataFrame(dict(Group=g.segment, Customers=g.customers.map("{:,}".format), Tried=g.tried_night_pct.map("{:.0f}%".format), Orders=g.orders_lift.map(pct), Margin=g.margin_lift.map(pct), Verdict="End free delivery")), Tried="Tried night delivery", Orders="Free delivery: orders", Margin="Free delivery: margin")
    st.html(ui.do("don't target free delivery at any customer group", f"New or inactive customers responded most ({pct(g.orders_lift[0], 0)} orders), but that is still far below the {X['break_even_lift_pct']:.0f}% needed. Margin fell in all three groups."))

    st.subheader("Do night orders replace day orders?")
    h = R["habit"]; d = pd.DataFrame([("Night customers", "8 weeks before", h["night_users_pre"]), ("Night customers", "8 weeks after", h["night_users_post"]), ("Everyone else", "8 weeks before", h["others_pre"]), ("Everyone else", "8 weeks after", h["others_post"])], columns=["who", "when", "n"])
    a, b = st.columns([3, 2])
    with a: show(px.bar(d, x="who", y="n", color="when", barmode="group", text=d.n.map("{:.2f}".format), title="Day orders per customer", labels={"n": "Day orders", "who": ""}, color_discrete_sequence=[GREY, NIGHT]).update_traces(textposition="outside", cliponaxis=False), 320)
    with b:
        st.write("**No sign of it.** If customers were only moving evening orders to midnight, day orders would fall as night orders rise.")
        table(pd.DataFrame([(n, f"{rp['diff'][m]:+.3f}", f"{rp.lo[m]:+.3f} to {rp.hi[m]:+.3f}") for m, n in (("night_orders", "Night"), ("day_orders", "All day"), ("evening_orders", "5 PM to midnight"))], columns=["Orders", "Change", "CI"]), Change="Extra per user", CI="95% range")
        st.caption(f"The table compares free delivery with paying customers. In the chart, night customers' day orders moved by {h['did']:.2f} against everyone else (95% range {h['lo']:.2f} to {h['hi']:.2f}).")
    st.html(ui.do("treat night orders as extra, but don't expect more by day", "We see no sign that night delivery takes orders from the day, or adds any. Each night store has to cover its own cost."))

    st.subheader("Do they come back, and what are they worth?")
    r = out("night_retention").set_index("experiment_group").came_back_pct
    table(pd.DataFrame([("Ordered at night 2 or more times", f"{tw.free:.1f}%", f"{tw.control:.1f}%"), ("New night customers back within 28 days", f"{r.free_delivery:.1f}%", f"{r.control:.1f}%"), ("Night margin per night customer, 8 weeks", rs(tw.free_value, 2), rs(tw.control_value, 2))], columns=["Measure", "Free", "Paid"]), Measure="Night customers", Free="Free delivery", Paid="Paying ₹25")
    st.html(ui.do("keep the paying customers", f"A few more customers repeat with free delivery ({tw.free:.0f}% against {tw.control:.0f}%), but each one is worth {rs(tw.control_value - tw.free_value)} less at night, before store cost."))

    st.subheader("Estimated customer value over 12 months")
    loss = st.slider("Customers lost every 8 weeks", 0, 30, 10, 5, format="%d%%", help="An assumption. Sixteen weeks of data is too short to measure it.")
    f = sum((1 - loss / 100) ** i for i in range(6)) + .5 * (1 - loss / 100) ** 6; v = g.assign(year=(g.day_value + g.night_value) * f)
    for box, x in zip(st.columns(3), v.itertuples()): box.metric(x.segment, rs(x.year), f"{rs(x.day_value + x.night_value)} in 8 weeks", delta_color="off", delta_arrow="off")
    st.caption("An estimate: contribution per customer after rider and packaging, before night store cost, repeated for 6.5 periods of 8 weeks with the loss rate above.")
    st.html(ui.do("spend on keeping regular customers first", f"A regular customer is worth about {(v.day_value[2] + v.night_value[2]) / (v.day_value[0] + v.night_value[0]):.1f} times a new or inactive one, and almost all of that comes from day orders."))


def places():
    st.title("Where and when should nights run?")
    hr = q("SELECT hr, city, count(*) n FROM orders WHERE is_night AND since_launch GROUP BY ALL ORDER BY 1"); clock = {0: "12 AM", 1: "1 AM", 2: "2 AM", 3: "3 AM"}; hr["when"] = hr.hr.map(clock)
    share = 100 * hr.groupby("hr").n.sum() / hr.n.sum()
    dy = q("SELECT dayname(order_date) d, isodow(order_date) i, city, count(*) / count(DISTINCT (store_id, order_date)) per FROM orders WHERE is_night AND since_launch GROUP BY ALL ORDER BY i"); need = R["policy"]["breakeven_fee"]
    a, b = st.columns(2); col = dict(zip(CITIES, [NIGHT, BAD, GREY, DAY]))
    with a: show(px.bar(hr, x="when", y="n", color="city", category_orders={"city": CITIES}, title="Night orders by hour", labels={"n": "Orders, 8 weeks", "when": "Hour starting"}, color_discrete_map=col))
    with b:
        fig = px.line(dy, x="d", y="per", color="city", category_orders={"city": CITIES}, markers=True, title="Orders per store by weekday", labels={"per": "Orders per store a night", "d": ""}, color_discrete_map=col); fig.update_xaxes(tickvals=dy.d.unique(), ticktext=[x[:3] for x in dy.d.unique()]); fig.update_yaxes(range=[0, 55])
        fig.add_hline(need, line_dash="dash", line_color="#c9ced5", annotation_text=f"{need:.0f} needed with the fee", annotation_position="bottom right"); show(fig)
    st.write(f"{share[0] + share[1]:.0f}% of night orders arrive before 2 AM, and only {share[3]:.0f}% after 3 AM. No weekday changes the picture: the weaker cities stay well below break-even on every one.")
    st.html(ui.do("find out what a store would cost if it closed at 2 or 3 AM", "The ₹2,300 a night is a single fixed cost, so shorter hours only help if staff and running costs fall too. Picking certain weekdays wouldn't rescue Gurugram or Hyderabad."))

    st.subheader("What to continue, change or stop")
    st.write("Each line follows a fixed rule. **Continue** if it makes money today, **change** if it makes money once the fee applies, and **pause or end** if it still loses money. Mumbai is the one exception, because it falls only just short.")
    s, g = out("city_scenarios").set_index("city"), out("segments")
    n = q("SELECT city, avg(margin) m FROM orders WHERE is_night AND since_launch GROUP BY 1").set_index("city").m; bd = q("SELECT hour_band b, avg(margin) m FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1").set_index("b").m
    why = {"Bengaluru": ("Change: charge the fee", f"{lakh(s.net_4_stores.Bengaluru)} over 8 weeks with the fee"), "Mumbai": ("Change: charge the fee", f"{lakh(s.net_4_stores.Mumbai)} with the fee, just short. Watch it")}
    rows = [("City at night", c, rs(n[c], 2), *why.get(c, ("Pause, then trial one store", f"{lakh(s.net_4_stores[c])} over 8 weeks even with the fee"))) for c in CITIES]
    rows += [("Time of day", b[3:], rs(m, 2), "Continue" if m > 0 else "Change: fee and fewer stores", "Makes money in every city" if m > 0 else "Loses money in every city today") for b, m in bd.items()]
    rows += [("Free delivery", "Free delivery: " + x.segment.lower(), pct(x.margin_lift), "End", f"Night margin per user fell (95% range {pct(x.margin_lo)} to {pct(x.margin_hi)})") for x in g.itertuples()]
    pick = st.segmented_control("Show", ["All", "City at night", "Time of day", "Free delivery"], default="All", label_visibility="collapsed")
    d = pd.DataFrame([(r[1] + " at night" if r[0] == "City at night" else r[1], r[3], r[2], r[4]) for r in rows if pick in (None, "All", r[0])], columns=["Item", "Action", "Now", "Why"])
    st.dataframe(d, hide_index=True, width="stretch", height=36 * len(d) + 38, column_config=dict(Now="Margin today, or change", Why=st.column_config.TextColumn(width="large")))


def weekly():
    st.title("Weekly report")
    w = q("SELECT week_no, count(*) n, sum(margin) total, avg(margin) m, avg(gmv) aov, 100*avg((delivered_minutes<=promised_minutes)::INT) ot, 100*sum(refund_gmv)/sum(gmv) rf FROM orders WHERE is_night AND since_launch GROUP BY 1 ORDER BY 1").set_index("week_no").join(out("weekly_lift").set_index("week_no")[["lift_pct", "lift_lo", "lift_hi"]]); w["lift_pct"] = w.lift_pct.round() + 0.0
    a, b = st.columns(2); wk = a.selectbox("Week", list(w.index)[:0:-1], format_func=lambda i: f"Week {i}"); old = b.selectbox("Compare with", [i for i in w.index if i != wk], index=[i for i in w.index if i != wk].index(wk - 1), format_func=lambda i: f"Week {i}")
    x, y = w.loc[wk], w.loc[old]; dates = q("SELECT min(order_date) a, max(order_date) b FROM orders WHERE week_no=?", [int(wk)]).iloc[0]; span = f"{dates.a:%d %b} to {dates.b:%d %b %Y}"
    items = [("Night orders", f"{x.n:,.0f}", f"{x.n - y.n:+,.0f}", "normal"), ("Night result", lakh(x.total), lakh(x.total - y.total), "normal"), ("Margin per order", rs(x.m, 2), rs(x.m - y.m, 2), "normal"), ("On time", f"{x.ot:.1f}%", f"{x.ot - y.ot:+.1f} points", "normal"), ("Refund rate", f"{x.rf:.2f}%", f"{x.rf - y.rf:+.2f} points", "inverse"), ("Free delivery lift", f"{x.lift_pct:.0f}%", f"{x.lift_pct - y.lift_pct:+.0f} points", "off")]
    for box, (l, v, d, c) in zip(st.columns(6), items): box.metric(l, v, d.replace("−", "-"), delta_color=c)  # Streamlit only reads "-" as a fall
    chg = 100 * (x.n / y.n - 1); big = abs(x.n - y.n) > 1.96 * (x.n + y.n) ** .5
    found = [f"Nights lost {lakh(-x.total)} in week {wk}, {'more' if x.total < y.total else 'less'} than in week {old} ({lakh(-y.total)}).", f"Night orders {'rose' if chg > 0 else 'fell'} {abs(chg):.1f}% against week {old}. " + ("That is more than normal week-to-week variation." if big else "That is within normal week-to-week variation."),
        f"Free delivery's lift was {x.lift_pct:.0f}%, against {X['break_even_lift_pct']:.0f}% needed to pay for itself. " + ("It is clearly above zero." if x.lift_lo > 0 else "It could be zero."), f"Stores averaged {x.n / 16 / 7:.0f} orders a night and need {R['policy']['breakeven_now']:.0f} to break even today."]
    act = ("end free delivery and charge the fee", "Free delivery didn't come close to paying for itself this week.")
    st.subheader("What stands out"); st.markdown("\n".join(f"- {i}" for i in found)); st.html(ui.do(*act))
    rows = "".join(f"<tr><td>{l}</td><td>{v}</td><td>{d}</td></tr>" for l, v, d, _ in items)
    doc = f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Night Owl, week {wk}</title><style>body{{font:16px/1.5 system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 16px;color:#222}}table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;padding:6px 8px;border-bottom:1px solid #ddd}}</style><h1>Night Owl: week {wk}</h1><p>{span}. Compared with week {old}.</p><table><tr><th>Measure</th><th>Week {wk}</th><th>Change</th></tr>{rows}</table><h2>What stands out</h2><ul>{''.join(f'<li>{i}</li>' for i in found)}</ul><h2>Decision</h2><p><b>{act[0].capitalize()}.</b> {act[1]}</p></html>"
    st.download_button(f"Download the week {wk} report", doc, f"night-owl-week-{wk}.html", "text/html", icon=":material/download:")
    st.caption(f"Week {wk} ran from {span}. The report opens in any browser, where you can print it or save it as a PDF. These findings follow fixed rules, not an AI model.")

    st.subheader("Alerts: unusual days")
    o = out("unusual_days"); nm = {"day_orders": "Day orders", "night_orders": "Night orders", "night_refund_rate": "Night refund rate"}; unit = lambda m, v: f"{v:.1f}%" if m == "night_refund_rate" else f"{v:,.0f}"
    table(pd.DataFrame([(f"{pd.Timestamp(r.date):%d %b %Y}", nm[r.measure], unit(r.measure, r.value), unit(r.measure, r.usual), "Unusually high" if r.score > 0 else "Unusually low") for r in o.itertuples()], columns=["Date", "Measure", "Value", "Usual", "Alert"]), Value="That day", Usual="Usual (last 14 days)")
    st.caption(f"Each day is compared with the 14 days before it, across orders, night margin, on-time and refund rates. {len(o)} of {o.checks[0]} checks stood out, and a few would by chance.")
    st.html(ui.do("look into 19 November, and don't change the plan for the others", "Night orders were 13% below usual that day, the clearest alert. Night margin and on-time rates had no unusual days."))

    st.subheader("Night orders for the next 4 weeks")
    f = out("forecast"); f["ds"] = pd.to_datetime(f.ds); y = q("SELECT order_date ds, count(*) y FROM orders WHERE is_night AND since_launch GROUP BY 1 ORDER BY 1")
    fig = go.Figure([go.Scatter(x=y.ds, y=y.y, name="Actual", line_color=NIGHT), go.Scatter(x=f.ds, y=f.hi, showlegend=False, line_width=0, hoverinfo="skip"), go.Scatter(x=f.ds, y=f.lo, fill="tonexty", fillcolor="rgba(207,220,78,.16)", line_width=0, name="95% range"), go.Scatter(x=f.ds, y=f.forecast, name="Forecast", line_color=DAY)])
    fig.update_yaxes(rangemode="tozero", title="Night orders per day"); show(fig)
    st.write(f"About {R['forecast']['weekly_totals'][0]:,.0f} a week if nothing changes. A 14-day average beat two more complex models on the last two weeks, with 2.9% average error. Ending free delivery would lower this.")
    st.html(ui.do("plan staffing for flat demand, not growth", "Night orders have levelled off, so waiting for growth won't fix the loss. Expect fewer orders once the fee applies."))


EX = {"Which stores lose the most at night?": "SELECT store_id, city, round(avg(margin),2) AS margin_per_order, count(*) AS orders FROM orders WHERE is_night AND since_launch GROUP BY ALL ORDER BY 3 LIMIT 5",
      "Which weekday has the most night orders?": "SELECT dayname(order_date) AS weekday, count(*) AS night_orders FROM orders WHERE is_night AND since_launch GROUP BY 1 ORDER BY 2 DESC",
      "Do promo codes hurt night margin?": "SELECT coalesce(promo_code,'No code') AS promo, count(*) AS orders, round(avg(margin),2) AS margin_per_order FROM orders WHERE is_night AND since_launch GROUP BY 1 ORDER BY 3",
      "How late are late night orders?": "SELECT round(avg(delivered_minutes-promised_minutes),1) AS avg_minutes_late, count(*) AS late_orders FROM orders WHERE is_night AND since_launch AND delivered_minutes>promised_minutes"}


def ask():
    st.title("Ask the data")
    llm = st.secrets.get("llm", {}) if st.secrets.load_if_toml_exists() else {}
    st.write("Pick a question, or type your own." if llm else "Pick a question, or type a SELECT query on the `orders` table. Plain-English questions need a model key in the app's secrets.")
    ex = st.pills("Ready-made questions", list(EX), label_visibility="collapsed")
    own = st.text_input("Your question", placeholder="Which city has the worst night margin?" if llm else "SELECT city, avg(margin) FROM orders WHERE is_night GROUP BY 1")
    if not (own or ex): return
    try:
        sql = own or EX[ex]
        if llm and not re.match(r"\s*(select|with)\b", sql, re.I):
            schema = ", ".join(f"{r.column_name} {r.column_type}" for r in q("DESCRIBE orders").itertuples())
            prompt = (f"Write one DuckDB SELECT for table orders({schema}). One row = one cleaned delivered order. is_night = 00:00-04:00 IST. since_launch = night delivery live. "
                      "margin already includes store_cost. Refund rate = sum(refund_gmv)/sum(gmv). Reply with SQL only.\nQuestion: " + sql)
            req = urllib.request.Request(llm["base_url"].rstrip("/") + "/chat/completions", method="POST", data=json.dumps({"model": llm["model"], "messages": [{"role": "user", "content": prompt}]}).encode(),
                headers={"Authorization": "Bearer " + llm["api_key"], "Content-Type": "application/json", "User-Agent": "night-owl"})
            sql = json.load(urllib.request.urlopen(req, timeout=40))["choices"][0]["message"]["content"]
            sql = re.sub(r"^```\w*|```$", "", sql.strip(), flags=re.M).strip()
        sql = sql.strip().rstrip(";")
        if ";" in sql or not re.match(r"(select|with)\b", sql, re.I): raise ValueError("only a single SELECT query is allowed.")
        table(q(f"SELECT * FROM ({sql}) LIMIT 500")); st.code(sql, "sql"); st.caption("Check the query before you rely on the answer.")
    except Exception as e:
        st.error(f"That query didn't run: {e}")


P = lambda f, t, i, **k: st.Page(f, title=t, icon=f":material/{i}:", **k)
PG = {f.__name__: P(f, t, i, **k) for f, t, i, k in [(decision, "Decision", "gavel", {"default": True}), (economics, "Unit economics", "payments", {}), (experiment, "Experiment", "science", {}), (answers, "12 answers", "checklist", {}), (quality, "Data quality", "cleaning_services", {}),
    (customers, "Customers", "group", {}), (places, "Cities and hours", "map", {}), (weekly, "Weekly report", "summarize", {}), (explore, "Explore", "query_stats", {}), (planner, "Simulator", "tune", {}), (ask, "Ask the data", "chat", {})]}
st.navigation({"": [PG["decision"]], "Evidence": [PG[k] for k in ("economics", "experiment", "customers", "places", "answers", "quality")], "Tools": [PG[k] for k in ("planner", "weekly", "explore", "ask")]}, position="top").run()
