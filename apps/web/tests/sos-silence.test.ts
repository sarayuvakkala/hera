import { describe, expect, it } from "vitest";
import { initialStore, rideReducer, type RideStore } from "@/lib/ride/store";
import type { SosState } from "@/lib/contract";

function liveRide(): RideStore {
  let s = rideReducer(initialStore, { type: "ride/start", mode: "live", plate: "KA05AB1234", rideId: "r_1", now: 1 });
  s = rideReducer(s, { type: "server", event: { type: "fare", state: "locked", meter: 126, quoted: null }, now: 2 });
  s = rideReducer(s, {
    type: "server",
    event: { type: "transcript", id: "t_1", speaker: "you", text: "मेन रोड से चलिए", translation: "ಮೇನ್ ರೋಡ್", lang: "hi-IN", ts: 3 },
    now: 3,
  });
  return s;
}

describe("silent SOS rule", () => {
  const states: SosState[] = ["armed", "alerting", "countdown", "simulated_112", "cancelled"];

  it.each(states)("sos_state %s leaves the Ride state object untouched", (state) => {
    const before = liveRide();
    const after = rideReducer(before, { type: "server", event: { type: "sos_state", state }, now: 10 });
    // Same reference: nothing that reads ride state can re-render.
    expect(after.ride).toBe(before.ride);
    expect(after.log).toHaveLength(before.log.length + 1);
    expect(after.log.at(-1)).toMatchObject({ kind: "sos", sos: state });
  });

  it("a whole SOS sequence never touches ride state", () => {
    const before = liveRide();
    const after = states.reduce(
      (s, state, i) => rideReducer(s, { type: "server", event: { type: "sos_state", state }, now: 20 + i }),
      before,
    );
    expect(after.ride).toBe(before.ride);
    expect(after.log.filter((e) => e.kind === "sos")).toHaveLength(states.length);
  });
});

describe("ride reducer", () => {
  it("locks the fare at the driver's quote when she accepts it", () => {
    let s = liveRide();
    s = rideReducer(s, { type: "server", event: { type: "fare", state: "disputed", meter: 126, quoted: 200 }, now: 5 });
    s = rideReducer(s, { type: "fare/choose", choice: "accept_quote", now: 6 });
    expect(s.ride.fare).toMatchObject({ state: "locked", quoted: 200 });
  });

  it("uses the meter when she says so", () => {
    let s = liveRide();
    s = rideReducer(s, { type: "server", event: { type: "fare", state: "disputed", meter: 126, quoted: 200 }, now: 5 });
    s = rideReducer(s, { type: "fare/choose", choice: "use_meter", now: 6 });
    expect(s.ride.fare).toMatchObject({ state: "locked", meter: 126, quoted: null });
  });

  it("clears the check-in once she says all is well", () => {
    let s = liveRide();
    s = rideReducer(s, { type: "server", event: { type: "route_alert", kind: "detour", state: "asking" }, now: 5 });
    s = rideReducer(s, { type: "server", event: { type: "ask_user", id: "q_1", prompt_text: "Sab theek hai?" }, now: 5 });
    s = rideReducer(s, { type: "server", event: { type: "route_alert", kind: "detour", state: "ok" }, now: 6 });
    expect(s.ride.routeAlert).toBeNull();
    expect(s.ride.ask).toBeNull();
  });
});

describe("alert log wording and counting", () => {
  it("treats armed as 'ready', not as an alert", () => {
    const s = rideReducer(initialStore, { type: "server", event: { type: "sos_state", state: "armed" }, now: 1 });
    expect(s.log.at(-1)).toMatchObject({ title: "Silent alarm ready", alert: false });
  });

  it("counts a route check-in and the family alert, not every SOS step", () => {
    let s = rideReducer(initialStore, { type: "server", event: { type: "route_alert", kind: "detour", state: "asking" }, now: 1 });
    s = rideReducer(s, { type: "server", event: { type: "route_alert", kind: "detour", state: "ok" }, now: 2 });
    for (const state of ["armed", "alerting", "countdown", "simulated_112"] as const) {
      s = rideReducer(s, { type: "server", event: { type: "sos_state", state }, now: 3 });
    }
    expect(s.log.filter((e) => e.alert)).toHaveLength(2);
  });
});
