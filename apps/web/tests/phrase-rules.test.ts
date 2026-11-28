import { describe, expect, it } from "vitest";
import { endProblem, safeProblem, wakeProblem } from "@/lib/phrase-rules";
import { EXAMPLE_END, EXAMPLE_SAFE, EXAMPLE_WAKE } from "@/lib/profile";

describe("phrase rules (same as the server)", () => {
  it("accepts the three example phrases together", () => {
    expect(wakeProblem(EXAMPLE_WAKE)).toBeNull();
    expect(safeProblem(EXAMPLE_WAKE, EXAMPLE_SAFE)).toBeNull();
    expect(endProblem(EXAMPLE_WAKE, EXAMPLE_SAFE, EXAMPLE_END)).toBeNull();
  });
  it("needs three words for every phrase, like the server", () => {
    expect(wakeProblem("Chalo Meera")).not.toBeNull();
    expect(safeProblem(EXAMPLE_WAKE, "Amma ok")).not.toBeNull();
    expect(endProblem(EXAMPLE_WAKE, EXAMPLE_SAFE, "Bye bye")).not.toBeNull();
  });
  it("refuses phrases that are too alike", () => {
    expect(safeProblem("chalo meera ride shuru karo", "chalo meera ride shuru karo")).not.toBeNull();
    expect(endProblem("chalo meera ride shuru karo", "amma kal neeli saree dhulwa dena", "amma kal neeli saree dhulwa dena")).not.toBeNull();
  });
  it("does not prefill the everyday sentence the server rejects as a safe phrase", () => {
    expect(EXAMPLE_SAFE.toLowerCase()).not.toContain("dus minute");
  });
});
