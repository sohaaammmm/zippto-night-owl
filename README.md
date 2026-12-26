# Zippto Night Owl

Are midnight-to-4 AM grocery orders making or losing money? India AI Open Round 2, Data Analyst (Gen AI), Build.

**Answer:** losing ₹21.52 per order. Free delivery lifts night orders 14.9% on average but loses money, and the lift fades to zero by week 16.

| Question | Answer | Decision |
|---|---|---|
| Is midnight delivery profitable? | No. It lost ₹6.32 lakh in 8 weeks | Run nights only where stores can fill up |
| Does free delivery increase order frequency? | Yes, 3.47 orders per night customer against 3.07, but the effect fades | End the free delivery offer |
| Is a repeat-order habit forming? | At night yes (86% ordered again), by day no | Charge for the habit, don't subsidise it |
| Does it create incremental revenue? | No. Customers spent ₹46.57 more each, but Zippto kept ₹6.20 less | Judge offers on net revenue, not GMV |
| Continue, modify or discontinue? | Modify, worth about ₹0.69 lakh per 8 weeks | Charge ₹25, keep Bengaluru and Mumbai, pause Gurugram and Hyderabad |

- [Report and CFO memo](docs/report.pdf)
- [Answers to the 12 questions, with SQL](outputs/answers.md)
- [Live dashboard](https://zippto-night-owl-sohaaammmm.streamlit.app/), or run it locally with `streamlit run app.py`. If it shows "This app has gone to sleep", press the button to wake it; it takes about 30 seconds
- Android app (offline): [download the APK](https://github.com/sohaaammmm/zippto-night-owl/releases/tag/v4.0), or build it from `android/` with `android/build.sh`

## Where to find each part

| Checklist area | Report | Dashboard page |
|---|---|---|
| Data quality | Section 1 | Data quality |
| Unit economics | Section 2 | Unit economics |
| 12 questions | Section 3, with the SQL in the appendix and `outputs/answers.md` | 12 answers |
| Experiment | Section 4 | Experiment, with validity checks and a scorecard |
| Dashboard | | Explore, Simulator, Weekly report |
| CFO memo | Page 8 and `docs/cfo_memo.pdf` | Decision |
| AI judgment | Section 7 | |
| Android app, with screenshots | Section 8 | |
| Bonus | Section 6 | Customers (groups, habits, value), Cities and hours, Weekly report (alerts, forecast), Simulator, Ask the data |

## Run it

Unzip the contest dataset into `data/raw/`, then from the repo root:

    pip install -r requirements-dev.txt
    python src/build.py        # clean, compute margin, answer the 12 questions
    python src/quality.py      # data-quality log and integrity checks
    python src/experiment.py   # experiment, habit effect, scenarios, forecast
    python src/verify.py       # recompute the 12 answers in pandas and compare
    python src/deeper.py       # sensitivity, city-level experiment, revenue, retention
    python src/insights.py     # customer groups, unusual days, simulator inputs
    python src/report.py       # PDFs (WeasyPrint also needs the Pango library, which Windows doesn't include)

The dashboard needs only `data/processed/orders.parquet` and `outputs/`, both committed.

## Layout

| Path | What it does |
|---|---|
| `sql/01_clean.sql` | Raw CSV to one row per delivered order |
| `sql/02_margin.sql` | Contribution margin and night store cost |
| `sql/03_questions.sql` | The 12 questions |
| `src/` | Runs the SQL, the statistics and the report |
| `app.py` | Dashboard |
| `ui.py` | Dashboard colours, styles and drawings |

"Ask the data" has ready-made questions and accepts SELECT queries. For plain-English questions, add an OpenAI-compatible endpoint to Streamlit secrets:

    [llm]
    base_url = "..."
    model = "..."
    api_key = "..."

## Commit history

The main project was completed and uploaded on 23 December 2026, so the commits don't show how it was built day by day. Later commits are checks, corrections and new features, made on the dates shown; most of the dashboard's extra pages were added on 26 December. The analysis can be reproduced from the raw contest data with the steps in "Run it", and `src/verify.py` recalculates all 12 answers independently.
