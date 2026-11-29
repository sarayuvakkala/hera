import { describe, expect, it } from "vitest";
import { isDemoSite } from "@/lib/api";

describe("the hosted demo site has no voice server, on purpose", () => {
  it("a site built with a reserved .invalid API address is the demo site", () => {
    expect(isDemoSite("https://hera-api.invalid", "hera-phi.vercel.app")).toBe(true);
    expect(isDemoSite("https://invalid", "example.com")).toBe(true);
  });

  it("a public page pointed at this computer's localhost can never reach it", () => {
    expect(isDemoSite("http://localhost:8000", "hera-phi.vercel.app")).toBe(true);
    expect(isDemoSite("http://127.0.0.1:8000", "hera.example.org")).toBe(true);
  });

  it("Docker and local dev still talk to their server", () => {
    expect(isDemoSite("http://localhost:8000", "localhost")).toBe(false);
    expect(isDemoSite("http://localhost:8011", "127.0.0.1")).toBe(false);
    expect(isDemoSite("http://localhost:8000", "hera.localhost")).toBe(false);
    expect(isDemoSite("http://[::1]:8000", "[::1]")).toBe(false);
  });

  it("a real hosted API is never treated as the demo site", () => {
    expect(isDemoSite("https://api.hera.example", "hera-phi.vercel.app")).toBe(false);
    expect(isDemoSite("http://192.168.1.20:8000", "192.168.1.20")).toBe(false);
  });

  it("an address it cannot read is left for the request to decide", () => {
    expect(isDemoSite("", "hera-phi.vercel.app")).toBe(false);
  });
});
