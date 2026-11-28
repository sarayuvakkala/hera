import { describe, expect, it } from "vitest";
import { DESTINATION, FALLBACK_START, MOCK_ROUTE } from "@/lib/ride/route-sim";
import { locateOnce } from "@/lib/geo";
import { meterFare } from "@/lib/contract";

/** Great-circle distance in km. */
function km(a: { lat: number; lng: number }, b: { lat: number; lng: number }): number {
  const R = 6371;
  const dLat = ((b.lat - a.lat) * Math.PI) / 180;
  const dLng = ((b.lng - a.lng) * Math.PI) / 180;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos((a.lat * Math.PI) / 180) * Math.cos((b.lat * Math.PI) / 180) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

describe("start point", () => {
  it("falls back to Koramangala, the backend's demo start", () => {
    expect(FALLBACK_START.name).toBe("Koramangala");
    expect(FALLBACK_START.position).toEqual({ lat: 12.9352, lng: 77.6245 });
    expect(DESTINATION.position).toEqual({ lat: 12.9784, lng: 77.6408 });
  });

  it("simulates the same ~7 km route the server prices at ₹126", () => {
    let total = 0;
    for (let i = 1; i < MOCK_ROUTE.length; i += 1) total += km(MOCK_ROUTE[i - 1]!, MOCK_ROUTE[i]!);
    expect(total).toBeGreaterThan(6.8);
    expect(total).toBeLessThan(7.2);
    expect(meterFare(total)).toBe(126);
  });

  it("never throws when the browser has no geolocation", async () => {
    await expect(locateOnce()).resolves.toEqual({ ok: false, reason: "unsupported" });
  });
});
