import pandas as pd

suitability = pd.DataFrame()
suitability["cell_id"] = scores["cell_id"]

# Offshore wind converter
suitability["osw"] = (
    0.5 * scores["s_fema"] +
    0.5 * scores["s_deficit"]
)

# Battery energy storage
suitability["bess"] = suitability["osw"]

# Solar PV
suitability["solar_pv"] = (
    0.25 * scores["s_fema"] +
    0.25 * scores["s_deficit"] +
    0.35 * scores["s_solar"] +
    0.15 * scores["s_slope"]
)

# Wildflower meadow
suitability["meadow"] = (
    0.15 * scores["s_fema"] +
    0.15 * scores["s_deficit"] +
    0.30 * scores["s_solar"] +
    0.40 * scores["s_mhhw"]
)

# Visitor center
suitability["visitor"] = suitability["osw"]

# General community space
suitability["community"] = (
    0.25 * scores["s_fema"] +
    0.25 * scores["s_deficit"] +
    0.50 * scores["s_sound"]
)

# Wetland restoration
suitability["wetland"] = scores["s_wetland"]

# Review results
print(suitability.describe().T)
print(suitability.isna().sum())