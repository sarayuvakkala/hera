import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";

function reply(status: number, body: unknown) {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } })));
}

afterEach(() => vi.unstubAllGlobals());

describe("api errors", () => {
  it("keeps the server's error code, so setup can tell her to read her sentences again", async () => {
    reply(422, { detail: { code: "voice_unreliable", message: "read again" } });
    const res = await api.enroll(new FormData());
    expect(res).toMatchObject({ ok: false, reason: "http_error", status: 422, code: "voice_unreliable" });
  });
  it("knows when the server has no speech key", async () => {
    reply(503, { detail: { code: "key_not_set", message: "SARVAM_API_KEY is not set" } });
    const res = await api.phrases(new FormData());
    expect(res).toMatchObject({ ok: false, status: 503, code: "key_not_set" });
  });
  it("copes with an error body that is not JSON", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("Bad Gateway", { status: 502 })));
    const res = await api.wakeCheck({ audio_b64: "", wake_text: "x y z", voiceprint: null });
    expect(res).toMatchObject({ ok: false, status: 502 });
    expect(res.ok === false && res.code).toBeUndefined();
  });
  it("passes the new setup fields through unchanged", async () => {
    reply(200, { voiceprint: "vp", voice_id: null, cloning: "ok", voice_sample: "UklGRg==" });
    const res = await api.enroll(new FormData());
    expect(res.ok && res.data.voice_sample).toBe("UklGRg==");
  });
  it("sends the end phrase, voice sample and consent when a ride starts, and nothing about a driver voice", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ ride_id: "r_1", ws_url: "/ws/ride?ride_id=r_1", announcement: null }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await api.rideStart({
      language: "hi-IN", contacts: [{ label: "Mom" }], wake_text: "chalo meera ride shuru karo", safe_text: "amma kal neeli saree dhulwa dena",
      end_text: "shaam ko chai peene chalenge", voiceprint: null, voice_id: null, voice_sample: "UklGRg==", clone_consent: true,
      plate: "KA05AB1234", origin: { lat: 12.9, lng: 77.6 }, driver_language: "kn-IN",
    });
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1];
    const sent = JSON.parse(String(init.body));
    expect(sent).toMatchObject({ end_text: "shaam ko chai peene chalenge", voice_sample: "UklGRg==", clone_consent: true });
    expect(sent).not.toHaveProperty("neutral_voice");
  });
});
