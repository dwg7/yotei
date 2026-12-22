import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol, EqualTilesArchive } from "../work/ext/plugin/build/index.js";
import { open } from "@equat/reader";
import { attachScaleHash } from "../work/ext/scale-hash/src/index";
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

const colors = (coast: boolean): any => ["interpolate", ["linear"], ["elevation"],
  -100, coast ? "#8fb4cf" : "#20261f", 0.3, coast ? "#8fb4cf" : "#20261f", 1.5, "#b9cfa0", 150, "#a9c48c", 450, "#d5cc94",
  850, "#bd9d75", 1300, "#a78c80", 1900, "#f4f2ef"];

const style = (a: Area): maplibregl.StyleSpecification => {
  const dem = { type: "raster-dem" as const, url: `equaltiles://${a.id}`, tileSize: 512, encoding: "terrarium" as const, bounds: a.view };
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

let map: maplibregl.Map | undefined;
let terrain = true;
function setTerrainButton(on: boolean) {
  terrain = on;
  $("terrain").setAttribute("aria-pressed", String(on));
}
// The URL carries the view alone (maplibre-gl-scale-hash); the area follows from the
// position. "#shiripa" and the like, the form used before, still open their area.
function areaOfHash(): Area | undefined {
  const [first, lat, lon] = location.hash.slice(1).split("/");
  if (lon === undefined) return AREAS.find((a) => a.id === first);
  return AREAS.find(({ view: [w, s, e, n] }) => +lon >= w && +lon <= e && +lat >= s && +lat <= n);
}

async function show(a: Area) {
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
    map?.remove();
    map = undefined;
    // the old form (or nothing) is no view: drop it, so the new map starts from the area's own camera
    if (!location.hash.includes("/")) history.replaceState(null, "", location.pathname + location.search);
    map = new maplibregl.Map({
      container: "map", style: style(a), center: a.center, zoom: a.zoom, pitch: a.pitch, bearing: a.bearing, maxPitch: 85,
      maxBounds: [[west, south], [east, north]], attributionControl: false,
    });
    w.__map = map;
    // Seen from straight above, the URL carries a scale (#S25000/...). Tilted over terrain the scale at the screen centre
    // depends on the height there and did not reopen the same view, so a tilted view is written with its zoom.
    const tilted = location.hash.includes("/") ? Number(location.hash.split("/")[4] ?? 0) > 0 : a.pitch > 0;
    const view = attachScaleHash(map, { mode: tilted ? "zoom" : "scale" });
    map.on("moveend", () => view.setMode(map!.getPitch() > 0.5 ? "zoom" : "scale"));
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
    map.addControl(new maplibregl.AttributionControl({ compact: false, customAttribution:
      "国土地理院 基盤地図情報(数値標高モデル)を加工して作成 / GSI DEM, processed · produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" }), "bottom-right");
    map.addControl(new maplibregl.ScaleControl(), "bottom-right"); // added after, so it sits above the attribution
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
    if (a === current) return;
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
$("terrain").title = t("地形の立体表示", "3D terrain");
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
