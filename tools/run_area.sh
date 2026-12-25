#!/bin/sh
# Builds a whole area with tools/blocks.py, from a frozen copy of the code: sh tools/run_area.sh japan
# (plan first: see tools/blocks.py). Takes days; after a stop, run it again and it goes on. The log is work_<area>/run.log.
# The workers read tools/ again for every block, so the run uses the copy in run_<area>/, taken at the first start.
# Delete that folder to take a new copy; blocks.py refuses to go on with blocks that other code has made.
set -u
AREA=${1:?name the area}
cd "$(dirname "$0")/.." || exit 1
ROOT=$PWD; RUN=$ROOT/run_$AREA; WORK=$ROOT/work_$AREA
PATH="/opt/homebrew/bin:$PATH"
[ -f "$WORK/plan.json" ] || { echo "no plan in $WORK" >&2; exit 1; }
if [ ! -d "$RUN" ]; then
  [ -z "$(git status --porcelain tools)" ] || { echo "commit tools/ first, so that the log can name the code" >&2; exit 1; }
  rm -rf "$RUN.new"; mkdir "$RUN.new" && cp -R tools "$RUN.new/tools" && rm -rf "$RUN.new/tools/__pycache__" || exit 1
  cp -R work/equat-check "$RUN.new/equat" && git rev-parse HEAD > "$RUN.new/CODE" || exit 1
  mkdir -p "$ROOT/out_$AREA" "$ROOT/dist"
  for d in work_$AREA inputs_$AREA out_$AREA dist .venv; do ln -s "$ROOT/$d" "$RUN.new/$d" || exit 1; done
  mv "$RUN.new" "$RUN" || exit 1
fi
cd "$RUN" || exit 1
EQUAT=equat/packages/writer/dist/cli.js
node "$EQUAT" show /dev/null > /dev/null 2>&1; [ $? -lt 126 ] || { echo "node does not run" >&2; exit 1; }
[ -f "$EQUAT" ] || { echo "no built equat" >&2; exit 1; }
export YOTEI_SITE=$AREA YOTEI_WORKERS="${YOTEI_WORKERS:-4}"
step(){ echo "== $1 $(date '+%F %T')"; }
fail(){ echo "FAILED at $1 $(date '+%F %T')"; exit 1; }
main(){
  step "order (code $(cat CODE))"
  /opt/homebrew/bin/python3 -I tools/check_order.py inputs_$AREA < /dev/null || fail order
  step build;  .venv/bin/python -I tools/blocks.py build $ONLY < /dev/null || fail build
  step encode; .venv/bin/python -I tools/blocks.py encode $ONLY < /dev/null || fail encode
  step bundle; .venv/bin/python -I tools/blocks.py bundle $PARTIAL < /dev/null > work_$AREA/bundle.log || fail bundle
  cat work_$AREA/bundle.log
  B=$(sed -n 's/.*bounds \[\(.*\)\].*/\1/p' work_$AREA/bundle.log | tr -d ' '); [ -n "$B" ] || fail bounds
  # pack writes the tiles twice next to its output; 60 GB stay in reserve
  NEED=$(( $(stat -f %z out_$AREA/face1.pmtiles) / 1000000 * 2 + 60000 )); FREE=$(( $(df -k dist/. | awk 'NR==2{print $4}') * 1024 / 1000000 ))
  [ "$FREE" -gt "$NEED" ] || { echo "pack needs $NEED MB, $FREE are free"; fail room; }
  NEW=dist/$AREA.new.equat
  step pack;   node "$EQUAT" pack out_$AREA -o "$NEW" --bbox "$B" || fail pack
  step verify; node "$EQUAT" verify "$NEW" --against out_$AREA || fail verify
  step check;  node "$EQUAT" check "$NEW" --max-tiles 10000000 || fail check
  mv "$NEW" dist/$AREA.equat || fail rename
  echo "ALL-DONE $(date '+%F %T')"
}
# RUN_ONLY="lon,lat ...": a trial with some blocks
ONLY=${RUN_ONLY:+--only $RUN_ONLY}; PARTIAL=${RUN_ONLY:+--partial}
main >> "$WORK/run.log" 2>&1
