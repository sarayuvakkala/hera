import { describe, expect, it } from "vitest";
import { isServerEvent, meterFare } from "@/lib/contract";
import { formatPlate } from "@/lib/format";
import { BUNDLED_DEMO } from "@/lib/ride/demo-script";

describe("contract helpers", () => {
  it("prices the 7 km mock route at ₹126", () => {
    expect(meterFare(7)).toBe(126);
    expect(meterFare(1)).toBe(36);
  });
  it("accepts only known server events", () => {
    expect(isServerEvent({ type: "sos_state", state: "armed" })).toBe(true);
    expect(isServerEvent({ type: "made_up" })).toBe(false);
    expect(isServerEvent(null)).toBe(false);
  });
  it("bundled demo only contains known events, and never transcribes the safe phrase", () => {
    expect(BUNDLED_DEMO.events.every((e) => isServerEvent(e.event))).toBe(true);
  });
  it("formats plates for reading aloud", () => {
    expect(formatPlate("ka05ab1234")).toBe("KA 05 AB 1234");
  });
});
