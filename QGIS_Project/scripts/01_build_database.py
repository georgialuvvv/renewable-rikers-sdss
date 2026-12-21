from pathlib import Path
from qgis.core import (
    QgsVectorLayer,
    QgsVectorFileWriter,
    QgsProject
)

# Project directory
root = Path(
    r"C:\Users\gwallace\OneDrive - CUNY\GTECH 361 - PROJECT"
)

# Input and output paths
source = root / "data/processed/cell_criteria/spatial_cells_complete.gpkg"
database = root / "database/renewable_rikers_sdss.gpkg"

database.parent.mkdir(parents=True, exist_ok=True)

# Load master dataset
layer = QgsVectorLayer(str(source), "master_cells", "ogr")

if not layer.isValid():
    raise RuntimeError("Could not load master dataset")

# Protect existing database
if database.exists():
    raise FileExistsError("Database already exists")

# Fields belonging to spatial_cells
keep = [
    "cell_id",
    "area_acres",
    "row_index",
    "col_index"
]

indices = [
    layer.fields().indexFromName(name)
    for name in keep
]

if -1 in indices:
    raise RuntimeError("Required field missing")

# Configure GeoPackage export
options = QgsVectorFileWriter.SaveVectorOptions()
options.driverName = "GPKG"
options.layerName = "spatial_cells"
options.attributes = indices

result = QgsVectorFileWriter.writeAsVectorFormatV3(
    layer,
    str(database),
    QgsProject.instance().transformContext(),
    options
)

if result[0] != QgsVectorFileWriter.NoError:
    raise RuntimeError(str(result))

print("Database created successfully")
print("Location:", database)
print("Spatial cells:", layer.featureCount())