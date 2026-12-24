import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol, EqualTilesArchive } from "../work/ext/plugin/build/index.js";
import { open } from "@equat/reader";
import { ScaleDenominatorControl } from "../work/ext/scale-control/src/index";
import { APPROVAL_NUMBER, DATA_BASE, AREAS, REPO_URL, type Area } from "./config";

maplibregl.setWorkerUrl(new URL("maplibre-gl-worker.mjs", location.href).href);
const q = new URLSearchParams(location.search);
const base = q.get("data") ?? DATA_BASE;
const $ = (id: string) => document.getElementById(id)!;
// one language on screen, the browser's choice
const ja = navigator.language.startsWith("ja");
const t = (j: string, e: string) => (ja ? j : e);
document.documentElement.lang = t("ja", "en");

// A function cannot be sent to a Web Worker, so tiles are built in this thread (workers: 0).
const protocol = new Protocol({ workers: 0, demWorkers: 0, prefetch: false });
maplibregl.addProtocol("equaltiles", protocol.tile);

const opened = new Map<string, Promise<{ bytes: number; warnings: string[] }>>();
function register(a: Area) {
  let p = opened.get(a.id);
  if (!p) {
    p = (async () => {
      const eq = await open(new URL(`${a.id}.equat`, base).href);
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

// Hypsometric tints in the Swiss manner (pale lowland greens, warm heights, warm light and cool shade from three
// directions). Own values, CC0 like the code. Inland, 0 m means no data and shows dark; at the coast 0 m is the sea, painted
// by the water layer below, and the low ground beside it is lowland green from the bottom.
// All three lights stand at 30 degrees: in multidirectional shading flat ground then gets no light or shade at all and shows
// the tint itself (a light at 45 degrees lays a pale veil over it).
const LOW = "#98ba8e";
const colors = (coast: boolean): any => ["interpolate", ["linear"], ["elevation"],
  -100, coast ? LOW : "#20261f", 0.3, coast ? LOW : "#20261f", 1.5, LOW, 120, "#acc68e", 320, "#cdcd8e", 600, "#dcbd82", 950, "#d3ae86",
  1350, "#b9998f", 1650, "#d6cbc7", 1900, "#fbfaf7"];
// The sea and the river surfaces in the laser data sit at 0 to a few tens of centimetres, the plains behind mostly above
// half a metre. Water is painted over the shade, so that it keeps its own colour: the deep blue of dorayaki.
const WATER = "#14304a";
const water: any = ["interpolate", ["linear"], ["elevation"], -100, WATER, 0.4, WATER, 0.6, "rgba(20, 48, 74, 0)"];

const style = (a: Area): maplibregl.StyleSpecification => {
  const dem = { type: "raster-dem" as const, url: `equaltiles://${a.id}`, tileSize: 512, encoding: "terrarium" as const, bounds: a.view };
  return {
    version: 8,
    sources: { dem, "dem-terrain": dem },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": "#20261f" } },
      { id: "color", type: "color-relief", source: "dem", paint: { "color-relief-color": colors(a.coast) } } as any,
      { id: "shade", type: "hillshade", source: "dem", paint: {
        "hillshade-method": "multidirectional", "hillshade-exaggeration": 0.4,
        "hillshade-illumination-direction": [315, 270, 0], "hillshade-illumination-altitude": [30, 30, 30],
        "hillshade-highlight-color": ["rgba(255, 241, 201, 0.5)", "rgba(255, 217, 160, 0.5)", "rgba(255, 255, 255, 0.4)"],
        "hillshade-shadow-color": ["rgba(60, 72, 110, 0.7)", "rgba(85, 72, 110, 0.5)", "rgba(55, 95, 100, 0.5)"],
      } } as any,
      ...(a.coast ? [{ id: "water", type: "color-relief", source: "dem", paint: { "color-relief-color": water } } as any] : []),
    ],
    terrain: { source: "dem-terrain", exaggeration: 1 },
  };
};

let map: maplibregl.Map | undefined;
let terrain = true;
function setTerrainButton(on: boolean) {
  terrain = on;
  $("terrain").setAttribute("aria-pressed", String(on));
}
// The URL carries the view alone (maplibre-gl-scale-denominator-control); the area follows from the
// position. "#shiripa" and the like, the form used before, still open their area.
function areaOfHash(): Area | undefined {
  const [first, lat, lon] = location.hash.slice(1).split("/");
  if (lon === undefined) return AREAS.find((a) => a.id === first);
  // the margins (view) overlap, so the data windows are asked first
  const has = ([w, s, e, n]: Area["view"]) => +lon >= w && +lon <= e && +lat >= s && +lat <= n;
  return AREAS.find((a) => has(a.bounds)) ?? AREAS.find((a) => has(a.view));
}

let request = 0;       // the latest choice of area: a slower, earlier load must not take the map from it
let failed = false;    // the current area did not load: its tab tries again
async function show(a: Area) {
  const mine = ++request;
  failed = false;
  $("panel").classList.add("loading");
  $("info").textContent = "";
  $("readout").hidden = $("error").hidden = true;
  setTerrainButton(true);
  for (const b of $("areas").children) b.setAttribute("aria-pressed", String((b as HTMLElement).dataset.id === a.id));
  const w = window as any;
  w.__ready = false;
  try {
    const t0 = performance.now();
    const [west, south, east, north] = a.view;
    const meta = await register(a);
    if (mine !== request) return;
    map?.remove();
    map = undefined;
    // the old form (or nothing) is no view: drop it, so the new map starts from the area's own camera
    if (!location.hash.includes("/")) history.replaceState(null, "", location.pathname + location.search);
    map = new maplibregl.Map({
      container: "map", style: style(a), center: a.center, zoom: a.zoom, pitch: a.pitch, bearing: a.bearing, maxPitch: 85,
      maxBounds: [[west, south], [east, north]], attributionControl: false,
    });
    w.__map = map;
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
    map.addControl(new maplibregl.AttributionControl({ compact: false, customAttribution:
      "国土地理院 基盤地図情報(数値標高モデル)を加工して作成 / GSI DEM, processed · produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" }), "bottom-right");
    map.addControl(new maplibregl.ScaleControl(), "bottom-right"); // added after, so it sits above the attribution
    map.addControl(new ScaleDenominatorControl(), "bottom-right"); // 1:25,000; keeps the URL hash; above the scale bar
    map.on("error", (e) => { (w.__log ??= []).push(String(e.error?.message ?? e)); });
    map.on("click", (e) => {
      const h = map.queryTerrainElevation(e.lngLat);
      $("readout").textContent = (h == null ? "" : `${h.toFixed(1)} m  ·  `) + `${e.lngLat.lat.toFixed(5)}, ${e.lngLat.lng.toFixed(5)}`;
      $("readout").hidden = false;
    });
    map.once("idle", () => {
      $("panel").classList.remove("loading");
      if (!location.hash) map?.fire("moveend"); // write the first view into the URL
      w.__ready = true; w.__idleMs = Math.round(performance.now() - t0);
      $("info").textContent = `${a.id}.equat ${(meta.bytes / 1e6).toFixed(1)} MB · ${(w.__idleMs / 1000).toFixed(1)} s` + (meta.warnings.length ? ` · ${meta.warnings.join("; ")}` : "");
    });
  } catch (err) {
    if (mine !== request) return;
    failed = true;
    map?.remove();     // not the previous area under the new tab
    map = undefined;
    $("panel").classList.remove("loading");
    $("error").textContent = t("読み込めませんでした", "Could not load") + ` ${a.id}.equat: ${String(err)}`;
    $("error").hidden = false;
  }
}

let current = areaOfHash() ?? AREAS[0];
for (const a of AREAS) {
  const b = document.createElement("button");
  b.dataset.id = a.id;
  b.textContent = t(...a.tab);
  b.title = t(a.ja, a.en);
  b.onclick = () => {
    if (a === current && !failed) return;
    current = a;
    history.replaceState(null, "", location.pathname + location.search);
    void show(a);
  };
  $("areas").append(b);
}
$("terrain").onclick = () => {
  setTerrainButton(!terrain);
  if (!map) return;
  map.setTerrain(terrain ? { source: "dem-terrain", exaggeration: 1 } : null);
  map.easeTo({ pitch: terrain ? current.pitch : 0 });
};
$("about").onclick = () => {
  const open = $("more").hidden;
  $("more").hidden = !open;
  $("about").setAttribute("aria-expanded", String(open));
};
$("about").title = t("このサイトについて", "About");
$("terrain").textContent = t("傾ける", "Tilt");
$("terrain").title = t("地形を傾けて表示", "Tilt the terrain");
$("lead").textContent = t(
  "地理院の標高を、面積が等しいタイル(EqualTiles)に一度だけ再標本化した試作。範囲の外は粗いデータ(GLO-30)。地図をクリックすると標高。",
  "A prototype: GSI elevation resampled once onto equal-area tiles (EqualTiles). Coarse GLO-30 outside each area. Click the map for a height.");
// The approval wording is the Japanese legal one, whatever the language.
const approved = APPROVAL_NUMBER && `測量法に基づく国土地理院長承認(使用)${APPROVAL_NUMBER}`;
$("status").textContent = approved || t("使用承認 申請中", "Approval pending");
$("approval").textContent = approved || t("準備中のサイトです。測量法に基づく使用承認は申請中です。", "Preparation site: approval to use the data under Japan's Survey Act has been applied for.");
($("repo") as HTMLAnchorElement).href = REPO_URL;
// Added before any map attaches its own listener: removing the map here keeps the old one from pulling a view of
// another area back inside its own limits.
addEventListener("hashchange", () => {
  const a = areaOfHash();
  if (!a || a === current) return;
  map?.remove();
  map = undefined;
  current = a;
  void show(a);
});
void show(current);
