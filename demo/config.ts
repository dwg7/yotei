// The one place for the things that change at publication time.
/** Survey Act approval number; empty while the application is pending. Put it here, rebuild (tools/build_docs.mjs). */
export const APPROVAL_NUMBER = "";
/** Where the .equat file is; "?data=<url ending in />" overrides it for local testing. */
export const DATA_BASE = "https://data.source.coop/smartmaps/foil4gr1/yotei/";
/** The one data file, <DATA>.equat: the whole of Hokkaido up to Etorofu (Y38). */
export const DATA = "hokkaido";
/** its extent, as in the file's header [west, south, east, north] */
export const BOUNDS: [number, number, number, number] = [139.2297, 41.3088, 149.0228, 45.6039];
export const REPO_URL = "https://github.com/dwg7/yotei";

/** A place to look at: a button of the page, and "#<id>" as an address. */
export interface View { id: string; ja: string; en: string; center: [number, number]; zoom: number; pitch: number; bearing: number }
export const VIEWS: View[] = [
  { id: "hokkaido", ja: "北海道", en: "Hokkaido", center: [143.6, 43.45], zoom: 6.6, pitch: 0, bearing: 0 },
  { id: "yotei", ja: "羊蹄山", en: "Yotei", center: [140.8114, 42.8266], zoom: 12.6, pitch: 62, bearing: 20 },
  { id: "chikyu", ja: "チキウ岬", en: "Chikyu", center: [140.987, 42.313], zoom: 13.4, pitch: 65, bearing: -70 },
  { id: "shiripa", ja: "シリパ山", en: "Shiripa", center: [140.772, 43.222], zoom: 13, pitch: 65, bearing: -165 },
  { id: "oshima", ja: "渡島", en: "Oshima", center: [140.46, 42.02], zoom: 8.8, pitch: 40, bearing: 0 },
];
