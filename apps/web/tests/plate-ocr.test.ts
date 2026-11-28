import { describe, expect, it } from "vitest";
import { plateFromOcrText } from "@/lib/plate-ocr";

describe("tidying what the plate reader returned", () => {
  it.each([
    ["KA 05 AB 1234", "KA05AB1234"],
    ["ka-05-ab-1234", "KA05AB1234"],
    ["KA05AB1234", "KA05AB1234"],
    ["KA 05\nAB 1234", "KA05AB1234"], // autos often carry the plate on two lines
    ["KA 05 A 1234", "KA05A1234"],
    ["TS 09 EA 4567", "TS09EA4567"],
    ["BHARAT\nKA 05 AB 1234\nINDIA", "KA05AB1234"], // other writing on the auto
    ["XXKA05AB1234YY", "KA05AB1234"],
  ])("reads %j as %s", (text, plate) => {
    expect(plateFromOcrText(text)).toBe(plate);
  });

  it.each([
    ["KA O5 AB 1234", "KA05AB1234"], // letter O where a digit belongs
    ["KA 05 AB 12S4", "KA05AB1254"], // S where a digit belongs
    ["KA 05 AB L234", "KA05AB1234"], // L where a digit belongs
    ["KA 05 A8 1234", "KA05AB1234"], // 8 where a letter belongs
    ["K4 05 AB 1234", "KA05AB1234"], // 4 where a letter belongs
    ["KA 0S AB 1234", "KA05AB1234"],
  ])("corrects the look-alike in %j", (text, plate) => {
    expect(plateFromOcrText(text)).toBe(plate);
  });

  it("gives nothing for text that is not a plate", () => {
    expect(plateFromOcrText("")).toBeNull();
    expect(plateFromOcrText("TAXI SERVICE 24 HOURS")).toBeNull();
    expect(plateFromOcrText("KA 05")).toBeNull();
    expect(plateFromOcrText("1234567890")).toBeNull();
  });

  it("refuses a state code that does not exist, and district 00", () => {
    expect(plateFromOcrText("XX 05 AB 1234")).toBeNull();
    expect(plateFromOcrText("KA 00 AB 1234")).toBeNull();
  });

  it("refuses a reading that needed too many guesses", () => {
    // four characters would have to be changed: better to ask her to type than to guess
    expect(plateFromOcrText("KA OS AB IZ34")).toBeNull();
  });

  it("prefers the reading that needs no corrections", () => {
    expect(plateFromOcrText("KA 05 AB 1234\nKA 05 A8 1234")).toBe("KA05AB1234");
  });
});
