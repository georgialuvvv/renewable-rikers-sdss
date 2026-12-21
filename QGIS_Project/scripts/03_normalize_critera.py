import sqlite3
import pandas as pd

# Read environmental criteria
conn = sqlite3.connect(str(database))
df = pd.read_sql_query("SELECT * FROM environmental_criteria", conn)
conn.close()

# Create normalized scores
scores = pd.DataFrame()
scores["cell_id"] = df["cell_id"]

# Current flood exposure
scores["s_fema"] = (
    0.25 * df["frac_ae"] +
    0.75 * df["frac_xmoderate"] +
    df["frac_xminimal"]
) / df["fema_coverage"].replace(0, float("nan"))

# Future flood elevation deficit
scores["s_deficit"] = (1 - df["deficit_mean"] / 7.3152).clip(0, 1)

# Solar irradiation
scores["s_solar"] = (df["solar_mean"] / 2526).clip(0, 1)**0.5

# Slope
scores["s_slope"] = ((15 - df["slope_mean"]) / 10).clip(0, 1)

# Wetland candidacy
scores["s_wetland"] = df["wetland_mean"]

# Above MHHW
scores["s_mhhw"] = df["mhhw_mean"]

# Sound exposure
known_sound = df["sound_suitable"] + df["sound_uncertain"] + df["sound_unsuitable"]

scores["s_sound"] = (
    df["sound_suitable"] + 0.5 * df["sound_uncertain"]
) / known_sound.replace(0, float("nan"))

# Review results
print(scores.describe().T)
print(scores.isna().sum())