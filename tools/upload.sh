#!/bin/sh
# Uploads the three .equat files and the data README to Source Cooperative, then lists what is there.
# Destination: s3://smartmaps/foil4gr1/yotei/ (same area overwrites). Run it in a shell where `source-coop login`
# was done: sh tools/upload.sh
set -eu
cd "$(dirname "$0")/.."
PATH="/opt/homebrew/bin:$PATH"
DEST=s3://smartmaps/foil4gr1/yotei
for a in yotei chikyu shiripa; do [ -f dist/$a.equat ] || { echo "missing dist/$a.equat" >&2; exit 1; }; done
aws s3 ls s3://smartmaps/foil4gr1/ --profile source-coop >/dev/null   # stops here if the login is not usable
for a in yotei chikyu shiripa; do
  aws s3 cp dist/$a.equat $DEST/$a.equat --profile source-coop --content-type application/octet-stream
done
aws s3 cp source-coop/README.md $DEST/README.md --profile source-coop --content-type "text/markdown; charset=utf-8"
aws s3 ls $DEST/ --profile source-coop
echo UPLOAD-DONE
