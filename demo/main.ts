import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol, EqualTilesArchive } from "../work/ext/plugin/build/index.js";
import { open } from "@equat/reader";
import { ScaleDenominatorControl } from "../work/ext/scale-control/src/index";
import { APPROVAL_NUMBER, BOUNDS, DATA, DATA_BASE, REPO_URL, VIEWS, type View } from "./config";

maplibregl.setWorkerUrl(new URL("maplibre-gl-worker.mjs", location.href).href);
const q = new URLSearchParams(location.search);
const base = q.get("data") ?? DATA_BASE;
const $ = (id: string) => document.getElementById(id)!;
// one language on screen, the browser's choice
const ja = navigator.language.startsWith("ja");
const t = (j: string, e: string) => (ja ? j : e);
document.documentElement.lang = t("ja", "en");

// A function cannot be sent to a Web Worker, so tiles are built in this thread (workers: 0).
const protocol = new Protocol({
  workers: 0, demWorkers: 0, prefetch: false,
  // read elevation as fine as the screen needs (the default is one order coarser); only the protocol looks at this
  dem: { orderOffset: 0 },
});
maplibregl.addProtocol("equaltiles", protocol.tile);

async function register(): Promise<{ bytes: number; warnings: string[] }> {
  const eq = await open(new URL(`${DATA}.equat`, base).href);
  // the page writes the attribution itself (below), so the file's own line is not shown twice
  const index = { ...(eq.getIndex() as any), attribution: undefined };
  protocol.add(new (EqualTilesArchive as any)(DATA, {
    index, readTile: (f: number, o: number, x: number, y: number) => eq.getTile(f, o, x, y, { decompress: true }),
  }));
  return { bytes: index.bytes as number, warnings: eq.warnings };
}

// Hypsometric tints in the Swiss manner (pale lowland greens, warm heights, warm light and cool shade from three
// directions). Own values, CC0 like the code. 0 m is the sea, painted by the water layer
// below, and the low ground beside it is lowland green from the bottom.
// All three lights stand at 30 degrees: in multidirectional shading flat ground then gets no light or shade at all and shows
// the tint itself (a light at 45 degrees lays a pale veil over it).
const LOW = "#98ba8e";
const colors: any = ["interpolate", ["linear"], ["elevation"],
  -100, LOW, 1.5, LOW, 120, "#acc68e", 320, "#cdcd8e", 600, "#dcbd82", 950, "#d3ae86",
  1350, "#b9998f", 1650, "#d6cbc7", 1900, "#fbfaf7"];
// The sea and the river surfaces in the laser data sit at 0 to a few tens of centimetres, the plains behind mostly above
// half a metre. Water is painted over the shade, so that it keeps its own colour: the deep blue of dorayaki.
const WATER = "#14304a";
const water: any = ["interpolate", ["linear"], ["elevation"], -100, WATER, 0.4, WATER, 0.6, "rgba(20, 48, 74, 0)"];

const style = (): maplibregl.StyleSpecification => {
  const dem = { type: "raster-dem" as const, url: `equaltiles://${DATA}`, tileSize: 512, encoding: "terrarium" as const, bounds: BOUNDS };
  return {
    version: 8,
    sources: { dem, "dem-terrain": dem },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": WATER } },
      { id: "color", type: "color-relief", source: "dem", paint: { "color-relief-color": colors } } as any,
      { id: "shade", type: "hillshade", source: "dem", paint: {
        "hillshade-method": "multidirectional", "hillshade-exaggeration": 0.4,
        "hillshade-illumination-direction": [315, 270, 0], "hillshade-illumination-altitude": [30, 30, 30],
        "hillshade-highlight-color": ["rgba(255, 241, 201, 0.5)", "rgba(255, 217, 160, 0.5)", "rgba(255, 255, 255, 0.4)"],
        "hillshade-shadow-color": ["rgba(60, 72, 110, 0.7)", "rgba(85, 72, 110, 0.5)", "rgba(55, 95, 100, 0.5)"],
      } } as any,
      { id: "water", type: "color-relief", source: "dem", paint: { "color-relief-color": water } } as any,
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
// The URL carries the camera (maplibre-gl-scale-denominator-control). "#shiripa" and the like open a view by name.
const named = (): View | undefined => VIEWS.find((v) => v.id === location.hash.slice(1));
const camera = ({ center, zoom, pitch, bearing }: View) => ({ center, zoom, pitch, bearing });
const [west, south, east, north] = BOUNDS;

// no flight: it would fetch tiles all the way. The overview takes the zoom that shows the whole extent.
function look(m: maplibregl.Map, v: View) {
  if (v === VIEWS[0]) m.fitBounds(BOUNDS, { padding: 20, pitch: 0, bearing: 0, animate: false });
  else m.jumpTo(camera(v));
}

async function start() {
  const w = window as any;
  w.__ready = false;
  $("panel").classList.add("loading");
  $("error").hidden = true;
  try {
    const t0 = performance.now();
    const meta = await register();
    const first = named() ?? VIEWS[0];
    // a name (or nothing) is no camera: drop it, so the map starts from the view's own
    if (!location.hash.includes("/")) history.replaceState(null, "", location.pathname + location.search);
    const m = map = new maplibregl.Map({
      container: "map", style: style(), ...camera(first), maxPitch: 85,
      maxBounds: [[west - 1, south - 1], [east + 1, north + 1]], attributionControl: false,
    });
    w.__map = m;
    if (!location.hash) look(m, first);
    m.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
    m.addControl(new maplibregl.AttributionControl({ compact: false, customAttribution:
      "国土地理院 基盤地図情報(数値標高モデル)を加工して作成 / GSI DEM, processed · produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" }), "bottom-right");
    m.addControl(new maplibregl.ScaleControl(), "bottom-right"); // added after, so it sits above the attribution
    m.addControl(new ScaleDenominatorControl(), "bottom-right"); // 1:25,000; keeps the URL hash; above the scale bar
    m.on("error", (e) => { (w.__log ??= []).push(String(e.error?.message ?? e)); });
    m.on("click", (e) => {
      const h = m.queryTerrainElevation(e.lngLat);
      $("readout").textContent = (h == null ? "" : `${h.toFixed(1)} m  ·  `) + `${e.lngLat.lat.toFixed(5)}, ${e.lngLat.lng.toFixed(5)}`;
      $("readout").hidden = false;
    });
    m.on("dataloading", () => $("panel").classList.add("loading"));
    m.on("idle", () => $("panel").classList.remove("loading"));
    m.once("idle", () => {
      if (!location.hash) m.fire("moveend"); // write the first view into the URL
      w.__ready = true; w.__idleMs = Math.round(performance.now() - t0);
      $("info").textContent = `${DATA}.equat ${(meta.bytes / 1e9).toFixed(2)} GB · ${(w.__idleMs / 1000).toFixed(1)} s` + (meta.warnings.length ? ` · ${meta.warnings.join("; ")}` : "");
    });
  } catch (err) {
    $("panel").classList.remove("loading");
    $("error").textContent = t("読み込めませんでした", "Could not load") + ` ${DATA}.equat: ${String(err)}`;
    $("error").hidden = false;
  }
}

function go(v: View) {
  if (!map) { void start(); return; } // the file did not load: try again
  $("readout").hidden = true;
  // the overview is flat; everywhere else the terrain stands
  if (v.pitch && !terrain) { setTerrainButton(true); map.setTerrain({ source: "dem-terrain", exaggeration: 1 }); }
  look(map, v);
}
for (const v of VIEWS) {
  const b = document.createElement("button");
  b.textContent = t(v.ja, v.en);
  b.onclick = () => go(v);
  $("views").append(b);
}
$("terrain").onclick = () => {
  setTerrainButton(!terrain);
  if (!map) return;
  map.setTerrain(terrain ? { source: "dem-terrain", exaggeration: 1 } : null);
  map.easeTo({ pitch: terrain ? 60 : 0 });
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
  "地理院の標高を、面積が等しいタイル(EqualTiles)に一度だけ再標本化した試作。北海道全域(択捉島まで)、最も細かいところで約 1.5 m。海は GLO-30。地図をクリックすると標高。",
  "A prototype: GSI elevation resampled once onto equal-area tiles (EqualTiles). All of Hokkaido up to Etorofu, about 1.5 m at the finest; the sea is GLO-30. Click the map for a height.");
// The approval wording is the Japanese legal one, whatever the language.
const approved = APPROVAL_NUMBER && `測量法に基づく国土地理院長承認(使用)${APPROVAL_NUMBER}`;
$("status").textContent = approved || t("使用承認 申請中", "Approval pending");
$("approval").textContent = approved || t("準備中のサイトです。測量法に基づく使用承認は申請中です。", "Preparation site: approval to use the data under Japan's Survey Act has been applied for.");
($("repo") as HTMLAnchorElement).href = REPO_URL;
addEventListener("hashchange", () => { const v = named(); if (v) go(v); });
void start();
