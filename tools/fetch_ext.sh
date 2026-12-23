#!/bin/sh
# Fetches the external projects at pinned commits into work/ext/ (not in git) and builds those that need it.
#   yuiseki/maplibre-gl-equaltiles, hfu/equat, hfu/maplibre-gl-scale-hash,
#   hfu/maplibre-gl-scale-denominator-control (all CC0-1.0; the last two are bundled from source)
set -eu
cd "$(dirname "$0")/.."
mkdir -p work/ext
get() { # url dir commit
  [ -d work/ext/$2/.git ] || git clone -q "$1" work/ext/$2
  git -C work/ext/$2 cat-file -e "$3^{commit}" 2>/dev/null || git -C work/ext/$2 fetch -q origin
  git -C work/ext/$2 checkout -q "$3"
}
get https://github.com/yuiseki/maplibre-gl-equaltiles.git plugin 2d8c7edf7b9149f74be7467a7efe35da72be35ed
get https://github.com/hfu/equat.git equat 08b47a1
get https://github.com/hfu/maplibre-gl-scale-hash.git scale-hash c3be88d
get https://github.com/hfu/maplibre-gl-scale-denominator-control.git scale-control f3dd909
( cd work/ext/plugin && npm ci --ignore-scripts --no-audit --no-fund && npx vite build )
( cd work/ext/equat && npm ci --ignore-scripts --no-audit --no-fund && npm run build )
