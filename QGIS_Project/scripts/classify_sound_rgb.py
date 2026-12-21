from pathlib import Path
import numpy as np
from osgeo import gdal, ogr, osr
from scipy.ndimage import distance_transform_edt, median_filter
from qgis.core import QgsRasterLayer, QgsProject, QgsPalettedRasterRenderer
from qgis.PyQt.QtGui import QColor

# Select the georeferenced RGB raster before running.
gdal.UseExceptions()
layer = iface.activeLayer()
src = gdal.Open(layer.source())
assert src.RasterCount >= 3, 'Select the RGB sound raster.'
folder = Path(layer.source()).parent
boundary = folder / 'rikers_boundary.gpkg'
out = folder / 'rikers_sound_class_preview.tif'
if out.exists():
    raise RuntimeError('Preview already exists; rename it before rerunning.')
r,g,b = [src.GetRasterBand(i).ReadAsArray().astype(np.int16) for i in (1,2,3)]
valid = np.ones(r.shape, dtype=bool)
if src.RasterCount >= 4:
    valid &= src.GetRasterBand(4).ReadAsArray() > 0
# Rasterize the island in the source raster CRS.
vec = ogr.Open(str(boundary))
if vec is None: raise RuntimeError('Cannot open '+str(boundary))
vl = vec.GetLayer(0)
srs = osr.SpatialReference(); srs.ImportFromWkt(src.GetProjection())
if not vl.GetSpatialRef().IsSame(srs):
    raise RuntimeError('Boundary and raster CRS differ; reproject boundary first.')
mask = gdal.GetDriverByName('MEM').Create('',src.RasterXSize,src.RasterYSize,1,gdal.GDT_Byte)
mask.SetGeoTransform(src.GetGeoTransform()); mask.SetProjection(src.GetProjection())
gdal.RasterizeLayer(mask,[1],vl,burn_values=[1])
inside = mask.ReadAsArray().astype(bool)
valid &= inside
# Two color differences reduce sensitivity to background brightness.
centers = np.array([[0,-1],[32,25],[98,80],[130,109]])
dist = np.stack([(r-g-x)**2.0+(r-b-y)**2.0 for x,y in centers])
classes = (dist.argmin(axis=0)+1).astype(np.uint8)
# Exclude very dark/white labels and off-palette pixels from trusted seeds.
trusted = valid & (dist.min(axis=0)<=12**2) & (g>35) & (g<245)
if not trusted.any(): raise RuntimeError('No trusted pixels inside boundary.')
# Fill only nearby artifacts; leave larger uncertain regions as class 5.
d, idx = distance_transform_edt(~trusted, return_indices=True)
filled = classes[tuple(idx)]
filled = median_filter(filled,size=3)
result = np.where(valid, np.where(d<=3,filled,5),0).astype(np.uint8)
dst = gdal.GetDriverByName('GTiff').Create(str(out),src.RasterXSize,src.RasterYSize,1,gdal.GDT_Byte,options=['COMPRESS=LZW'])
dst.SetGeoTransform(src.GetGeoTransform()); dst.SetProjection(src.GetProjection())
band=dst.GetRasterBand(1); band.SetNoDataValue(0); band.WriteArray(result); band.FlushCache(); dst=None
preview=QgsRasterLayer(str(out),'Sound classes - PREVIEW')
labels=['55-60 dBA','60-70 dBA','70-80 dBA','80-90 dBA','Uncertain']
colors=['#bcbcbc','#d5a3ae','#c36274','#cd4b60','#e8c43a']
preview.setRenderer(QgsPalettedRasterRenderer(preview.dataProvider(),1,[QgsPalettedRasterRenderer.Class(i+1,QColor(c),l) for i,(c,l) in enumerate(zip(colors,labels))]))
QgsProject.instance().addMapLayer(preview)
for i,l in enumerate(labels,1): print(l, int((result==i).sum()), 'pixels')
print('Outside or missing coverage:',int((inside & ~valid).sum()),'island pixels')
print('Saved preview:',out)
