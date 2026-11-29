import { existsSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { DEMO_CLIP_URLS, demoClipsFor, preloadDemoClips } from "@/lib/ride/demo-audio";
import { BUNDLED_DEMO } from "@/lib/ride/demo-script";
import type { ServerEvent } from "@/lib/contract";

const line = (id: string, speaker: "you" | "driver"): ServerEvent => ({
  type: "transcript",
  id,
  speaker,
  text: "x",
  translation: "y",
  lang: speaker === "you" ? "hi-IN" : "kn-IN",
  ts: 1,
});

describe("the demo ride you can hear", () => {
  it("plays her line in Hindi first, then the Kannada (her cloned voice) after the AI-voice chime", () => {
    expect(demoClipsFor(line("t_1", "you"))).toEqual([
      { url: "/demo-audio/t_1-orig.mp3", codec: "mp3", chime: false, who: "you" },
      { url: "/demo-audio/t_1-trans.mp3", codec: "mp3", chime: true, who: "you" },
    ]);
  });

  it("lights the driver's face for both halves of his line", () => {
    const clips = demoClipsFor(line("t_2", "driver"));
    expect(clips?.map((c) => [c.chime, c.who])).toEqual([
      [false, "driver"],
      [true, "driver"],
    ]);
  });

  it("Hera's own question is one clip in her voice, with no chime", () => {
    expect(demoClipsFor({ type: "ask_user", id: "q_1", prompt_text: "?" })).toEqual([
      { url: "/demo-audio/q_1-orig.mp3", codec: "mp3", chime: false },
    ]);
  });

  it("a line with no clips gives null, so the engine keeps its chime", () => {
    expect(demoClipsFor(line("t_99", "you"))).toBeNull();
    expect(demoClipsFor({ type: "fare", state: "quoted", meter: 126, quoted: null })).toBeNull();
  });

  it("every spoken line of the bundled demo has its clips, and every clip file exists", () => {
    const spoken = BUNDLED_DEMO.events
      .map((e) => e.event)
      .filter((e): e is ServerEvent => !!e && (e.type === "transcript" || e.type === "ask_user"));
    expect(spoken.length).toBeGreaterThan(0);
    for (const event of spoken) expect(demoClipsFor(event), JSON.stringify(event)).not.toBeNull();
    for (const url of DEMO_CLIP_URLS) {
      const file = join(__dirname, "..", "public", url);
      expect(existsSync(file), url).toBe(true);
      expect(statSync(file).size, url).toBeGreaterThan(1000);
    }
  });

  it("preloading never throws, even offline", async () => {
    const failing = vi.fn(async () => {
      throw new Error("offline");
    });
    await expect(preloadDemoClips(failing as unknown as typeof fetch)).resolves.toBeUndefined();
    expect(failing).toHaveBeenCalledTimes(DEMO_CLIP_URLS.length);
  });
});
