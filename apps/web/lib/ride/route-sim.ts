import type { LatLng, SimulateKind } from "../contract";

/**
 * Mock route for the demo: MG Road Metro → Indiranagar Metro, Bengaluru.
 * The simulated auto moves along it; "detour" makes it veer north off the route and "long stop"
 * freezes it. In a live ride each position also goes to the server as a `location` event.
 */
export const MOCK_ROUTE: LatLng[] = [
  { lat: 12.9756, lng: 77.6066 },
  { lat: 12.9743, lng: 77.6129 },
  { lat: 12.9729, lng: 77.6174 },
  { lat: 12.9748, lng: 77.6232 },
  { lat: 12.9766, lng: 77.6283 },
  { lat: 12.9781, lng: 77.6331 },
  { lat: 12.9786, lng: 77.6375 },
  { lat: 12.9784, lng: 77.6408 },
];

export const DESTINATION = { name: "Indiranagar Metro", position: MOCK_ROUTE[MOCK_ROUTE.length - 1] as LatLng };

export type SimMode = "driving" | SimulateKind | "arrived";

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
