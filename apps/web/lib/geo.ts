"use client";

import type { LatLng } from "./contract";

/** Why we couldn't use the phone's position (shown to her in plain words). */
export type LocateFailure = "unsupported" | "denied" | "unavailable" | "timeout";

export type LocateResult = { ok: true; position: LatLng } | { ok: false; reason: LocateFailure };

const LOCATE_TIMEOUT_MS = 8000;

function geolocation(): Geolocation | null {
  if (typeof window === "undefined" || !window.isSecureContext || !("geolocation" in navigator)) return null;
  return navigator.geolocation;
}

function reasonFor(err: GeolocationPositionError): LocateFailure {
  if (err.code === err.PERMISSION_DENIED) return "denied";
  if (err.code === err.TIMEOUT) return "timeout";
  return "unavailable";
}

/**
 * Ask once for where the phone is. The browser shows its permission prompt the first time; it
 * only works over HTTPS (or localhost). Never throws and never waits longer than 8 s, so a ride
 * can always start: the caller falls back to the demo start point.
 */
export function locateOnce(): Promise<LocateResult> {
  const geo = geolocation();
  if (!geo) return Promise.resolve({ ok: false, reason: "unsupported" });
  return new Promise((resolve) => {
    let done = false;
    const finish = (r: LocateResult) => {
      if (done) return;
      done = true;
      window.clearTimeout(guard);
      resolve(r);
    };
    // Belt and braces: some browsers never call back when the prompt is ignored.
    const guard = window.setTimeout(() => finish({ ok: false, reason: "timeout" }), LOCATE_TIMEOUT_MS + 500);
    geo.getCurrentPosition(
      (pos) => finish({ ok: true, position: { lat: pos.coords.latitude, lng: pos.coords.longitude } }),
      (err) => finish({ ok: false, reason: reasonFor(err) }),
      { enableHighAccuracy: true, timeout: LOCATE_TIMEOUT_MS, maximumAge: 60_000 },
    );
  });
}

/** Follow the phone's position during a ride. Returns a function that stops watching. */
export function watchPosition(onPosition: (p: LatLng) => void): () => void {
  const geo = geolocation();
  if (!geo) return () => undefined;
  const id = geo.watchPosition(
    (pos) => onPosition({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
    () => undefined, // a lost fix just means no update; the ride carries on
    { enableHighAccuracy: true, maximumAge: 5_000 },
  );
  return () => geo.clearWatch(id);
}

export function failureText(reason: LocateFailure): string {
  switch (reason) {
    case "denied":
      return "Location is off for Hera";
    case "unsupported":
      return "This browser can't share location";
    case "timeout":
    case "unavailable":
      return "Couldn't find your location";
  }
}
