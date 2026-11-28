import type { LatLng, SimulateKind } from "../contract";

/**
 * Demo route: Koramangala → Indiranagar metro, the same points as the backend's
 * services/api/app/mock_route.py (about 7 km, so the meter fare is ₹126). Keeping them identical
 * matters: in a live ride without GPS these simulated positions go to the server, and its route
 * watcher would flag a detour if they followed a different road.
 */
export const MOCK_ROUTE: LatLng[] = [
  { lat: 12.9352, lng: 77.6245 }, // Koramangala (start)
  { lat: 12.9352, lng: 77.634 },
  { lat: 12.953, lng: 77.634 },
  { lat: 12.953, lng: 77.64 },
  { lat: 12.953, lng: 77.64278 },
  { lat: 12.971, lng: 77.64278 },
  { lat: 12.971, lng: 77.6408 },
  { lat: 12.9784, lng: 77.6408 }, // Indiranagar metro (end)
];

/** Where a ride starts when the phone can't (or may not) say where it is. */
export const FALLBACK_START = { name: "Koramangala", position: MOCK_ROUTE[0] as LatLng };

export const DESTINATION = { name: "Indiranagar Metro", position: MOCK_ROUTE[MOCK_ROUTE.length - 1] as LatLng };

export type SimMode = "driving" | SimulateKind | "arrived" | "live";

export interface SimSnapshot {
  position: LatLng;
  /** Where the auto actually went after leaving the route (detour only). */
  offRoute: LatLng[];
  mode: SimMode;
  progress: number;
}

const DRIVE_SECONDS = 90; // whole route, demo speed
const DETOUR_STEP = { lat: 0.00042, lng: -0.00012 }; // drifting north-west, away from the route

function lerp(a: LatLng, b: LatLng, t: number): LatLng {
  return { lat: a.lat + (b.lat - a.lat) * t, lng: a.lng + (b.lng - a.lng) * t };
}

function segmentLengths(route: LatLng[]): number[] {
  const out: number[] = [];
  for (let i = 1; i < route.length; i += 1) {
    const a = route[i - 1] as LatLng;
    const b = route[i] as LatLng;
    out.push(Math.hypot(b.lat - a.lat, b.lng - a.lng));
  }
  return out;
}

/** Position along the route for progress 0..1. */
export function pointAt(route: LatLng[], progress: number): LatLng {
  const lengths = segmentLengths(route);
  const total = lengths.reduce((s, l) => s + l, 0);
  let target = Math.min(1, Math.max(0, progress)) * total;
  for (let i = 0; i < lengths.length; i += 1) {
    const len = lengths[i] ?? 0;
    if (target <= len) return lerp(route[i] as LatLng, route[i + 1] as LatLng, len === 0 ? 0 : target / len);
    target -= len;
  }
  return route[route.length - 1] as LatLng;
}

/** Tiny external store, read with useSyncExternalStore so only the map re-renders each tick. */
export class RouteSim {
  private snap: SimSnapshot = { position: MOCK_ROUTE[0] as LatLng, offRoute: [], mode: "driving", progress: 0 };
  private listeners = new Set<() => void>();
  private timer: number | null = null;

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = () => this.snap;

  start(onTick?: (s: SimSnapshot) => void, tickMs = 1000) {
    this.stop();
    this.set({ position: MOCK_ROUTE[0] as LatLng, offRoute: [], mode: "driving", progress: 0 });
    this.timer = window.setInterval(() => {
      this.tick(tickMs / 1000);
      onTick?.(this.snap);
    }, tickMs);
  }

  stop() {
    if (this.timer !== null) window.clearInterval(this.timer);
    this.timer = null;
  }

  /** Real GPS: the marker follows the phone instead of the simulation. */
  follow(position: LatLng) {
    this.stop();
    this.set({ position, offRoute: [], mode: "live", progress: this.snap.mode === "live" ? this.snap.progress : 0 });
  }

  setMode(mode: SimulateKind | "driving") {
    if (mode === "driving" && this.snap.mode === "detour") {
      // Back on route: snap to where we left it and forget the off-route trail.
      this.set({ ...this.snap, mode, position: pointAt(MOCK_ROUTE, this.snap.progress), offRoute: [] });
      return;
    }
    this.set({ ...this.snap, mode, offRoute: mode === "detour" ? [this.snap.position] : this.snap.offRoute });
  }

  private tick(seconds: number) {
    const s = this.snap;
    if (s.mode === "arrived" || s.mode === "long_stop") return;
    if (s.mode === "detour") {
      const next = { lat: s.position.lat + DETOUR_STEP.lat * seconds, lng: s.position.lng + DETOUR_STEP.lng * seconds };
      this.set({ ...s, position: next, offRoute: [...s.offRoute, next] });
      return;
    }
    const progress = Math.min(1, s.progress + seconds / DRIVE_SECONDS);
    this.set({ ...s, progress, position: pointAt(MOCK_ROUTE, progress), mode: progress >= 1 ? "arrived" : "driving" });
  }

  private set(next: SimSnapshot) {
    this.snap = next;
    this.listeners.forEach((l) => l());
  }
}
