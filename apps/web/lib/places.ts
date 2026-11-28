import type { LatLng } from "./contract";

/**
 * Places on the ride map: police stations near her (live from OpenStreetMap data, through Photon and
 * then the Overpass API) and the homes of her contacts (pinned by her in setup, kept on this phone only).
 *
 * Nothing here ever throws: a map with fewer pins is fine, a crashed ride screen is not.
 */

export interface Place {
  id: string;
  name: string;
  position: LatLng;
}

export interface Home extends Place {
  /** Which contact lives here, e.g. "Priya". */
  label: string;
}

/** Police stations along the demo route (Koramangala → Indiranagar), used for the demo and when offline. */
export const DEMO_POLICE: Place[] = [
  { id: "demo-ps-koramangala", name: "Koramangala Police Station", position: { lat: 12.9339, lng: 77.6218 } },
  { id: "demo-ps-ejipura", name: "Viveknagar Police Station", position: { lat: 12.9479, lng: 77.6237 } },
  { id: "demo-ps-hal", name: "HAL Airport Police Station", position: { lat: 12.9606, lng: 77.6488 } },
  { id: "demo-ps-indiranagar", name: "Indiranagar Police Station", position: { lat: 12.9719, lng: 77.6368 } },
];

/** The demo ride's contacts ("Mom, Priya") need homes on the map too. */
export const DEMO_HOMES: Home[] = [
  { id: "demo-home-priya", label: "Priya", name: "Domlur", position: { lat: 12.9612, lng: 77.6359 } },
  { id: "demo-home-mom", label: "Mom", name: "Ejipura", position: { lat: 12.9436, lng: 77.6301 } },
];

const RADIUS_M = 3500;
/** Rounding her position moves the search centre by up to about 0.8 km: look this much further, then keep only what is within RADIUS_M of her real position. */
const COARSE_SLACK_M = 1200;
/** Don't ask OpenStreetMap again until she has moved this far. */
export const REFETCH_AFTER_M = 700;
const TIMEOUT_MS = 8000;
const MAX_STATIONS = 8;
/** The demo pins only make sense if she is somewhere near them. */
const DEMO_AREA_M = 8000;

/**
 * What leaves the phone for a map service: her position rounded to about 1 km (two decimals), so the service learns
 * the neighbourhood, not the street. The exact position is only used here, to keep the results that are really near.
 */
export function coarse(p: LatLng): LatLng {
  const round = (n: number) => Math.round(n * 100) / 100;
  return { lat: round(p.lat), lng: round(p.lng) };
}

/** Great-circle distance in metres. */
export function distanceM(a: LatLng, b: LatLng): number {
  const R = 6_371_000;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLng = toRad(b.lng - a.lng);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a.lat)) * Math.cos(toRad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function byDistance<T extends Place>(places: T[], from: LatLng): T[] {
  return [...places].sort((a, b) => distanceM(from, a.position) - distanceM(from, b.position));
}

/** The demo stations, but only when she is near Koramangala / Indiranagar (never pins in the wrong city). */
export function fallbackPolice(near: LatLng): Place[] {
  return DEMO_POLICE.some((p) => distanceM(near, p.position) <= DEMO_AREA_M) ? byDistance(DEMO_POLICE, near) : [];
}

interface OverpassElement {
  id: number;
  type: string;
  lat?: number;
  lon?: number;
  center?: { lat: number; lon: number };
  tags?: Record<string, string>;
}

/** Turn an Overpass answer into map places, nearest first. Exported for tests. */
export function parseOverpass(json: unknown, near: LatLng): Place[] {
  const elements = (json as { elements?: OverpassElement[] } | null)?.elements;
  if (!Array.isArray(elements)) return [];
  const places: Place[] = [];
  for (const el of elements) {
    const lat = el.lat ?? el.center?.lat;
    const lng = el.lon ?? el.center?.lon;
    if (typeof lat !== "number" || typeof lng !== "number") continue;
    const name = el.tags?.["name:en"] ?? el.tags?.name ?? "Police station";
    places.push({ id: `osm-${el.type}-${el.id}`, name, position: { lat, lng } });
  }
  return byDistance(places, near).slice(0, MAX_STATIONS);
}

interface PhotonFeature {
  geometry?: { coordinates?: [number, number] };
  properties?: Record<string, string | number | undefined>;
}

/** Photon results tagged amenity=police, within reach, nearest first, without duplicates. Exported for tests. */
export function parsePhotonPolice(json: unknown, near: LatLng): Place[] {
  const features = (json as { features?: PhotonFeature[] } | null)?.features;
  if (!Array.isArray(features)) return [];
  const seen = new Set<string>();
  const places: Place[] = [];
  for (const f of features) {
    const c = f.geometry?.coordinates;
    const p = f.properties ?? {};
    if (!c || p.osm_value !== "police") continue;
    const position = { lat: c[1], lng: c[0] };
    if (distanceM(near, position) > RADIUS_M) continue;
    const id = `osm-${String(p.osm_type ?? "x").toLowerCase()}-${p.osm_id ?? `${c[1]},${c[0]}`}`;
    const key = `${String(p.name ?? "")}@${position.lat.toFixed(4)},${position.lng.toFixed(4)}`;
    if (seen.has(id) || seen.has(key)) continue;
    seen.add(id);
    seen.add(key);
    places.push({ id, name: typeof p.name === "string" && p.name ? p.name : "Police station", position });
  }
  return byDistance(places, near).slice(0, MAX_STATIONS);
}

async function fromPhoton(near: LatLng, fetcher: typeof fetch): Promise<Place[]> {
  const sent = coarse(near);
  const params = new URLSearchParams({
    q: "police",
    osm_tag: "amenity:police",
    lat: String(sent.lat),
    lon: String(sent.lng),
    limit: "20",
    lang: "en",
    zoom: "14",
    location_bias_scale: "0.1",
  });
  const res = await fetcher(`https://photon.komoot.io/api/?${params}`, { signal: AbortSignal.timeout(TIMEOUT_MS) });
  return res.ok ? parsePhotonPolice(await res.json(), near) : [];
}

async function fromOverpass(near: LatLng, fetcher: typeof fetch): Promise<Place[]> {
  const { lat, lng } = coarse(near);
  const reach = RADIUS_M + COARSE_SLACK_M;
  const query =
    `[out:json][timeout:8];(` +
    `node["amenity"="police"](around:${reach},${lat},${lng});` +
    `way["amenity"="police"](around:${reach},${lat},${lng});` +
    `);out center 30;`;
  const res = await fetcher("https://overpass-api.de/api/interpreter", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: `data=${encodeURIComponent(query)}`,
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  return res.ok ? parseOverpass(await res.json(), near).filter((p) => distanceM(near, p.position) <= RADIUS_M) : [];
}

export interface PoliceResult {
  places: Place[];
  source: "osm" | "fallback";
}

let cache: { center: LatLng; result: PoliceResult } | null = null;

/** For tests. */
export function resetPoliceCache() {
  cache = null;
}

/**
 * Police stations within about 3.5 km, from OpenStreetMap data (free, no key): Photon first, the
 * Overpass API if Photon has nothing. Cached until she moves 700 m. Offline, slow or empty: the
 * demo stations if she is near them, otherwise none.
 */
export async function nearbyPolice(near: LatLng, fetcher: typeof fetch = fetch): Promise<PoliceResult> {
  if (cache && distanceM(cache.center, near) < REFETCH_AFTER_M) return cache.result;
  let places: Place[] = [];
  for (const source of [fromPhoton, fromOverpass]) {
    try {
      places = await source(near, fetcher);
    } catch {
      places = [];
    }
    if (places.length > 0) break;
  }
  const result: PoliceResult = places.length > 0 ? { places, source: "osm" } : { places: fallbackPolice(near), source: "fallback" };
  // Only cache real answers, so a failed lookup is tried again on the next move.
  if (result.source === "osm") cache = { center: near, result };
  return result;
}

export interface PlaceHit {
  name: string;
  detail: string;
  position: LatLng;
}

/**
 * Find a place by name, for pinning a contact's home in setup. Uses Photon (komoot's OpenStreetMap search,
 * no key). Only the words she types are sent; the pin itself is stored on this phone.
 */
export async function searchPlace(q: string, near?: LatLng, fetcher: typeof fetch = fetch): Promise<PlaceHit[]> {
  const text = q.trim();
  if (text.length < 3) return [];
  const params = new URLSearchParams({ q: text, limit: "5", lang: "en" });
  if (near) {
    const sent = coarse(near);
    params.set("lat", String(sent.lat));
    params.set("lon", String(sent.lng));
  }
  try {
    const res = await fetcher(`https://photon.komoot.io/api/?${params}`, { signal: AbortSignal.timeout(TIMEOUT_MS) });
    if (!res.ok) return [];
    const json = (await res.json()) as {
      features?: { geometry?: { coordinates?: [number, number] }; properties?: Record<string, string | undefined> }[];
    };
    return (json.features ?? []).flatMap((f) => {
      const c = f.geometry?.coordinates;
      if (!c) return [];
      const p = f.properties ?? {};
      const name = p.name ?? p.street ?? p.district ?? "Pinned place";
      const detail = [p.district ?? p.locality, p.city ?? p.county, p.state].filter(Boolean).join(", ");
      return [{ name, detail, position: { lat: c[1], lng: c[0] } }];
    });
  } catch {
    return [];
  }
}
