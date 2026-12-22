import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol, EqualTilesArchive } from "../work/ext/plugin/build/index.js";
import { open } from "@equat/reader";
import { RangeSource } from "./source";
import { APPROVAL_NUMBER, DATA_BASE, AREAS, REPO_URL, type Area } from "./config";

maplibregl.setWorkerUrl(new URL("maplibre-gl-worker.mjs", location.href).href);
const q = new URLSearchParams(location.search);
const base = q.get("data") ?? DATA_BASE;
const $ = (id: string) => document.getElementById(id)!;

// A function cannot be sent to a Web Worker, so tiles are built in this thread (workers: 0).
const protocol = new Protocol({ workers: 0, demWorkers: 0, prefetch: false });
maplibregl.addProtocol("equaltiles", protocol.tile);

const opened = new Map<string, Promise<{ bytes: number; warnings: string[] }>>();
function register(a: Area) {
  let p = opened.get(a.id);
  if (!p) {
    p = (async () => {
      // the first MiB holds the header, the directory and the coarse levels (see source.ts)
      const eq = await open(new RangeSource(new URL(`${a.id}.equat`, base).href, 1 << 20) as any);
      // the page writes the attribution itself (below), so the file's own line is not shown twice
      const index = { ...(eq.getIndex() as any), attribution: undefined };
      // orderOffset 0: read elevation as fine as the screen needs (the default is one order coarser).
      protocol.add(new (EqualTilesArchive as any)(a.id, {
        index, readTile: (f: number, o: number, x: number, y: number) => eq.getTile(f, o, x, y, { decompress: true }),
        dem: { orderOffset: 0 },
      }));
      return { bytes: index.bytes as number, warnings: eq.warnings };
    })();
    p.catch(() => opened.delete(a.id));
    opened.set(a.id, p);
  }
  return p;
}

const colors = (coast: boolean): any => ["interpolate", ["linear"], ["elevation"],
  -100, coast ? "#8fb4cf" : "#20261f", 0.3, coast ? "#8fb4cf" : "#20261f", 1.5, "#b9cfa0", 150, "#a9c48c", 450, "#d5cc94",
  850, "#bd9d75", 1300, "#a78c80", 1900, "#f4f2ef"];

const style = (a: Area): maplibregl.StyleSpecification => {
  const dem = { type: "raster-dem" as const, url: `equaltiles://${a.id}`, tileSize: 512, encoding: "terrarium" as const, bounds: a.bounds };
  return {
    version: 8,
    sources: { dem, "dem-terrain": dem },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": "#20261f" } },
      { id: "color", type: "color-relief", source: "dem", paint: { "color-relief-color": colors(a.coast) } } as any,
      { id: "shade", type: "hillshade", source: "dem", paint: { "hillshade-exaggeration": 0.45, "hillshade-shadow-color": "#2a2f3a" } },
    ],
    terrain: { source: "dem-terrain", exaggeration: 1 },
  };
};

let map: maplibregl.Map;
let terrain = true;
async function show(a: Area) {
  $("info").textContent = "読み込み中 / loading…";
  const w = window as any;
  w.__ready = false;
  try {
    const t0 = performance.now();
    const meta = await register(a);
    map?.remove();
    map = new maplibregl.Map({
      container: "map", style: style(a), center: a.center, zoom: a.zoom, pitch: a.pitch, bearing: a.bearing, maxPitch: 85,
      maxBounds: [[a.bounds[0], a.bounds[1]], [a.bounds[2], a.bounds[3]]], attributionControl: false,
    });
    w.__map = map;
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
    map.addControl(new maplibregl.ScaleControl(), "top-left");
    map.addControl(new maplibregl.AttributionControl({ compact: false, customAttribution:
      "国土地理院 基盤地図情報(数値標高モデル)を加工して作成 / GSI DEM, processed · produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" }), "bottom-right");
    map.on("error", (e) => { (w.__log ??= []).push(String(e.error?.message ?? e)); });
    map.on("click", (e) => {
      const h = map.queryTerrainElevation(e.lngLat);
      $("readout").textContent = `${e.lngLat.lat.toFixed(5)}, ${e.lngLat.lng.toFixed(5)}` + (h == null ? "" : `  ${h.toFixed(1)} m`);
    });
    map.once("idle", () => {
      w.__ready = true; w.__idleMs = Math.round(performance.now() - t0);
      $("info").textContent = `${a.id}.equat ${(meta.bytes / 1e6).toFixed(1)} MB · ${(w.__idleMs / 1000).toFixed(1)} s` + (meta.warnings.length ? ` · ${meta.warnings.join("; ")}` : "");
    });
  } catch (err) {
    $("info").textContent = `読み込めませんでした / could not load ${a.id}.equat: ${String(err)}`;
  }
}

const select = $("area") as HTMLSelectElement;
for (const a of AREAS) select.add(new Option(`${a.ja} / ${a.en}`, a.id));
const current = () => AREAS.find((a) => a.id === select.value) ?? AREAS[0];
select.value = AREAS.some((a) => a.id === location.hash.slice(1)) ? location.hash.slice(1) : AREAS[0].id;
select.onchange = () => { history.replaceState(null, "", `#${select.value}`); void show(current()); };
$("terrain").onclick = () => {
  terrain = !terrain;
  map.setTerrain(terrain ? { source: "dem-terrain", exaggeration: 1 } : null);
  if (!terrain) map.easeTo({ pitch: 0 });
};
$("status").textContent = APPROVAL_NUMBER
  ? `測量法に基づく国土地理院長承認(使用)${APPROVAL_NUMBER} / Approved under the Survey Act: ${APPROVAL_NUMBER}`
  : "準備中のサイトです。測量法に基づく使用承認は申請中です。/ Preparation site: Survey Act use approval applied for.";
($("repo") as HTMLAnchorElement).href = REPO_URL;
void show(current());
