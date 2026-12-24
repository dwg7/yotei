#!/bin/sh
# Builds one area from the GSI source GeoTIFFs to one verified .equat file (dist/<area>.equat):
#   list source files -> copy them -> resample (per tier) -> seam step (Y13, Y15) -> margin (Y28) -> pyramid -> outside fill -> hpxd bundle -> .equat
# Usage: sh tools/make_area.sh <area> <lon,lat> <half width km | half east-west x half north-south, e.g. 60x75>
#   sh tools/make_area.sh yotei   140.8114,42.8253 15
#   sh tools/make_area.sh chikyu  140.9830,42.3130 6.5
#   sh tools/make_area.sh shiripa 140.7520,43.2130 6.5
#   sh tools/make_area.sh oshima  140.475,42.05    60x75
# Needs: GDAL Python (Homebrew), .venv with scipy (see CLAUDE.md), and equat built in work/ext/equat (tools/fetch_ext.sh).
set -eu
cd "$(dirname "$0")/.."
[ -f local.env ] && { set -a; . ./local.env; set +a; }   # not in git: YOTEI_SOURCE_STORE and the like
: "${YOTEI_SOURCE_STORE:?set it to the folder of source tiers (documents/BUILD.md)}"
AREA=$1; CENTER=$2; HALF=$3
PY=/opt/homebrew/bin/python3
SITE=final_$AREA
run() { nice -n 10 "$@" < /dev/null; }
# every run starts from empty folders (Y36): what an earlier run left is moved to old/, not deleted
OLD=old/$AREA-$(date +%Y%m%d-%H%M%S)
for d in work_$SITE work_${SITE}_F10 out_${SITE}_F10 inputs_$SITE; do
  if [ -e "$d" ]; then mkdir -p "$OLD"; mv "$d" "$OLD/"; fi
done
YOTEI_SITE=$SITE YOTEI_CENTER=$CENTER YOTEI_HALF_KM=$HALF run $PY -I tools/pilot_inventory.py
YOTEI_SITE=$SITE run $PY -I tools/copy_inputs.py
run $PY -I tools/check_order.py inputs_$SITE   # within a tier the better product must win (Y36)
YOTEI_SITE=$SITE run $PY -I tools/resample.py --workers 4 --layers --out work_$SITE/n13L
YOTEI_SITE=$SITE run .venv/bin/python -I tools/blend.py
YOTEI_SITE=${SITE}_F10 YOTEI_INPUTS=inputs_$SITE run .venv/bin/python -I tools/outside.py
YOTEI_SITE=${SITE}_F10 YOTEI_MINCHILD=1 run $PY -I tools/pyramid.py
# real values around the data at the coarser levels, so a viewer has nothing to stretch outward from its edge (Y21)
YOTEI_SITE=${SITE}_F10 YOTEI_INPUTS=inputs_$SITE YOTEI_SEA=inputs_$SITE/jpnationalsea run .venv/bin/python -I tools/fill_outside.py
YOTEI_SITE=${SITE}_F10 YOTEI_AREA=$AREA run $PY -I tools/build_bundle.py --workers 4
mkdir -p dist
E=work/ext/equat/packages/writer/dist/cli.js
# the header's bounds are those of the data window (without --bbox they are the whole world)
BBOX=$($PY -I -c 'import json,sys; print(",".join(str(round(v,6)) for v in json.load(open(sys.argv[1]))["window_lonlat"]))' work_$SITE/inventory.json < /dev/null)
NEW=dist/$AREA.new.equat
node $E pack out_${SITE}_F10 -o $NEW --bbox "$BBOX"
node $E verify $NEW --against out_${SITE}_F10
if [ -e dist/$AREA.equat ]; then mkdir -p "$OLD"; mv dist/$AREA.equat "$OLD/"; fi
mv $NEW dist/$AREA.equat
cp work_$SITE/inventory.json documents/reports/${AREA}_inventory.json   # the record of what this area was made from
