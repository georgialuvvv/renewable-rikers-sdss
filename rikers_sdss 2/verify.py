"""Compare both engines to original QGIS outputs and to each other."""
import json,subprocess,math
from pathlib import Path
from engine import allocate
base=Path(__file__).parent
presets=json.loads((base/'docs/data/presets.json').read_text())
gold=json.loads((base/'data/golden_maps.json').read_text())
for x in presets:
    p=x['params']; k='wrrf' if p['wrrf'] else 'no_wrrf'
    py=allocate(p)
    js=json.loads(subprocess.check_output(['node','-e',"""const fs=require('fs'),E=require('./docs/engine.js');const p=JSON.parse(process.argv[1]);const f=JSON.parse(fs.readFileSync('docs/data/'+(p.wrrf?'wrrf':'no_wrrf')+'.geojson'));console.log(JSON.stringify(E.allocate(p,f)));""",json.dumps(p)],cwd=base))
    assert py['allocations']==js['allocations']
    for a,b,c in zip(py['summary'],js['summary'],x['reference']):
        for field in ['allocated_acres','requested_acres','shortfall_acres','capacity_mw','storage_mwh','user_rank']:
            assert a[field]==b[field]==c[field] or all(v is not None for v in [a[field],b[field],c[field]]) and max(abs(a[field]-b[field]),abs(a[field]-c[field]))<1e-8,(x['id'],field,a,b,c)
    if x['id'].startswith(('S01','S04')): assert py['allocations']==gold[k]
    print(x['id']+': all metrics match; Python/JS cells identical'+('; original QGIS map cells identical' if x['id'].startswith(('S01','S04')) else ''))
print('PASS: all five archived scenario summaries; two reference maps; all 5 Python/JS allocations.')
