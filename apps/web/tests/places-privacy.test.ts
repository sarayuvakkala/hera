import { beforeEach, describe, expect, it, vi } from "vitest";
import { coarse, distanceM, nearbyPolice, resetPoliceCache, searchPlace } from "@/lib/places";

// A rider's exact position, with many decimals, as a phone's GPS gives it.
const HERE = { lat: 17.505563, lng: 78.327741 };

const json = (body: unknown) => ({ ok: true, json: async () => body }) as Response;

describe("what the map services are told about where she is", () => {
  beforeEach(() => resetPoliceCache());

  it("rounds her position to about a kilometre", () => {
    expect(coarse(HERE)).toEqual({ lat: 17.51, lng: 78.33 });
    expect(distanceM(HERE, coarse(HERE))).toBeLessThan(1000);
  });

  it("sends Photon the rounded position, never the exact one", async () => {
    const fetcher = vi.fn(async (..._args: unknown[]) => json({ features: [] }));
    await nearbyPolice(HERE, fetcher as unknown as typeof fetch);
    const url = String(fetcher.mock.calls[0]?.[0]);
    expect(url).toContain("lat=17.51");
    expect(url).toContain("lon=78.33");
    expect(url).not.toContain("17.5055");
    expect(url).not.toContain("78.3277");
  });

  it("sends Overpass the rounded position too, and keeps only stations really within 3.5 km of her", async () => {
    const near = { type: "node", id: 1, lat: HERE.lat + 0.01, lon: HERE.lng, tags: { name: "Near PS" } }; // about 1.1 km
    const far = { type: "node", id: 2, lat: HERE.lat + 0.045, lon: HERE.lng, tags: { name: "Too far PS" } }; // about 5 km
    const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
      if (String(url).includes("photon")) return json({ features: [] });
      expect(decodeURIComponent(String(init?.body))).toContain("17.51,78.33");
      expect(String(init?.body)).not.toContain("17.5055");
      return json({ elements: [near, far] });
    });
    const result = await nearbyPolice(HERE, fetcher as unknown as typeof fetch);
    expect(result.places.map((p) => p.name)).toEqual(["Near PS"]);
  });

  it("sends the home search only a rounded position as the bias", async () => {
    const fetcher = vi.fn(async (..._args: unknown[]) => json({ features: [] }));
    await searchPlace("Domlur", HERE, fetcher as unknown as typeof fetch);
    const url = String(fetcher.mock.calls[0]?.[0]);
    expect(url).toContain("lat=17.51");
    expect(url).not.toContain("17.5055");
  });
});
