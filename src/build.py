"""Run the SQL pipeline, export the answer table and the dashboard data. Run from the repo root."""
import re
import duckdb

con = duckdb.connect("data/processed/zippto.duckdb")
for f in ("sql/01_clean.sql", "sql/02_margin.sql"):
    con.execute(open(f).read())

out = ["# Answer table\n"]
for block in re.split(r"-- name: ", open("sql/03_questions.sql").read())[1:]:
    title, sql = block.split("\n", 1)
    df = con.sql(sql.strip().rstrip(";")).df()
    print(f"\n{title}\n{df.to_string(index=False)}")
    out.append(f"## {title}\n\n| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns))
    out += ["| " + " | ".join(map(str, r)) + " |" for r in df.itertuples(index=False)]
    out.append(f"\n```sql\n{sql.strip()}\n```\n")
open("outputs/answers.md", "w").write("\n".join(out))
con.execute("COPY order_margin TO 'data/processed/orders.parquet' (FORMAT parquet, COMPRESSION zstd)")
con.execute("COPY store_nights TO 'data/processed/store_nights.parquet' (FORMAT parquet)")
