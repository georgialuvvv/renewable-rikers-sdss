"""Lab 12 Pattern A export: recover inputs and exact neighbor graph from QGIS outputs.
Run with Python provided by QGIS (e.g. /usr/bin/python3 on OSGeo-Live).
The website and Flask runtime do not require QGIS.
"""
import json, math, sqlite3
from pathlib import Path
from qgis.core import QgsApplication, QgsVectorLayer, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject
from qgis.PyQt.QtCore import QVariant
BASE=Path(__file__).parent
app=QgsApplication([],False); app.initQgis()
uses=['wrrf','wetland','bess','osw','visitor','solar_pv','community','meadow']
fields=['cell_id','row_index','col_index','area_acres','wrrf_allocated','available_acres']+uses[1:]
def read_grid(path):
    layer=QgsVectorLayer(str(path),'grid','ogr')
    assert layer.isValid()
    tr=QgsCoordinateTransform(layer.crs(),QgsCoordinateReferenceSystem('EPSG:4326'),QgsProject.instance())
    cells={}; pos={}; geom={}; features=[]; original={}
    for f in layer.getFeatures():
        p={}
        for k in fields:
            try:
                v=float(f[k]); p[k]=v if math.isfinite(v) else None
            except (ValueError,TypeError): p[k]=None
        i=int(p['cell_id']); p['cell_id']=i
        for k in ['row_index','col_index','wrrf_allocated']:p[k]=int(p[k])
        assert i not in cells
        cells[i]=p;pos[(p['row_index'],p['col_index'])]=i;geom[i]=f.geometry()
        g=f.geometry();g.transform(tr)
        features.append({'type':'Feature','geometry':json.loads(g.asJson(8)),'properties':p})
        original[i]=str(f['allocated_use'])
    neighbors={i:[] for i in cells}
    for (r,c),i in pos.items():
        for pair in [(r+1,c),(r,c+1)]:
            j=pos.get(pair)
            if j is not None:
                common=geom[i].intersection(geom[j])
                if not common.isEmpty() and common.length()>1e-6:
                    neighbors[i].append(j);neighbors[j].append(i)
    for f in features: f['properties']['neighbors']=sorted(neighbors[f['properties']['cell_id']])
    return {'type':'FeatureCollection','features':features},original
output=BASE/'docs/data'
output.mkdir(exist_ok=True)
gold={}
for key,filename in [('wrrf','S01_Baseline_Map.gpkg'),('no_wrrf','S04_Energy_NOWRRF_Map.gpkg')]:
    fc,original=read_grid(BASE/'data'/filename)
    (output/(key+'.geojson')).write_text(json.dumps(fc,separators=(',',':')))
    gold[key]=original
    print(key,len(fc['features']),sum(len(f['properties']['neighbors']) for f in fc['features'])//2)
presets=[]
for path in sorted((BASE/'data').glob('*Summary.gpkg')):
    with sqlite3.connect(path) as con:
        con.row_factory=sqlite3.Row
        table=con.execute('select table_name from gpkg_contents').fetchone()[0]
        rows=[dict(r) for r in con.execute('select * from "'+table+'"')]
    s={r['land_use']:r for r in rows}
    ranks={u:(s[u]['user_rank'] or 1) for u in ['osw','bess','solar_pv','meadow','community','visitor']}
    params={'wrrf':bool(s['wrrf']['requested_acres']), 'wetland':s['wetland']['allocated_acres']>0,'visitor':bool(s['visitor']['requested_acres']), 'osw_mw':round(s['osw']['requested_acres']/13.6)*2000,'bess_acres':s['bess']['requested_acres'],'solar_acres':s['solar_pv']['requested_acres'],'meadow_acres':s['meadow']['requested_acres'],'community_acres':s['community']['requested_acres'],'ranks':ranks}
    presets.append({'id':path.stem.replace('_Summary',''),'params':params,'reference':rows})
(output/'presets.json').write_text(json.dumps(presets,separators=(',',':')))
(BASE/'data/golden_maps.json').write_text(json.dumps(gold))
print('Exported',len(presets),'presets')
