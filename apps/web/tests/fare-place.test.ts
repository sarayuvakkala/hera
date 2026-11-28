import { describe, expect, it } from "vitest";
import { initialStore, rideReducer } from "@/lib/ride/store";

describe("the place on the fare", () => {
  const start = () => rideReducer(initialStore, { type: "ride/start", mode: "live", plate: "TS03MF4477", rideId: "r_1", now: 1 });

  it("keeps the place the server found, so the map can name it", () => {
    let s = start();
    s = rideReducer(s, { type: "server", event: { type: "fare", state: "quoted", meter: 202, quoted: null, destination: "Indiranagar Metro Station", distance_km: 11.2 }, now: 2 });
    expect(s.ride.fare).toMatchObject({ destination: "Indiranagar Metro Station", distance_km: 11.2 });
  });

  it("still has the place after she chooses the meter in a dispute", () => {
    let s = start();
    s = rideReducer(s, { type: "server", event: { type: "fare", state: "disputed", meter: 202, quoted: 500, destination: "Indiranagar Metro Station", distance_km: 11.2 }, now: 2 });
    s = rideReducer(s, { type: "fare/choose", choice: "use_meter", now: 3 });
    expect(s.ride.fare).toMatchObject({ state: "locked", meter: 202, destination: "Indiranagar Metro Station", distance_km: 11.2 });
  });

  it("is fine without a place (the demo ride and the demo route)", () => {
    let s = start();
    s = rideReducer(s, { type: "server", event: { type: "fare", state: "quoted", meter: 126, quoted: null }, now: 2 });
    expect(s.ride.fare?.destination ?? null).toBeNull();
  });
});
