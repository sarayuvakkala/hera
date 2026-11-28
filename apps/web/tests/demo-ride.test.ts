import { describe, expect, it } from "vitest";
import { isServerEvent, type DemoScript } from "@/lib/contract";
import fixture from "./fixtures/demo-ride.json";

/**
 * `fixture` is a real answer from the backend's GET /demo/ride (services/api, shape in PRD section 9).
 * Refresh it when the backend's demo ride changes.
 */
const script = fixture as unknown as DemoScript;

describe("the backend's demo ride", () => {
  it("has an event on every timed entry, so the player can read e.event.type safely", () => {
    expect(script.events.length).toBeGreaterThan(0);
    expect(script.events.every((e) => typeof e.at === "number" && e.event !== undefined)).toBe(true);
  });
  it("contains only events we know how to handle", () => {
    expect(script.events.every((e) => isServerEvent(e.event))).toBe(true);
  });
  it("keeps the text of what Hera says in captions, and the end-of-ride summary apart", () => {
    expect(script.captions?.length).toBeGreaterThan(0);
    expect(script.captions?.every((c) => c.text.length > 0 && c.audio_url === null)).toBe(true);
    expect(script.summary?.fare_locked).toBe(126);
  });
  it("never shows the silent alarm outside sos_state events", () => {
    const outsideSos = JSON.stringify([...script.events.filter((e) => e.event.type !== "sos_state"), script.captions]);
    expect(outsideSos).not.toMatch(/simulated_112|countdown|alerting/);
  });
  it("labels every translated sentence", () => {
    const translated = (script.captions ?? []).filter((c) => c.speaker === "you" || c.speaker === "driver");
    expect(translated.length).toBeGreaterThan(0);
    expect(translated.every((c) => c.label === "Translated · AI voice")).toBe(true);
  });
});
