#!/bin/sh
# Uploads the .equat files and the data README to Source Cooperative, then lists what is there.
# The whole of Hokkaido, or the files named: sh tools/upload.sh oshima
# Destination: s3://smartmaps/foil4gr1/yotei/ (same area overwrites). Run it in a shell where `source-coop login`
# was done: sh tools/upload.sh
set -eu
export AWS_MAX_ATTEMPTS=8
cd "$(dirname "$0")/.."
PATH="/opt/homebrew/bin:$PATH"
DEST=s3://smartmaps/foil4gr1/yotei
AREAS=${*:-hokkaido}
# every file must be the one source-coop/README.md describes (tools/readme_sums.py writes size and SHA-256 there);
# all are checked before anything is sent
for a in $AREAS; do
  [ -f dist/$a.equat ] || { echo "missing dist/$a.equat" >&2; exit 1; }
  sum=$(shasum -a 256 dist/$a.equat | cut -d' ' -f1)
  grep -F "| \`$a.equat\` |" source-coop/README.md | grep -qF "$sum" || { echo "dist/$a.equat is not the file the README describes" >&2; exit 1; }
done
aws s3 ls s3://smartmaps/foil4gr1/ --profile source-coop >/dev/null   # stops here if the login is not usable
# a row for a file that is not being sent must already be at the destination with that size
for a in $(sed -n 's/^| `\([a-z0-9-]*\)\.equat` |.*/\1/p' source-coop/README.md); do
  case " $(echo $AREAS) " in *" $a "*) continue ;; esac
  want=$(grep -F "| \`$a.equat\` |" source-coop/README.md | awk -F'|' '{gsub(/[ ,]/,"",$4); print $4}')
  have=$(aws s3api head-object --bucket smartmaps --key foil4gr1/yotei/$a.equat --profile source-coop --query ContentLength --output text 2>/dev/null) || have=none
  [ "$want" = "$have" ] || { echo "the README lists $a.equat, which is not being sent and is not published as described: name it too" >&2; exit 1; }
done
for a in $AREAS; do     # in parts, each tried again by itself; after a stop, run this script again and it goes on
  python3 -I tools/put_large.py dist/$a.equat smartmaps foil4gr1/yotei/$a.equat
done
aws s3 cp source-coop/README.md $DEST/README.md --profile source-coop --content-type "text/markdown; charset=utf-8"
aws s3 ls $DEST/ --profile source-coop
echo UPLOAD-DONE
