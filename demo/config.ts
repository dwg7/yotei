// The one place for the things that change at publication time.
/** Survey Act approval number; empty while the application is pending. Put it here, rebuild (tools/build_docs.mjs). */
export const APPROVAL_NUMBER = "";
/** Where the .equat files are; "?data=<url ending in />" overrides it for local testing. */
export const DATA_BASE = "https://data.source.coop/smartmaps/foil4gr1/yotei/";
export const REPO_URL = "https://github.com/dwg7/yotei";

export interface Area {
  id: string; ja: string; en: string; /** tab labels */ tab: [ja: string, en: string]; center: [number, number]; zoom: number; pitch: number; bearing: number;
  /** data window (west, south, east, north); the map is kept inside it */
  bounds: [number, number, number, number];
  coast: boolean;
}
export const AREAS: Area[] = [
  { id: "yotei", tab: ["羊蹄山", "Yotei"], ja: "羊蹄山", en: "Mt. Yotei", center: [140.8114, 42.8266], zoom: 12.6, pitch: 62, bearing: 20, bounds: [140.69, 42.735, 140.933, 42.915], coast: false },
  { id: "chikyu", tab: ["チキウ岬", "Chikyu"], ja: "チキウ岬(室蘭)", en: "Cape Chikyu, Muroran", center: [140.987, 42.313], zoom: 13.4, pitch: 65, bearing: -70, bounds: [140.935, 42.275, 141.03, 42.351], coast: true },
  { id: "shiripa", tab: ["シリパ山", "Shiripa"], ja: "シリパ山(余市)", en: "Mt. Shiripa, Yoichi", center: [140.737, 43.228], zoom: 13.4, pitch: 65, bearing: -165, bounds: [140.677, 43.187, 140.773, 43.255], coast: true },
];
