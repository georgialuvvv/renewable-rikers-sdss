import sqlite3
import pandas as pd

layer = QgsProject.instance().mapLayersByName("fema_corrected")[0]

fields = [
    "cell_id",
    "frac_ve",
    "frac_ae",
    "frac_xmoderate",
    "frac_xminimal",
    "fema_coverage"
]

rows = []

for feature in layer.getFeatures():
    rows.append([feature[f] for f in fields])

fema = pd.DataFrame(rows, columns=fields)

fema_total = (
    fema["frac_ve"] +
    fema["frac_ae"] +
    fema["frac_xmoderate"] +
    fema["frac_xminimal"]
)

print(fema_total.describe())
print("Unique cells:", fema["cell_id"].nunique())
print("Inconsistent cells:",
      ((fema_total - fema["fema_coverage"]).abs() > 0.0001).sum())
conn = sqlite3.connect(str(database))

db_ids = pd.read_sql_query(
    "SELECT cell_id FROM environmental_criteria", conn
)

assert set(fema["cell_id"]) == set(db_ids["cell_id"])

for _, row in fema.iterrows():
    conn.execute("""
        UPDATE environmental_criteria
        SET frac_ve = ?,
            frac_ae = ?,
            frac_xmoderate = ?,
            frac_xminimal = ?,
            fema_coverage = ?
        WHERE cell_id = ?
    """, (
        float(row["frac_ve"]),
        float(row["frac_ae"]),
        float(row["frac_xmoderate"]),
        float(row["frac_xminimal"]),
        float(row["fema_coverage"]),
        int(row["cell_id"])
    ))

conn.commit()
conn.close()

print("FEMA criteria successfully updated.")
