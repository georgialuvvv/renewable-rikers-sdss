"""Lab 12 live Flask middleware; local-only binding, no credentials required."""
from flask import Flask, jsonify, request, send_from_directory
from engine import allocate, DATA, USES
import json, sqlite3
from pathlib import Path
app=Flask(__name__,static_folder=None)
DOCS=Path(__file__).parent/'docs'
@app.get('/api/health')
def health():return jsonify(status='ok',mode='live_flask')
def load_live_grid(wrrf):
    """Read original grid attributes from the GeoPackage in read-only mode.
    Rejoin the precomputed projected-geometry neighbor graph for portability."""
    key='wrrf' if wrrf else 'no_wrrf'
    filename='S01_Baseline_Map.gpkg' if wrrf else 'S04_Energy_NOWRRF_Map.gpkg'
    path=Path(__file__).parent/'data'/filename
    fc=json.loads((DATA/(key+'.geojson')).read_text())
    props={f['properties']['cell_id']:f['properties'] for f in fc['features']}
    cols=['cell_id','row_index','col_index','area_acres','wrrf_allocated','available_acres']+USES[1:]
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as con:
        con.row_factory=sqlite3.Row
        table=filename.replace('.gpkg','')
        rows=con.execute('SELECT '+','.join(cols)+' FROM "'+table+'"').fetchall()
    if set(props)!={row['cell_id'] for row in rows}:raise ValueError('GeoPackage and exported graph cell IDs do not match; rerun export_static.py.')
    for row in rows:props[row['cell_id']].update(dict(row))
    return fc
@app.post('/api/allocate')
def api_allocate():
    try:
        p=request.get_json()
        from engine import validate
        validate(p)
        return jsonify(allocate(p,load_live_grid(p["wrrf"])))
    except (ValueError,TypeError,KeyError) as e:return jsonify(error=str(e)),400
@app.get('/')
def index():return send_from_directory(DOCS,'index.html')
@app.get('/<path:filename>')
def assets(filename):return send_from_directory(DOCS,filename)
if __name__=='__main__':app.run(host='127.0.0.1',port=5000,debug=False)
