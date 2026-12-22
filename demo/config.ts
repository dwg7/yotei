// The one place for the things that change at publication time.
/** Survey Act approval number; empty while the application is pending. Put it here, rebuild (tools/build_docs.mjs). */
export const APPROVAL_NUMBER = "";
/** Where the .equat files are; "?data=<url ending in />" overrides it for local testing. */
export const DATA_BASE = "https://data.source.coop/smartmaps/foil4gr1/yotei/";
export const REPO_URL = "https://github.com/dwg7/yotei";

export interface Area {
  id: string; ja: string; en: string; /** tab labels */ tab: [ja: string, en: string]; center: [number, number]; zoom: number; pitch: number; bearing: number;
  /** data window (west, south, east, north) */
  bounds: [number, number, number, number];
  /** how far the map may move: about 10 km around the window, where the coarse levels carry GLO-30. Yotei stops at
   *  141°E and 43°N: its GLO-30 input is the one 1° cell west and south of those lines. */
  view: [number, number, number, number];
  coast: boolean;
}
export const AREAS: Area[] = [
  { id: "yotei", tab: ["羊蹄山", "Yotei"], ja: "羊蹄山", en: "Mt. Yotei", center: [140.8114, 42.8266], zoom: 12.6, pitch: 62, bearing: 20, bounds: [140.69, 42.735, 140.933, 42.915], view: [140.567, 42.645, 140.999, 42.999], coast: false },
  { id: "chikyu", tab: ["チキウ岬", "Chikyu"], ja: "チキウ岬(室蘭)", en: "Cape Chikyu, Muroran", center: [140.987, 42.313], zoom: 13.4, pitch: 65, bearing: -70, bounds: [140.935, 42.275, 141.03, 42.351], view: [140.812, 42.185, 141.153, 42.441], coast: true },
  { id: "shiripa", tab: ["シリパ山", "Shiripa"], ja: "シリパ山(余市)", en: "Mt. Shiripa, Yoichi", center: [140.737, 43.228], zoom: 13.4, pitch: 65, bearing: -165, bounds: [140.677, 43.187, 140.773, 43.255], view: [140.554, 43.097, 140.896, 43.345], coast: true },
];
