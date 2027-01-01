// The one place for the things that change at publication time.
/** Survey Act approval number; empty while the application is pending. Put it here, rebuild (tools/build_docs.mjs). */
export const APPROVAL_NUMBER = "";
/** Where the .equat file is; "?data=<url ending in />" overrides it for local testing. */
export const DATA_BASE = "https://data.source.coop/smartmaps/foil4gr1/yotei/";
/** The one data file, <DATA>.equat: all of Japan (Y41), Hokkaido up to Etorofu included. */
export const DATA = "japan";
/** its extent, as in the file's header [west, south, east, north]; Okinotorishima to Minamitorishima */
export const BOUNDS: [number, number, number, number] = [122.8546, 20.3979, 154.0173, 45.6039];
/** what the first view shows: Yonaguni to Etorofu, the Ogasawara Islands included. The whole extent would make the main
 * islands small, for Okinotorishima and Minamitorishima lie far out. */
export const OVERVIEW: [number, number, number, number] = [122.9, 24.0, 149.0, 45.6];
export const REPO_URL = "https://github.com/dwg7/yotei";

/** A place to look at: an entry of the page's menu, under its group, and "#<id>" as an address. */
export interface View { id: string; ja: string; en: string; center: [number, number]; zoom: number; pitch: number; bearing: number; group: Group }
export type Group = "japan" | "hokkaido" | "honshu";
export const GROUPS: Record<Group, { ja: string; en: string }> = {
  japan: { ja: "全国", en: "All of Japan" }, hokkaido: { ja: "北海道", en: "Hokkaido" }, honshu: { ja: "本州", en: "Honshu" },
};
/** the first is the overview (see OVERVIEW) */
export const VIEWS: View[] = [
  { id: "japan", ja: "日本", en: "Japan", center: [136, 35], zoom: 4.5, pitch: 0, bearing: 0, group: "japan" },
  { id: "hokkaido", ja: "北海道全体", en: "All of Hokkaido", center: [143.6, 43.45], zoom: 6.6, pitch: 0, bearing: 0, group: "hokkaido" },
  { id: "yotei", ja: "羊蹄山", en: "Mt. Yotei", center: [140.8114, 42.8266], zoom: 12.6, pitch: 62, bearing: 20, group: "hokkaido" },
  { id: "chikyu", ja: "チキウ岬", en: "Cape Chikyu", center: [140.987, 42.313], zoom: 13.4, pitch: 65, bearing: -70, group: "hokkaido" },
  { id: "shiripa", ja: "シリパ山", en: "Mt. Shiripa", center: [140.772, 43.222], zoom: 13, pitch: 65, bearing: -165, group: "hokkaido" },
  { id: "oshima", ja: "渡島半島", en: "Oshima Peninsula", center: [140.46, 42.02], zoom: 8.8, pitch: 40, bearing: 0, group: "hokkaido" },
  { id: "fuji", ja: "富士山", en: "Mt. Fuji", center: [138.73, 35.33], zoom: 12, pitch: 62, bearing: 0, group: "honshu" },
  { id: "tokyo", ja: "東京低地", en: "Tokyo lowland", center: [139.82, 35.67], zoom: 12.5, pitch: 0, bearing: 0, group: "honshu" },
];
