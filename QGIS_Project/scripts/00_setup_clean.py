import os
from pathlib import Path
import importlib.util

ROOT = Path(os.environ['OneDriveCommercial']) / 'GTECH 361 - PROJECT'
folders = ['data/raw', 'data/processed', 'database', 'scripts', 'outputs/maps', 'outputs/scenarios', 'outputs/tables', 'documentation/sources', 'documentation/diagrams', 'app']
for folder in folders:
    (ROOT / folder).mkdir(parents=True, exist_ok=True)
    print('Ready:', folder)
print('PROJECT INITIALIZED')
for lib in ['numpy', 'pandas', 'geopandas', 'shapely', 'rasterio', 'scipy', 'folium', 'streamlit', 'requests', 'duckdb']:
    print(lib, 'Available' if importlib.util.find_spec(lib) is not None else 'Missing')
