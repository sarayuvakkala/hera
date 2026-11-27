import { describe, expect, it } from "vitest";
import { base64ToBytes, durationMs, encodeWav, resample, samplesToWavBase64 } from "@/lib/audio/wav";

const ascii = (b: Uint8Array, from: number, to: number) => String.fromCharCode(...b.subarray(from, to));

describe("encodeWav", () => {
  it("writes a 16 kHz mono 16-bit PCM header", () => {
    const wav = encodeWav(new Float32Array(1600));
    const view = new DataView(wav.buffer);
    expect(ascii(wav, 0, 4)).toBe("RIFF");
    expect(ascii(wav, 8, 12)).toBe("WAVE");
    expect(view.getUint16(20, true)).toBe(1); // PCM
    expect(view.getUint16(22, true)).toBe(1); // mono
    expect(view.getUint32(24, true)).toBe(16000);
    expect(view.getUint16(34, true)).toBe(16); // bits
    expect(view.getUint32(40, true)).toBe(3200); // data bytes
    expect(wav.length).toBe(44 + 3200);
  });

  it("clips samples outside -1..1", () => {
    const wav = encodeWav(new Float32Array([2, -2]));
    const view = new DataView(wav.buffer);
    expect(view.getInt16(44, true)).toBe(0x7fff);
    expect(view.getInt16(46, true)).toBe(-0x8000);
  });
});

describe("resample", () => {
  it("halves the length going 32 kHz → 16 kHz", () => {
    expect(resample(new Float32Array(3200), 32000, 16000).length).toBe(1600);
  });
  it("is a no-op at the same rate", () => {
    const s = new Float32Array([0.1, 0.2]);
    expect(resample(s, 16000, 16000)).toBe(s);
  });
});

describe("samplesToWavBase64", () => {
  it("round-trips through base64", () => {
    const b64 = samplesToWavBase64(new Float32Array(160), 16000);
    expect(base64ToBytes(b64).length).toBe(44 + 320);
    expect(durationMs(new Float32Array(8000))).toBe(500);
  });
});
