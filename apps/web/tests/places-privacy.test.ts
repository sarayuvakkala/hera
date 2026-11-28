import { beforeEach, describe, expect, it, vi } from "vitest";
import { coarse, distanceM, nearbyPolice, resetPoliceCache, searchPlace } from "@/lib/places";

// A rider's exact position, with many decimals, as a phone's GPS gives it (Koramangala, a public landmark).
const HERE = { lat: 12.935277, lng: 77.624511 };

const json = (body: unknown) => ({ ok: true, json: async () => body }) as Response;

describe("what the map services are told about where she is", () => {
  beforeEach(() => resetPoliceCache());

  it("rounds her position to about a kilometre", () => {
    expect(coarse(HERE)).toEqual({ lat: 12.94, lng: 77.62 });
    expect(distanceM(HERE, coarse(HERE))).toBeLessThan(1000);
  });

  it("sends Photon the rounded position, never the exact one", async () => {
    const fetcher = vi.fn<(...args: unknown[]) => Promise<Response>>(async () => json({ features: [] }));
    await nearbyPolice(HERE, fetcher as unknown as typeof fetch);
    const url = String(fetcher.mock.calls[0]?.[0]);
    expect(url).toContain("lat=12.94");
    expect(url).toContain("lon=77.62");
    expect(url).not.toContain("12.9352");
    expect(url).not.toContain("77.6245");
  });

  it("sends Overpass the rounded position too, and keeps only stations really within 3.5 km of her", async () => {
    const near = { type: "node", id: 1, lat: HERE.lat + 0.01, lon: HERE.lng, tags: { name: "Near PS" } }; // about 1.1 km
    const far = { type: "node", id: 2, lat: HERE.lat + 0.045, lon: HERE.lng, tags: { name: "Too far PS" } }; // about 5 km
    const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
      if (String(url).includes("photon")) return json({ features: [] });
      expect(decodeURIComponent(String(init?.body))).toContain("12.94,77.62");
      expect(String(init?.body)).not.toContain("12.9352");
      return json({ elements: [near, far] });
    });
    const result = await nearbyPolice(HERE, fetcher as unknown as typeof fetch);
    expect(result.places.map((p) => p.name)).toEqual(["Near PS"]);
  });

  it("sends the home search only a rounded position as the bias", async () => {
    const fetcher = vi.fn<(...args: unknown[]) => Promise<Response>>(async () => json({ features: [] }));
    await searchPlace("Domlur", HERE, fetcher as unknown as typeof fetch);
    const url = String(fetcher.mock.calls[0]?.[0]);
    expect(url).toContain("lat=12.94");
    expect(url).not.toContain("12.9352");
  });
});
