import { describe, expect, it } from "vitest";
import { shareTripText, waShareUrl } from "@/lib/share";

describe("share my trip on WhatsApp", () => {
  const at = new Date("2026-11-28T18:32:00");

  it("says the time and the plate, formatted", () => {
    const text = shareTripText("KA05AB1234", at);
    expect(text).toContain("KA 05 AB 1234");
    expect(text).toMatch(/6:32/);
  });

  it("keeps the message to the plate and the time: no names, no phone numbers, no coordinates", () => {
    const text = shareTripText("KA05AB1234", at);
    expect(text).not.toMatch(/\d{10}/);
    expect(text).not.toMatch(/\d+\.\d{3,}/);
    expect(text.length).toBeLessThan(120);
  });

  it("builds a wa.me link with no phone number, so WhatsApp lets her choose who", () => {
    const url = waShareUrl("hi there");
    expect(url).toBe("https://wa.me/?text=hi%20there");
    expect(url).not.toMatch(/wa\.me\/\d/);
  });

  it("encodes every character that would break the link", () => {
    const url = waShareUrl("a&b=c? d#e %");
    const query = url.split("?text=")[1] ?? "";
    expect(query).toBe("a%26b%3Dc%3F%20d%23e%20%25");
    expect(decodeURIComponent(query)).toBe("a&b=c? d#e %");
  });
});
