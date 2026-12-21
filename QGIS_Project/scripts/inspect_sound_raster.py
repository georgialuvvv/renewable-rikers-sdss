from osgeo import gdal
import numpy as np

layer = iface.activeLayer()
if layer is None:
    raise RuntimeError('Select rikers_sound_georef in the Layers panel first.')
ds = gdal.Open(layer.source())
if ds is None:
    raise RuntimeError('Could not open the selected raster.')

print('Raster bands:', ds.RasterCount)
print('Width:', ds.RasterXSize)
print('Height:', ds.RasterYSize)

for i in range(1, ds.RasterCount + 1):
    band = ds.GetRasterBand(i)
    print(i, gdal.GetColorInterpretationName(band.GetColorInterpretation()))
