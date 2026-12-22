# Header-only survey of the pilot inputs: CRS, pixel size, data type, nodata, per tier. Read-only.
# Run: /opt/homebrew/bin/python3 -I tools/inspect_inputs.py < /dev/null
import collections, json, os
from osgeo import gdal, osr
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
inv = json.load(open(os.path.join(root, "documentation", "reports", "pilot_inventory.json")))["sources"]
for tier, v in inv.items():
    seen = collections.Counter(); crs = collections.Counter()
    for fn in v["files"]:
        ds = gdal.Open(os.path.join(root, "inputs", tier, fn))
        gt = ds.GetGeoTransform(); b = ds.GetRasterBand(1)
        sr = osr.SpatialReference(wkt=ds.GetProjection())
        crs[(sr.GetAuthorityName(None), sr.GetAuthorityCode(None))] += 1
        seen[(round(gt[1] * 3600, 6), round(gt[5] * 3600, 6), gdal.GetDataTypeName(b.DataType), b.GetNoDataValue(), ds.RasterXSize, ds.RasterYSize, gt[2], gt[4])] += 1
    print(tier, "files", len(v["files"]), "crs", dict(crs))
    for k, c in seen.most_common(6):
        print("   dx_arcsec %s dy_arcsec %s %s nodata %s size %sx%s rot %s %s  x%d" % (*k, c))
