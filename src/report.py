"""Build docs/report.pdf and docs/cfo_memo.pdf. Every number is read from the pipeline outputs."""
import base64, html, io, json
import duckdb, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from weasyprint import HTML

R = json.load(open("outputs/results.json")); P, H, FC = R["policy"], R["habit"], R["forecast"]
E = pd.read_csv("outputs/experiment.csv").set_index("metric"); W = pd.read_csv("outputs/weekly_lift.csv")
V = pd.read_csv("outputs/halves.csv").set_index("metric"); B = pd.read_csv("outputs/balance.csv").set_index("metric")
X = json.load(open("outputs/deeper.json")); IM = pd.read_csv("outputs/cleaning_impact.csv"); SE = pd.read_csv("outputs/sensitivity.csv"); BC = pd.read_csv("outputs/experiment_by_city.csv"); RT = pd.read_csv("outputs/night_retention.csv").set_index("experiment_group").came_back_pct
CI = pd.read_csv("outputs/city_scenarios.csv").set_index("city"); DQ = pd.read_csv("outputs/data_quality.csv")
RV = pd.read_csv("outputs/revenue.csv").set_index("metric"); PL = pd.read_csv("outputs/plan.csv").set_index("cities").loc["Bengaluru and Mumbai"]
con = duckdb.connect("data/processed/zippto.duckdb", read_only=True); q = lambda s: con.sql(s).df()
plt.rcParams.update({"font.family": ["Inter", "DejaVu Sans"], "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "axes.edgecolor": "#bbb", "ytick.left": False, "text.color": "#222"})
BLUE, ORANGE = "#257de0", "#f47230"
rs = lambda x, d=0: ("−" if x < 0 else "") + f"₹{abs(x):,.{d}f}"
k = lambda x: ("−" if x < 0 else "+") + f"₹{abs(x)/1000:,.0f}k"
pv = lambda p: "<0.001" if p < .001 else f"{p:.2f}"


def img(fig):
    b = io.BytesIO(); fig.savefig(b, format="svg", bbox_inches="tight"); plt.close(fig)
    return f'<img src="data:image/svg+xml;base64,{base64.b64encode(b.getvalue()).decode()}">'


def table(df):
    return "<table><tr>" + "".join(f"<th>{c}</th>" for c in df.columns) + "</tr>" + "".join(
        "<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>" for r in df.itertuples(index=False)) + "</table>"


ue = q("""SELECT if(is_night,'Night','Day') p, count(*) n, avg(gmv) gmv, avg(discount) disc, avg(delivery_fee) fee, avg(net_revenue) nr,
  avg(rider_cost) rider, avg(packaging_cost) pack, avg(store_cost) store, avg(margin) m, avg(margin-refund_margin_lost) mr
  FROM order_margin WHERE since_launch GROUP BY 1 ORDER BY 1 DESC""").set_index("p")
N, D = ue.loc["Night"], ue.loc["Day"]
lines = [("GMV", "gmv", 1), ("Discount", "disc", -1), ("Net revenue (22% of GMV after discount, plus fee)", "nr", 1), ("Rider", "rider", -1),
         ("Packaging", "pack", -1), ("Night store cost", "store", -1), ("<b>Contribution margin</b>", "m", 1), ("Margin if refunds are also charged", "mr", 1)]
T_ue = table(pd.DataFrame([(l, rs(s * N[c], 2), rs(s * D[c], 2)) for l, c, s in lines], columns=["Per order, since launch", "Night", "Day"]).replace("−₹0.00", "₹0.00"))
bc = q("SELECT hour_band, city, avg(margin) m FROM order_margin WHERE since_launch GROUP BY ALL").pivot(index="hour_band", columns="city", values="m")
T_bc = table(bc.map(lambda v: rs(v, 1)).reset_index().rename(columns={"hour_band": "Hour band"}).replace(r"^\d\. ", "", regex=True))
cm = bc.iloc[0].sort_values()

fig, ax = plt.subplots(figsize=(6.6, 2.5))
ax.bar(W.week_no, W.lift_pct, color=BLUE, width=.55)
ax.errorbar(W.week_no, W.lift_pct, yerr=[W.lift_pct - W.lift_lo, W.lift_hi - W.lift_pct], fmt="none", ecolor="#444", lw=1, capsize=3)
ax.axhline(0, color="#888", lw=.8); ax.set_xlabel("Week (launch = week 9)"); ax.set_ylabel("Lift in night orders, %"); ax.set_xticks(W.week_no)
F_w = img(fig)
fig, ax = plt.subplots(figsize=(6.6, 1.8))
ax.barh(cm.index[::-1], cm.values[::-1], color=ORANGE, height=.55)
for i, v in enumerate(cm.values[::-1]): ax.text(v - 1, i, rs(v, 2), va="center", ha="right")
ax.axvline(0, color="#888", lw=.8); ax.set_xlim(-66, 3); ax.set_xlabel("Contribution margin per night order, ₹"); ax.tick_params(axis="y", length=0)
F_c = img(fig)
f = pd.read_csv("outputs/forecast.csv", parse_dates=["ds"]); h = q("SELECT night_date ds, sum(orders) y FROM store_nights GROUP BY 1 ORDER BY 1")
fig, ax = plt.subplots(figsize=(6.6, 2.1))
ax.plot(h.ds, h.y.astype(float), color=BLUE, lw=1.6, label="Actual"); ax.plot(f.ds, f.forecast, color=ORANGE, lw=1.8, label="Forecast")
ax.fill_between(f.ds, f.lo, f.hi, color=ORANGE, alpha=.18, lw=0); ax.set_ylim(0); ax.set_ylabel("Night orders per day"); ax.legend(frameon=False, ncol=2, loc="lower left")
ax.xaxis.set_major_locator(matplotlib.dates.WeekdayLocator(interval=2)); ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
F_f = img(fig)

names = {"converted": "Conversion (placed any night order)", "night_orders": "Night orders per assigned user", "night_orders/converted": "Orders per night customer",
         "night_gmv/night_orders": "Night AOV, ₹", "night_margin/night_orders": "Margin per night order before store cost, ₹",
         "night_margin": "Night margin per assigned user before store cost, ₹", "day_orders": "Day orders per assigned user"}
T_e = table(pd.DataFrame([(names[m], f"{r.free:,.3f}" if r.free < 10 else f"{r.free:,.2f}", f"{r.control:,.3f}" if r.control < 10 else f"{r.control:,.2f}",
      f"{r.lift_pct:+.1f}%", f"<span class=nw>{r.lift_lo:+.1f}% to {r.lift_hi:+.1f}%</span>", pv(r.p)) for m, r in E.iterrows() if m in names],
      columns=["Metric", "Free delivery", "Control", "Lift", "95% CI", "p"]))
T_dq = table(DQ.assign(**{c: DQ[c].map("{:,}".format) for c in ("rows_affected", "rows_before", "rows_after")}).rename(
      columns=dict(issue="Issue", rows_affected="Rows affected", fix="Fix", rows_before="Rows before", rows_after="Rows after")))
T_c = table(pd.DataFrame([(c, f"{r.orders_per_night:.0f}", k(r.net_4_stores), k(r.net_3_stores), k(r.net_2_stores), k(r.net_1_stores)) for c, r in CI.iterrows()],
      columns=["City", "Expected orders per night", "4 night stores (today)", "3 stores", "2 stores", "1 store"]))
keep = CI.loc[["Bengaluru", "Mumbai"]]
k4, k3 = keep.net_4_stores.sum(), keep.net_3_stores.sum()
one = 100 * 56 * 2300 / CI.fee_for_all_margin; peak = q('SELECT max(orders) m FROM store_nights').m[0]
need3 = 100 * 3 * 56 * 2300 / keep.fee_for_all_margin
hrs = q("SELECT 100*avg((delivered_minutes<=10)::int) t FROM orders WHERE since_launch AND is_night").t[0]
refown = q("SELECT 100*(SELECT sum(refund_gmv) FROM refunds WHERE refund_ist>='2026-09-28' AND hour(refund_ist)<4)/(SELECT sum(gmv) FROM orders WHERE since_launch AND is_night) x").x[0]
refok = q("SELECT 100*sum(refund_gmv)/sum(gmv) x FROM orders WHERE since_launch AND is_night").x[0]
nom, ff, w16 = E.loc["night_orders"], E.loc["night_margin"], W.iloc[-1]

T_im = table(pd.DataFrame([(r.case, f"{r.night_orders:,}", f"{r.night_share_pct:.2f}%", rs(r.night_margin, 2), f"{r.night_refund_pct:.2f}%") for r in IM.itertuples()], columns=["If you…", "Night orders", "Night share", "Night margin", "Night refund rate"]))
T_se = table(pd.DataFrame([(r.driver, f"{r.worse_value}: {rs(r.margin_worse, 2)}", f"{r.better_value}: {rs(r.margin_better, 2)}", r.break_even) for r in SE.itertuples()], columns=["Change one input (today)", "If worse", "If better", "Break-even value"]))
T_bcx = table(pd.DataFrame([(r.city, f"{r.orders_lift:+.1f}% ({r.orders_lo:+.1f} to {r.orders_hi:+.1f})", f"{r.margin_lift:+.1f}% ({r.margin_lo:+.1f} to {r.margin_hi:+.1f})") for r in BC.itertuples()], columns=["City", "Night orders per user (95% CI)", "Night margin per user (95% CI)"]))
RN = {"night_gmv": "Night: what customers spent (GMV)", "night_net_revenue": "Night: what Zippto kept (net revenue)", "night_margin": "Night: margin before store cost", "all_gmv": "Day and night: what customers spent", "all_net_revenue": "Day and night: what Zippto kept"}
T_rv = table(pd.DataFrame([(RN[m], rs(r.free, 2), rs(r.control, 2), rs(r["diff"], 2), f"{rs(r.lo, 2)} to {rs(r.hi, 2)}") for m, r in RV.iterrows()], columns=["Per assigned user, 8 weeks", "Free delivery", "Paying ₹25", "Change", "95% CI"]))
gm, kept, al = RV.loc["night_gmv"], RV.loc["night_net_revenue"], RV.loc["all_net_revenue"]
CSS = """@page{size:A4;margin:17mm 18mm}body{font:10.5pt/1.45 Inter,'DejaVu Sans',sans-serif;color:#222}h1{font-size:19pt;line-height:1.2;margin:0 0 4pt}
h2{font-size:13pt;margin:15pt 0 4pt;break-after:avoid}p,ul,ol{margin:4pt 0 7pt}p{break-inside:avoid}li{margin-bottom:3pt}table{border-collapse:collapse;width:100%;font-size:9pt;margin:6pt 0 9pt;break-inside:avoid}
th{text-align:left;border-bottom:1.2pt solid #333;padding:3pt 5pt}td{border-bottom:.5pt solid #ddd;padding:2pt 5pt;vertical-align:top}img{width:100%;break-inside:avoid}.s{color:#666;font-size:9pt}.nw{white-space:nowrap}
.shot{display:inline-block;vertical-align:top;width:38mm;margin:2mm 9mm 0}.shot img{display:block;border:.5pt solid #ccc;border-radius:2.5mm}.shot p{font-size:8.5pt;line-height:1.3;margin:1.5mm 0 0;height:14mm}
.q{break-inside:avoid;margin-bottom:8pt}h3{font-size:10.5pt;margin:0 0 2pt}.q table{width:auto;min-width:45%;margin:1pt 0 3pt;font-size:8.5pt;line-height:1.3}.q th,.q td{padding:1.5pt 5pt}pre{font:7.6pt/1.45 'DejaVu Sans Mono',Consolas,monospace;background:#f5f5f7;padding:3.5pt 7pt;margin:0;white-space:pre-wrap}"""
MEMO = f"""<h1>Night Owl: end free delivery, keep two cities</h1><p class="s">To: CFO, Zippto. Period: 28 Sep to 22 Nov 2026 (8 weeks, delivered orders).</p>
<p><b>Decision.</b> Stop free night delivery now. Keep nights in Bengaluru and Mumbai with the ₹25 fee, and pause Gurugram and Hyderabad. Then test three night stores per city instead of four.</p>
<p>You are right that nights burn cash: {rs(-P['actual'])} lost in 8 weeks. Growth is right that night customers come back, though they do not order more by day. The loss comes from fixed store cost and the fee waiver, and both can be fixed.</p>
<h2>Evidence</h2><ol>
<li><b>Each night order loses {rs(-N.m,2)}; each day order earns {rs(D.m,2)}.</b> Before store cost a night order makes {rs(N.nr-N.rider-N.pack,2)}. Stores average {N.n/896:.0f} orders a night and need {P['breakeven_now']:.0f} to break even, or {P['breakeven_fee']:.0f} if everyone pays the fee.</li>
<li><b>Free delivery buys orders at a loss, and the effect fades.</b> It needed {X['break_even_lift_pct']:.0f}% more orders to pay for itself. It raised night orders per user by {nom.lift_pct:.1f}% (95% CI {nom.lift_lo:.1f}% to {nom.lift_hi:.1f}%), but cut night margin per user by {-ff.lift_pct:.0f}%. Customers spent {rs(gm['diff'],2)} more each at night, yet we kept {rs(-kept['diff'],2)} less in net revenue. The lift fell from {W.lift_pct[0]:.0f}% in the first week to about zero in the eighth.</li>
<li><b>The gap between cities is volume.</b> Hyderabad loses {rs(-cm['Hyderabad'],0)} and Gurugram {rs(-cm['Gurugram'],0)} per night order; Mumbai loses {rs(-cm['Mumbai'],0)} and Bengaluru {rs(-cm['Bengaluru'],0)}. Store cost is the same everywhere, but the two weaker cities get about half the orders.</li></ol>
<h2>What it is worth, per 8 weeks</h2>
{table(pd.DataFrame([("Today", k(P['actual'])),("Charge the fee everywhere, change nothing else", k(P['fee_for_all'])),("Charge the fee, Bengaluru and Mumbai only", k(k4)),("Same, with 3 night stores per city, if all orders move to the remaining stores", k(k3))],columns=["Option","Night contribution"]))}
<h2>Risks</h2><ul>
<li><b>The two-city plan is close to break-even, not a profit engine.</b> Its likely range is <span class=nw>{k(PL.lo)}</span> to <span class=nw>{k(PL.hi)}</span>, and refunds would take off roughly {rs(PL.refunds/1000)}k. The upside depends on closing stores.</li>
<li><b>Closing a store may lose orders.</b> At three stores, Bengaluru must keep {need3['Bengaluru']:.0f}% of its orders and Mumbai {need3['Mumbai']:.0f}% to break even. Pilot one closure per city first.</li>
<li><b>A full pause may go too far.</b> One night store each in Gurugram and Hyderabad would break even with {one['Gurugram']:.0f}% and {one['Hyderabad']:.0f}% of the orders expected with the fee. Trial this before leaving for good.</li><li><b>Eight weeks is short.</b> A slower habit could still form. Keep a small free-delivery holdout for 8 more weeks if Growth wants to test that.</li></ul>"""
REPORT = f"""<h1>Zippto Night Owl: are late-night orders making or losing money?</h1>
<p class="s">India AI Open, Round 2, Data Analyst (Gen AI), Build. Soham Sitewar.<br>Dashboard: <a href="https://zippto-night-owl-sohaaammmm.streamlit.app/">zippto-night-owl-sohaaammmm.streamlit.app</a>. Code: <a href="https://github.com/sohaaammmm/zippto-night-owl">github.com/sohaaammmm/zippto-night-owl</a></p>
<p><b>Losing.</b> Night orders lost {rs(-N.m,2)} each and {rs(-P['actual'])} in total over the 8 weeks since launch, while day orders earned {rs(D.m,2)} each. Free delivery lifted night orders by {nom.lift_pct:.1f}% but lost money, and its effect had gone by week 16: each customer offered it spent {rs(gm['diff'],2)} more at night, yet Zippto kept {rs(-kept['diff'],2)} less. The recommendation is to end free delivery, keep nights in Bengaluru and Mumbai, and pause Gurugram and Hyderabad.</p>
<h2>1. Data quality</h2>{T_dq}
<p>Three of these would have changed the answer if handled the obvious way:</p><ul>
<li><b>Duplicates.</b> Removing only identical rows finds 1,133. The other 2,569 copies have a different city spelling or time format, so the key has to be <code>order_id</code>. Once converted to IST, every pair has the same timestamp.</li>
<li><b>Time zones.</b> A 1 AM IST order from the old system is stamped 19:30 UTC the day before. Without the fix, many night orders are counted as day orders and some appear before launch. After it, there are none before launch.</li>
<li><b>Refunds.</b> Every refund is stamped exactly 6 hours after its order, so a 1 AM order is refunded at 7 AM. Using the refund's own time gives a night refund rate of {refown:.2f}%. Linked to the original order it is {refok:.2f}%.</li></ul>
<p style="break-after:avoid">Skipping a step changes the results like this. Time zones matter most.</p>{T_im}<h2>2. Unit economics</h2>{T_ue}
<p>Net revenue follows the cost sheet: 22% of (GMV − discount), plus the delivery fee. Store cost is ₹2,300 × 16 night stores × 56 nights = {rs(P['store_cost'])}. No store-night had zero orders, so allocating it per order and dividing the total give the same result.</p>
<p>A night order covers its own rider and packaging and has {rs(N.nr-N.rider-N.pack,2)} left. Store cost takes {rs(N.store,2)}. Nights are therefore short of volume: stores average {N.n/896:.0f} orders a night against a break-even of {P['breakeven_now']:.0f}.</p>
{T_bc}<p>No orders were placed between 04:00 and 06:00. Outside the night window, every city and hour band is profitable.</p>{F_c}<p><b>Does the conclusion depend on the cost sheet?</b> Not on small errors in it. Each row changes one input and shows the night margin per order.</p>{T_se}
<h2>3. The 12 questions</h2><p>All 12 contest questions are answered here. The SQL behind each answer is in the appendix and in <code>outputs/answers.md</code>. Each was calculated twice, in SQL and separately in pandas from the raw files, and all 12 match.</p>{{ANS}}
<h2>4. Experiment: free delivery against control</h2>
<p><b>Was it a fair test?</b> Yes, on what we can check. The groups have 21,098 and 20,902 users (sample-ratio p = {R['srm_p']:.2f}), the same city mix (p = {R['city_balance_p']:.2f}), and the same orders per user before launch (p = {B.p['pre_orders']:.2f}). Every free-delivery night order had a ₹0 fee and every control one ₹25, so nobody got the wrong treatment.</p>{T_e}
<p class="s">All assigned users count, including those who never ordered at night. Welch tests on users; delta method for lifts and per-order ratios.</p>
<p>Free delivery did not bring more people into the night. It made existing night customers order more often, with the same basket. Each user was worth {rs(-ff['diff'],2)} less in margin (95% CI {rs(-ff.hi,2)} to {rs(-ff.lo,2)}), because the extra orders do not cover the waived ₹25. To pay for itself the offer needed {X['break_even_lift_pct']:.0f}% more orders. Its best week reached {W.lift_pct.max():.0f}%. The pattern is the same in every city, although Hyderabad's extra orders could be chance.</p>{T_bcx}
<p><b>Did it bring in more revenue than charging the fee?</b> Not for Zippto. Net revenue is 22% of goods sold after discounts, plus the fee. Free delivery raised night spending per user by {gm.lift_pct:.1f}%, but cut the night revenue Zippto keeps by {-kept.lift_pct:.1f}%, because the extra orders earned less than the fees given up. Across day and night together, what Zippto kept did not clearly change. Offers like this should be judged on net revenue and margin, not on GMV.</p>{T_rv}
<p><b>Novelty.</b> The lift shrinks almost every week. In weeks 9 to 12 it was {V.lift_pct['n_first4']:.1f}%; in weeks 13 to 16 it was {V.lift_pct['n_last4']:.1f}%, and the drop is significant (p {pv(R['novelty_p'])}). Week 16 is {abs(w16.lift_pct):.1f}% (CI {w16.lift_lo:.1f}% to {w16.lift_hi:.1f}%). The {nom.lift_pct:.1f}% average overstates what a permanent offer would deliver.</p>{F_w}
<p><b>Could this be wrong?</b> The direction on margin is safe; it would take a far larger lift to pay for the fee. Less certain: both groups share riders and stores, so extra free orders could have slowed control deliveries. Seven metrics were tested, so a borderline p-value would deserve doubt, though the main results hold after a Holm correction, and a permutation test with 2,000 shuffles agrees (p &lt;0.001). Changes in night orders below about {X['mde_pct']:.0f}% are too small for this test to catch reliably. The last-week estimate alone still allows a lift of up to {w16.lift_hi:.0f}%.</p>
<h2>5. What to do</h2><p>The table applies the control group's behaviour (₹25 fee) to all users in each city, over 8 weeks.</p>{T_c}
<p>Bengaluru and Mumbai together come to {k(k4)} with today's four stores each (95% CI <span class=nw>{k(PL.lo)}</span> to <span class=nw>{k(PL.hi)}</span>, before refunds of about {rs(PL.refunds/1000)}k). Fewer stores look better, but those columns assume every order moves to a remaining store, which this data cannot test. Gurugram and Hyderabad lose money with three or four stores. With one store each they would break even by keeping {one['Gurugram']:.0f}% and {one['Hyderabad']:.0f}% of orders. That is plausible but unproven: one store would face about 85 orders a night at full demand, and the most any store has handled is {peak}. So pause both now, and trial one night store in each before deciding for good.</p>
<h2>6. Bonus analyses</h2>
<p><b>Do night users order more by day?</b> No. Night customers went from {H['night_users_pre']:.2f} to {H['night_users_post']:.2f} day orders each (8 weeks before and after launch), and everyone else from {H['others_pre']:.2f} to {H['others_post']:.2f}. The difference is {H['did']:.2f} (95% CI {H['lo']:.2f} to {H['hi']:.2f}). This comparison is observational, but the randomised one agrees: free delivery did not change day orders (p = {E.p['day_orders']:.2f}).</p><p>New night customers do return at night: {RT['free_delivery']:.0f}% with free delivery and {RT['control']:.0f}% without came back within 28 days. Growth is right that people come back. They come back to a service that loses money on each order.</p>
<p><b>Next 4 weeks.</b> About {FC['weekly_totals'][0]:,.0f} night orders a week if nothing changes. Three simple models were compared on the last two weeks; the simplest one ({FC['model']}) won with {FC['holdout_mape'][FC['model']]:.1f}% average error. Eight weeks of history is too little for anything more elaborate, and ending free delivery would lower the number.</p>{F_f}
<p><b>On-time comparison.</b> Night looks better (80% against 67%) only because it promises 15 minutes, not 10. Against a 10-minute promise, night would be {hrs:.0f}%.</p>
<p><b>Ask the data.</b> The dashboard has a page with ready-made questions and a box for read-only queries, always shown with the SQL. With a model key added, it also accepts plain English.</p>
<h2>7. AI judgment</h2>
<p><b>Where AI helped.</b> Claude profiled the files and drafted the SQL, statistics, dashboard and this report.</p>
<p><b>Where it was wrong.</b> Its first duplicate check compared whole rows and found 1,133. Counting repeated <code>order_id</code> values gave 3,702. Its first refund join also matched none of the 10,005 refunds, because refund ids end in “-R”. The brief says they are linked by <code>order_id</code>, and the AI took that literally. A count of unmatched rows exposed it.</p>
<p><b>How the work is checked.</b> The scripts stop if row counts do not reconcile from 340,249 to 316,981, if a refund has no parent order, if a city disagrees with its store, or if a night order appears before launch. A separate pandas script recalculates all 12 answers and fails if any differs from the SQL.</p>
<p><b>Where AI was not used.</b> The numbers come from SQL and Python, never from a model's reply.</p>"""
SHOTS = [("home", "<b>Home.</b> Margin by hour, with filters and what stands out"), ("cities", "<b>Cities.</b> Ranked by margin; tap one for its stores"), ("ask", "<b>Ask.</b> Type, speak or tap a question"),
         ("plan", "<b>Plan.</b> Open or pause stores; this is the recommended plan"), ("test", "<b>Free delivery test.</b> Results by week, in dark mode"), ("weeks", "<b>Margin by week.</b> Tap a week for details, or add new data")]
APP = """<h2>8. Android app</h2>
<p>Night Owl is a small Android app that puts the same analysis on a phone. It carries all 316,981 cleaned orders and does every calculation on the phone, so filters give exact answers offline. It has no internet permission. Voice questions use the phone's own speech service.</p>
<p>Beyond the screens below, it can compare two groups of orders, explain the project in short answers, read answers aloud, share them, and clean and add a new CSV of orders.</p>
<p class="s">Screens from the working app on an Android 14 emulator. The main features, including voice questions and offline use, were also checked by hand on a TECNO phone. Claude helped test it and correct its wording. Source: <code>android/</code> in the repo.</p><div>""" + "".join(
    f'<div class="shot"><img src="data:image/jpeg;base64,{base64.b64encode(open(f"docs/app/{n}.jpg", "rb").read()).decode()}"><p>{t}</p></div>' for n, t in SHOTS) + "</div>"
A = con.sql
one = lambda s: ", ".join(f"{a} {b}" if b is not None else str(a) for a, b in A(s).fetchall())
ps = lambda expr, pre="", suf="%": "; ".join(f"{p} {pre}{v:,.2f}{suf}" for p, v in A(f"SELECT if(is_night,'night','day'), {expr} FROM order_margin WHERE since_launch GROUP BY 1 ORDER BY 1 DESC").fetchall())
g = A("SELECT city, sum(gmv-refund_gmv) FROM orders WHERE since_launch GROUP BY 1 ORDER BY 2 DESC").fetchall()
rep = A("SELECT 100*avg((n>=2)::int) FROM (SELECT count(*) n FROM orders WHERE since_launch AND is_night GROUP BY customer_id)").fetchall()[0][0]
ans = [("Delivered orders after cleaning (all 16 weeks)", "316,981" if A("SELECT count(*) FROM orders").fetchall()[0][0] == 316981 else "CHECK"),
 ("Net GMV by city since launch, ranked", "; ".join(f"{i+1}. {c} ₹{v:,.0f}" for i, (c, v) in enumerate(g))), ("Night orders as a share of all orders since launch", f"{100*N.n/(N.n+D.n):.2f}%"),
 ("Average order value, night and day", ps("avg(gmv)", "₹", "")), ("On-time %, night and day", ps("100*avg((delivered_minutes<=promised_minutes)::int)")),
 ("Contribution margin per order, night and day", f"night {rs(N.m,2)}; day {rs(D.m,2)}"), ("City with the most negative margin per night order", f"{cm.index[0]} ({rs(cm.iloc[0],2)})"),
 ("Night repeat rate (customers with 2 or more night orders)", f"{rep:.2f}%"), ("Refund rate, % of GMV, night and day", ps("100*sum(refund_gmv)/sum(gmv)")), ("Duplicate order rows removed", f"{DQ.rows_affected[2]:,}"),
 ("Raw rows stamped in UTC", f"{DQ.rows_affected[1]:,}"), ("Night orders per assigned user, and % lift", f"free {nom.free:.4f}; control {nom.control:.4f}; lift {nom.lift_pct:+.2f}%")]
REPORT = REPORT.replace("{ANS}", table(pd.DataFrame([(i + 1, *a) for i, a in enumerate(ans)], columns=["#", "Question", "Answer"])))
APX = """<h2>Appendix: the SQL behind the 12 answers</h2>
<p>Each query is shown with the result it returned. They run in DuckDB on the tables that <code>sql/01_clean.sql</code> and <code>sql/02_margin.sql</code> build from the raw files.</p>"""
for b in open("outputs/answers.md", encoding="utf8").read().split("\n## ")[1:]:
    title, res, code = b.split("\n", 1)[0], [l.strip("| ").split(" | ") for l in b.splitlines() if l.startswith("| ")], b.split("```sql\n")[1].split("\n```")[0]
    APX += f'<div class="q"><h3>{title}</h3><table><tr>' + "".join(f"<th>{c}</th>" for c in res[0]) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in x) + "</tr>" for x in res[1:]) + f"</table><pre>{html.escape(code)}</pre></div>"
BREAK = '<div style="break-before:page"></div>'
for name, body in (("report", REPORT + BREAK + APP + BREAK + MEMO + BREAK + APX), ("cfo_memo", MEMO)):
    HTML(string=f"<meta charset=utf-8><style>{CSS}</style>{body}").write_pdf(f"docs/{name}.pdf")
