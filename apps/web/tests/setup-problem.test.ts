import { describe, expect, it } from "vitest";
import { phraseProblem } from "@/lib/setup-problem";
import type { PhrasesResponse } from "@/lib/contract";

const base: PhrasesResponse = { accepted: false, wake_text: null, safe_text: null, end_text: null, reason: null };

describe("what went wrong with her phrases", () => {
  it("is nothing when the phrases were accepted", () => {
    expect(phraseProblem({ ...base, accepted: true })).toBeNull();
  });

  it("uses the server's phrase and sentence, so she redoes the right one", () => {
    const p = phraseProblem({ ...base, reason: "too_similar", field: "safe", message: "Your safe phrase is too much like everyday talk." });
    expect(p).toEqual({ field: "safe", message: "Your safe phrase is too much like everyday talk." });
  });

  it("falls back to its own wording with an older server that sends no field", () => {
    expect(phraseProblem({ ...base, reason: "not_consistent" })).toMatchObject({ field: "wake" });
    expect(phraseProblem({ ...base, reason: "too_similar" })).toMatchObject({ field: "end" });
    expect(phraseProblem({ ...base, reason: "too_short" })?.message).toMatch(/three words/);
  });

  it("still gives an answer when no reason came back", () => {
    expect(phraseProblem(base)?.message.length).toBeGreaterThan(10);
  });
});
