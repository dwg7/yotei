#!/bin/sh
# Withdraws files from Source Cooperative: sh tools/withdraw.sh yotei chikyu ...
# Take their rows out of source-coop/README.md first; that README is put in place, then the named files are deleted for good.
# Only files that still have a copy of the same size in dist/ are deleted. Run it where `source-coop login` was done.
set -eu
cd "$(dirname "$0")/.."
PATH="/opt/homebrew/bin:$PATH"
KEY=foil4gr1/yotei
[ $# -gt 0 ] || { echo "name the files to withdraw" >&2; exit 1; }
aws s3 ls s3://smartmaps/$KEY/ --profile source-coop     # stops here if the login is not usable
gone=""
for a in "$@"; do          # everything is checked before anything is changed
  case $a in *[!a-z0-9-]*|"") echo "not an area name: $a" >&2; exit 1 ;; esac
  grep -qF "| \`$a.equat\` |" source-coop/README.md && { echo "the README still lists $a.equat" >&2; exit 1; }
  code=$(curl -s -o /dev/null -w '%{http_code}' -I "https://data.source.coop/smartmaps/$KEY/$a.equat")
  if [ "$code" = 404 ]; then gone="$gone $a "; echo "$a.equat is already gone"; continue; fi
  have=$(aws s3api head-object --bucket smartmaps --key $KEY/$a.equat --profile source-coop --query ContentLength --output text)
  [ -f dist/$a.equat ] && [ "$have" = "$(stat -f %z dist/$a.equat)" ] || { echo "no local copy of $a.equat with that size" >&2; exit 1; }
done
aws s3 cp source-coop/README.md s3://smartmaps/$KEY/README.md --profile source-coop --content-type "text/markdown; charset=utf-8"
for a in "$@"; do
  case "$gone" in *" $a "*) continue ;; esac
  aws s3 rm s3://smartmaps/$KEY/$a.equat --profile source-coop
done
aws s3 ls s3://smartmaps/$KEY/ --profile source-coop
echo WITHDRAW-DONE
