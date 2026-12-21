import sqlite3

conn = sqlite3.connect(str(database))

conn.execute("ALTER TABLE environmental_criteria ADD COLUMN wrrf_reserved INTEGER DEFAULT 0")

for i in wrrf_ids:
    conn.execute("UPDATE environmental_criteria SET wrrf_reserved = 1 WHERE cell_id = ?", (i,))

conn.commit()
conn.close()