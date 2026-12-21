from osgeo import gdal
import numpy as np
from qgis.core import QgsCoordinateTransform, QgsProject
from qgis.gui import QgsMapToolEmitPoint

layer = iface.activeLayer()
ds = gdal.Open(layer.source())
if ds is None or ds.RasterCount < 3:
    raise RuntimeError('Select the georeferenced RGB sound raster first.')
canvas = iface.mapCanvas()
transform = QgsCoordinateTransform(canvas.mapSettings().destinationCrs(), layer.crs(), QgsProject.instance())
inv = gdal.InvGeoTransform(ds.GetGeoTransform())
previous_tool = canvas.mapTool()

def sample(point, button):
    p = transform.transform(point)
    x, y = gdal.ApplyGeoTransform(inv, p.x(), p.y())
    col, row = int(np.floor(x)), int(np.floor(y))
    if not (0 <= col < ds.RasterXSize and 0 <= row < ds.RasterYSize):
        print('Outside raster'); return
    vals = [int(ds.GetRasterBand(i).ReadAsArray(col,row,1,1)[0,0]) for i in range(1, min(ds.RasterCount,4)+1)]
    if len(vals)==4 and vals[3]==0:
        print('Transparent pixel'); return
    r,g,b = vals[:3]
    print(f'RGB=({r}, {g}, {b}) | HEX=#{r:02X}{g:02X}{b:02X} | R-G={r-g} | R-B={r-b} | pixel=({col},{row})')

sound_sample_tool = QgsMapToolEmitPoint(canvas)
sound_sample_tool.canvasClicked.connect(sample)
canvas.setMapTool(sound_sample_tool)
print('Sampling active. Click representative pixels on the sound map. Select Pan to stop.')
