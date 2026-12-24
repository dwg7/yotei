// The one place for the things that change at publication time.
/** Survey Act approval number; empty while the application is pending. Put it here, rebuild (tools/build_docs.mjs). */
export const APPROVAL_NUMBER = "";
/** Where the .equat files are; "?data=<url ending in />" overrides it for local testing. */
export const DATA_BASE = "https://data.source.coop/smartmaps/foil4gr1/yotei/";
export const REPO_URL = "https://github.com/dwg7/yotei";

// Where each area's data is (and how far the map may move) is read from the record of what the area was made from.
import { window_lonlat as yoteiWindow, view_lonlat as yoteiView } from "../documents/reports/yotei_inventory.json";
import { window_lonlat as chikyuWindow, view_lonlat as chikyuView } from "../documents/reports/chikyu_inventory.json";
import { window_lonlat as shiripaWindow, view_lonlat as shiripaView } from "../documents/reports/shiripa_inventory.json";
import { window_lonlat as oshimaWindow, view_lonlat as oshimaView } from "../documents/reports/oshima_inventory.json";
type Box = [west: number, south: number, east: number, north: number];

export interface Area {
  id: string; ja: string; en: string; /** tab labels */ tab: [ja: string, en: string]; center: [number, number]; zoom: number; pitch: number; bearing: number;
  /** data window */
  bounds: Box;
  /** how far the map may move: about 10 km around the window, made from the same sources at a coarser level */
  view: Box;
  coast: boolean;
}
export const AREAS: Area[] = [
  { id: "yotei", tab: ["羊蹄山", "Yotei"], ja: "羊蹄山", en: "Mt. Yotei", center: [140.8114, 42.8266], zoom: 12.6, pitch: 62, bearing: 20, bounds: yoteiWindow as Box, view: yoteiView as Box, coast: false },
  { id: "chikyu", tab: ["チキウ岬", "Chikyu"], ja: "チキウ岬(室蘭)", en: "Cape Chikyu, Muroran", center: [140.987, 42.313], zoom: 13.4, pitch: 65, bearing: -70, bounds: chikyuWindow as Box, view: chikyuView as Box, coast: true },
  { id: "shiripa", tab: ["シリパ山", "Shiripa"], ja: "シリパ山(余市)", en: "Mt. Shiripa, Yoichi", center: [140.772, 43.222], zoom: 13, pitch: 65, bearing: -165, bounds: shiripaWindow as Box, view: shiripaView as Box, coast: true },
  // the wide one: last, so that an address inside a smaller area as well opens the smaller one
  { id: "oshima", tab: ["渡島", "Oshima"], ja: "渡島半島", en: "Oshima Peninsula", center: [140.46, 42.02], zoom: 8.8, pitch: 40, bearing: 0, bounds: oshimaWindow as Box, view: oshimaView as Box, coast: true },
];
