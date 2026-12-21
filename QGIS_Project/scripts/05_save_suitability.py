import sqlite3

combined = scores.merge(suitability, on="cell_id")

conn = sqlite3.connect(str(database))

combined.to_sql(
    "cell_suitability_scores",
    conn,
    if_exists="fail",
    index=False
)

print("Rows saved:", len(combined))

conn.close()