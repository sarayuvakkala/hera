import { describe, expect, it } from "vitest";
import { plateFromText } from "@/lib/plate-text";

describe("a plate typed or dictated", () => {
  it.each([
    ["KA 05 AB 1234", "KA05AB1234"],
    ["ka05ab1234", "KA05AB1234"],
    ["KA-5-AB-1234", "KA05AB1234"],
    ["my auto is KA 01 A 4321 ok", "KA01A4321"],
  ])("reads %j as %s", (text, plate) => {
    expect(plateFromText(text)).toBe(plate);
  });

  it("gives nothing for text with no plate in it", () => {
    expect(plateFromText("")).toBeNull();
    expect(plateFromText("hello")).toBeNull();
  });
});
