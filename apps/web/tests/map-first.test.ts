import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { initialStore, rideReducer } from "@/lib/ride/store";
import { SpeakingStore, talkerForSpeaker, talkerForTarget } from "@/lib/ride/speaking";
import {
  DEMO_POLICE,
  REFETCH_AFTER_M,
  distanceM,
  fallbackPolice,
  nearbyPolice,
  parseOverpass,
  parsePhotonPolice,
  resetPoliceCache,
  searchPlace,
} from "@/lib/places";
import { DEFAULT_FACES, sanitizeFaces } from "@/lib/avatars";
import { FALLBACK_START } from "@/lib/ride/route-sim";

const KORAMANGALA = FALLBACK_START.position;
const MUMBAI = { lat: 19.076, lng: 72.8777 };

function json(body: unknown, ok = true) {
  return { ok, json: async () => body } as Response;
}

describe("the conversation lasts only for the ride", () => {
  it("ending the ride deletes every transcript line and the phrase chips", () => {
    let s = rideReducer(initialStore, { type: "ride/start", mode: "demo", plate: "KA05AB1234", rideId: null, now: 1 });
    s = rideReducer(s, {
      type: "server",
      event: { type: "transcript", id: "t1", speaker: "you", text: "Indiranagar metro jaana hai", translation: "ಇಂದಿರಾನಗರ ಮೆಟ್ರೋ", lang: "hi-IN", ts: 2 },
      now: 2,
    });
    s = rideReducer(s, { type: "server", event: { type: "chips", items: [{ label: "Stop here" }] }, now: 3 });
    expect(s.ride.transcripts).toHaveLength(1);

    const ended = rideReducer(s, { type: "ride/end", now: 4 });
    expect(ended.ride.mode).toBe("ended");
    expect(ended.ride.transcripts).toEqual([]);
    expect(ended.ride.chips).toEqual([]);
    // The alert log is kept (it never holds what was said).
    expect(ended.log.length).toBeGreaterThan(0);
    expect(JSON.stringify(ended.log)).not.toContain("Indiranagar metro jaana hai");
  });
});

describe("who is speaking", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("maps play_audio targets and transcript speakers to an avatar", () => {
    expect(talkerForTarget("speaker")).toBe("you"); // her words, said aloud to the driver
    expect(talkerForTarget("earphone")).toBe("driver"); // his words, in her ear
    expect(talkerForSpeaker("driver")).toBe("driver");
    expect(talkerForSpeaker("unknown")).toBeNull();
  });

  it("lights the owner of a playing clip until the queue goes quiet", () => {
    const s = new SpeakingStore();
    const seen: Array<string | null> = [];
    s.subscribe(() => seen.push(s.getSnapshot()));
    s.clip("driver");
    expect(s.getSnapshot()).toBe("driver");
    s.pulse("you"); // a line arriving does not steal the light from a playing clip
    expect(s.getSnapshot()).toBe("driver");
    s.clip(null);
    expect(s.getSnapshot()).toBeNull();
    expect(seen).toEqual(["driver", null]);
  });

  it("a new line lights its speaker briefly when nothing is playing", () => {
    const s = new SpeakingStore();
    s.pulse("you", 1800);
    expect(s.getSnapshot()).toBe("you");
    vi.advanceTimersByTime(1799);
    expect(s.getSnapshot()).toBe("you");
    vi.advanceTimersByTime(2);
    expect(s.getSnapshot()).toBeNull();
  });

  it("reset clears everything at the end of a ride", () => {
    const s = new SpeakingStore();
    s.clip("you");
    s.reset();
    expect(s.getSnapshot()).toBeNull();
  });
});

describe("police stations on the map", () => {
  beforeEach(() => resetPoliceCache());

  it("reads Overpass nodes and ways, nearest first, with English names when there are some", () => {
    const places = parseOverpass(
      {
        elements: [
          { type: "way", id: 2, center: { lat: 12.97, lon: 77.64 }, tags: { name: "ಇಂದಿರಾನಗರ ಠಾಣೆ", "name:en": "Indiranagar PS" } },
          { type: "node", id: 1, lat: 12.936, lon: 77.625, tags: {} },
          { type: "node", id: 3, tags: { name: "no position" } },
        ],
      },
      KORAMANGALA,
    );
    expect(places.map((p) => p.name)).toEqual(["Police station", "Indiranagar PS"]);
    expect(places[0]?.id).toBe("osm-node-1");
  });

  it("keeps Photon's police stations near her, without duplicates or far ones", () => {
    const f = (id: number, name: string, lng: number, lat: number, value = "police") => ({
      geometry: { coordinates: [lng, lat] },
      properties: { osm_type: "N", osm_id: id, osm_value: value, name },
    });
    const places = parsePhotonPolice(
      {
        features: [
          f(1, "Koramangala Police Station", 77.621, 12.941),
          f(1, "Koramangala Police Station", 77.621, 12.941), // listed twice
          f(2, "Police Headquarters", 77.588, 12.97), // about 6 km away
          f(3, "Adugodi Police Station", 77.61, 12.939),
          f(4, "A police-themed cafe", 77.625, 12.935, "cafe"),
        ],
      },
      KORAMANGALA,
    );
    expect(places.map((p) => p.name)).toEqual(["Koramangala Police Station", "Adugodi Police Station"]);
  });

  it("uses Photon first and Overpass only when Photon finds nothing", async () => {
    const fetcher = vi.fn(async (url: string) =>
      url.includes("photon") ? json({ features: [] }) : json({ elements: [{ type: "node", id: 9, lat: 12.94, lon: 77.62, tags: { name: "Koramangala PS" } }] }),
    );
    const r = await nearbyPolice(KORAMANGALA, fetcher as unknown as typeof fetch);
    expect(r).toMatchObject({ source: "osm", places: [{ name: "Koramangala PS" }] });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("asks once, then reuses the answer until she has moved 700 m", async () => {
    const fetcher = vi.fn(async () =>
      json({ features: [{ geometry: { coordinates: [77.62, 12.94] }, properties: { osm_type: "N", osm_id: 9, osm_value: "police", name: "Koramangala PS" } }] }),
    );
    const first = await nearbyPolice(KORAMANGALA, fetcher as unknown as typeof fetch);
    expect(first.source).toBe("osm");
    const nearby = { lat: KORAMANGALA.lat + 0.002, lng: KORAMANGALA.lng }; // about 220 m
    expect(distanceM(KORAMANGALA, nearby)).toBeLessThan(REFETCH_AFTER_M);
    await nearbyPolice(nearby, fetcher as unknown as typeof fetch);
    expect(fetcher).toHaveBeenCalledTimes(1);
    const far = { lat: KORAMANGALA.lat + 0.01, lng: KORAMANGALA.lng }; // about 1.1 km
    await nearbyPolice(far, fetcher as unknown as typeof fetch);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("offline near the demo route: the fixed stations; offline elsewhere: none, never pins in the wrong city", async () => {
    const failing = vi.fn(async () => {
      throw new Error("offline");
    });
    const here = await nearbyPolice(KORAMANGALA, failing as unknown as typeof fetch);
    expect(here.source).toBe("fallback");
    expect(here.places).toHaveLength(DEMO_POLICE.length);
    const away = await nearbyPolice(MUMBAI, failing as unknown as typeof fetch);
    expect(away.places).toEqual([]);
    expect(fallbackPolice(MUMBAI)).toEqual([]);
  });

  it("a failed lookup is not cached", async () => {
    const failing = vi.fn(async () => json({}, false));
    await nearbyPolice(KORAMANGALA, failing as unknown as typeof fetch);
    await nearbyPolice(KORAMANGALA, failing as unknown as typeof fetch);
    expect(failing).toHaveBeenCalledTimes(4); // both sources, both times
  });
});

describe("pinning a contact's home", () => {
  it("turns Photon results into places, and needs at least three letters", async () => {
    const fetcher = vi.fn(async () =>
      json({ features: [{ geometry: { coordinates: [77.6359, 12.9612] }, properties: { name: "Domlur", city: "Bengaluru", state: "Karnataka" } }] }),
    );
    expect(await searchPlace("Do", undefined, fetcher as unknown as typeof fetch)).toEqual([]);
    expect(fetcher).not.toHaveBeenCalled();
    const hits = await searchPlace("Domlur", KORAMANGALA, fetcher as unknown as typeof fetch);
    expect(hits).toEqual([{ name: "Domlur", detail: "Bengaluru, Karnataka", position: { lat: 12.9612, lng: 77.6359 } }]);
  });

  it("a search that fails gives no results instead of an error", async () => {
    const failing = vi.fn(async () => {
      throw new Error("offline");
    });
    expect(await searchPlace("Domlur", undefined, failing as unknown as typeof fetch)).toEqual([]);
  });
});

describe("ride faces", () => {
  it("falls back to the defaults for anything missing or unknown", () => {
    expect(sanitizeFaces(undefined)).toEqual(DEFAULT_FACES);
    expect(sanitizeFaces({ me: { seed: "Zoya", color: "teal" }, driver: { seed: 42, color: "purple" } })).toEqual({
      me: { seed: "Zoya", color: "teal" },
      driver: DEFAULT_FACES.driver,
    });
  });
});
