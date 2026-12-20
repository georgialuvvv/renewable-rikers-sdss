# Imagining a Post-Carceral Rikers Island — GTECH 361 SDSS

Georgia Wallace · Hunter College

## Run on a Mac (no QGIS required)
Unzip the project and open the `rikers_sdss` folder in Terminal (or VS Code).
Run these commands from that directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000/ in your browser. The mode label should say **LIVE · Flask API**. Keep the terminal open. Ctrl+C stops the server.

The same interface also runs without Flask:
```bash
cd docs
python3 -m http.server 8080 --bind 127.0.0.1
```
Visit http://127.0.0.1:8080/. This is the Lab 12 Pattern A static mode; all allocation logic runs in JavaScript. This is not a screenshot or cached scenario viewer.

## GitHub Pages (Lab 12 Pattern A)
Create or use your project repository. Upload the project files, retaining the `docs/` folder. In GitHub Settings → Pages, choose Deploy from a branch → main → /docs → Save. Do not upload .venv, credentials or other unrelated data. The original input GeoPackages are included for reproducibility; you may keep them out of a public repository if only the static dashboard is needed. Static mode uses only docs/ and requires no running server. Verify the URL before submitting it.

## Decoupled structure
- `data/`: the two original scenario allocation maps (EPSG:32618), five original summaries, exact reference allocation labels.
- `original_qgis_allocator.py`: unmodified archived PyQGIS algorithm.
- `export_static.py`: QGIS-based recovery of source attributes, WGS84 geometry, shared-edge neighbor graph and scenario presets. This is an offline preparation step, not a requirement to launch the site. Run under QGIS's Python if regenerating the data.
- `engine.py`: Python adapter preserving the original greedy algorithm. It accepts recovered cell data and exact adjacency instead of PyQGIS feature and sink objects.
- `app.py`: Flask REST middleware; /api/health and POST /api/allocate, server-side validation, read-only SQLite GeoPackage access. Same-origin interface, no CORS or database credentials necessary.
- `docs/engine.js`: equivalent browser allocator for the public static deployment.
- `docs/index.html`, `style.css`, `dashboard.js`: responsive Leaflet interface, validated inputs, five original presets, custom allocations, scorecards, reference comparison and CSV export.
- `verify.py`: compares all five scenarios to original summary attributes and both available original map allocations. Run `python verify.py` from project root (Node.js required). No network needed.
- `verification.txt`: executed verification output.

## Methodological decisions and limitations
The design follows Lab 12's dual-mode architecture, adapted to the existing GeoPackage/SQLite database instead of migrating to PostGIS. It retains the project's fixed WLC suitability scores and allows dynamic land-demand and stakeholder-rank changes, not reweighting the upstream WLC criteria. Original cell areas, scores, the two WRRF configurations, and spatial adjacency are preserved. GeoJSON geometry is exported at eight decimal places; no simplification of half-acre cells is applied. Neither WGS84 display coordinates nor rounded display values are used in allocation. The WRRF target is 275 acres; the recovered reservation is 281.61 acres due to whole-cell selection. Null scores remain excluded. The source's greedy model may report shortfalls even where another configuration could fit. Capacity estimates are planning assumptions. The legend uses a provisional palette until the project's exact hex codes are provided. Internet is needed for the OSM basemap; cells and local Leaflet assets still load without it.

## Verification and AI disclosure
ChatGPT helped recover the original inputs from two scenario output GeoPackages, adapt the allocator's input/output interface, port it to JavaScript, and implement the web frontend and middleware. Verification checked all six numerical/rank fields in every original summary, Python-versus-JavaScript allocation labels across all 912 cells for all five presets, and archived QGIS cell allocation labels for S01 and S04. Browser QA tested scenario switching and a 60-acre custom solar demand. The report should distinguish this from rebuilding the upstream suitability surfaces.
