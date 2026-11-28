/**
 * Reading a number plate from a photo, on her own phone: nothing is uploaded and nothing is kept.
 *
 *   readPlateFromImage(photo)  -> "KA05AB1234" | null     (tesseract.js, bundled; works with no internet)
 *   plateFromOcrText(text)     -> "KA05AB1234" | null     (pure: tidies what the reader returned)
 *
 * OCR confuses look-alike characters (O and 0, I and 1, B and 8, S and 5 ...). An Indian plate has a fixed
 * shape (two letters, a two-digit district, one to three letters, four digits), so each position is known to be
 * a letter or a digit and the look-alike is corrected. The result is only ever a suggestion: the app reads it
 * back to her ("KA 05 AB 1234, sahi hai?") before the ride starts.
 */

// State and union-territory codes of Indian plates (same list as the server's spoken-plate reader).
export const STATE_CODES = new Set(
  "AN AP AR AS BR CG CH DD DL DN GA GJ HR HP JH JK KA KL LA LD MH ML MN MP MZ NL OD OR PB PY RJ SK TN TR TS UK UP WB".split(" "),
);

// What a digit read where a LETTER belongs most likely is, and the other way round.
const DIGIT_TO_LETTER: Record<string, string> = { "0": "O", "1": "I", "2": "Z", "4": "A", "5": "S", "6": "G", "8": "B" };
const LETTER_TO_DIGIT: Record<string, string> = { O: "0", Q: "0", D: "0", I: "1", L: "1", Z: "2", S: "5", G: "6", B: "8", T: "7", A: "4" };

interface Reading {
  plate: string;
  /** Lower is better: characters corrected, characters left over, and a small preference for the usual shape. */
  cost: number;
}

/** The best plate-shaped reading inside one run of characters (A-Z, 0-9), or null. */
function bestIn(chars: string): Reading | null {
  let best: Reading | null = null;
  for (const series of [2, 1, 3]) {
    const length = 2 + 2 + series + 4;
    for (let start = 0; start + length <= chars.length; start++) {
      const window = chars.slice(start, start + length);
      const classes = ["L", "L", "D", "D", ...Array<string>(series).fill("L"), "D", "D", "D", "D"];
      let fixed = "";
      let corrections = 0;
      let ok = true;
      for (let i = 0; i < length; i++) {
        const ch = window[i]!;
        const isDigit = ch >= "0" && ch <= "9";
        if (classes[i] === "L") {
          if (!isDigit) fixed += ch;
          else if (DIGIT_TO_LETTER[ch]) {
            fixed += DIGIT_TO_LETTER[ch];
            corrections++;
          } else ok = false;
        } else if (isDigit) fixed += ch;
        else if (LETTER_TO_DIGIT[ch]) {
          fixed += LETTER_TO_DIGIT[ch];
          corrections++;
        } else ok = false;
        if (!ok) break;
      }
      if (!ok || corrections > 2) continue;
      if (!STATE_CODES.has(fixed.slice(0, 2)) || fixed.slice(2, 4) === "00") continue;
      // A reading that uses every character beats one that quietly drops a digit to avoid a correction.
      const unused = chars.length - length;
      const cost = corrections + unused * 1.2 + (series === 2 ? 0 : series === 1 ? 0.3 : 0.6) + start * 0.01;
      if (best === null || cost < best.cost) best = { plate: fixed, cost };
    }
  }
  return best;
}

const clean = (text: string) => text.toUpperCase().replace(/[^A-Z0-9]/g, "");

/**
 * Tidy what the reader returned. Autos often carry the plate on two lines ("KA 05" over "AB 1234"), so every
 * line, every pair of neighbouring lines and the whole text are tried.
 */
export function plateFromOcrText(text: string): string | null {
  const lines = text.split(/\r?\n/).map(clean).filter(Boolean);
  const candidates = [lines.join(""), ...lines];
  for (let i = 0; i + 1 < lines.length; i++) candidates.push(lines[i]! + lines[i + 1]!);
  let best: Reading | null = null;
  for (const candidate of candidates) {
    const reading = bestIn(candidate);
    if (reading && (best === null || reading.cost < best.cost)) best = reading;
  }
  return best?.plate ?? null;
}

// --- the photo -> text part (needs a browser; not unit-tested) -------------------------------------------------

const MAX_SIDE = 1600;

/** Grey, stretched to the full range, so a dull photo or a dusty plate reads better. */
function prepare(source: CanvasImageSource, w: number, h: number, crop: boolean, invert: boolean): HTMLCanvasElement {
  const sx = crop ? w * 0.15 : 0;
  const sy = crop ? h * 0.25 : 0;
  const sw = crop ? w * 0.7 : w;
  const sh = crop ? h * 0.5 : h;
  const scale = Math.min(2, MAX_SIDE / Math.max(sw, sh));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(sw * scale));
  canvas.height = Math.max(1, Math.round(sh * scale));
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) return canvas;
  ctx.drawImage(source, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
  const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const px = image.data;
  const grey = new Uint8ClampedArray(px.length / 4);
  const histogram = new Uint32Array(256);
  for (let i = 0; i < grey.length; i++) {
    const v = Math.round(0.299 * px[i * 4]! + 0.587 * px[i * 4 + 1]! + 0.114 * px[i * 4 + 2]!);
    grey[i] = v;
    histogram[v]!++;
  }
  const edge = (fraction: number) => {
    let seen = 0;
    for (let v = 0; v < 256; v++) {
      seen += histogram[v]!;
      if (seen >= grey.length * fraction) return v;
    }
    return 255;
  };
  const lo = edge(0.02);
  const hi = Math.max(lo + 1, edge(0.98));
  for (let i = 0; i < grey.length; i++) {
    let v = Math.min(255, Math.max(0, ((grey[i]! - lo) * 255) / (hi - lo)));
    if (invert) v = 255 - v;
    px[i * 4] = px[i * 4 + 1] = px[i * 4 + 2] = v;
  }
  ctx.putImageData(image, 0, 0);
  return canvas;
}

/** Read the plate in a photo. Returns null when no plate-shaped number was found. Never throws. */
export async function readPlateFromImage(photo: Blob): Promise<string | null> {
  let worker: Awaited<ReturnType<(typeof import("tesseract.js"))["createWorker"]>> | null = null;
  try {
    const bitmap = await createImageBitmap(photo, { imageOrientation: "from-image" });
    const { createWorker } = await import("tesseract.js");
    worker = await createWorker("eng", 1, {
      workerPath: "/ocr/worker.min.js",
      corePath: "/ocr",
      langPath: "/ocr/lang",
      gzip: true,
      workerBlobURL: false,
    });
    await worker.setParameters({ tessedit_char_whitelist: "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" });
    // The whole photo, then the middle of it (where she will have pointed the camera), then dark-on-light flipped.
    const passes: { crop: boolean; invert: boolean; psm: string }[] = [
      { crop: false, invert: false, psm: "6" },
      { crop: true, invert: false, psm: "6" },
      { crop: true, invert: false, psm: "11" },
      { crop: true, invert: true, psm: "6" },
    ];
    for (const pass of passes) {
      await worker.setParameters({ tessedit_pageseg_mode: pass.psm as never });
      const { data } = await worker.recognize(prepare(bitmap, bitmap.width, bitmap.height, pass.crop, pass.invert));
      const plate = plateFromOcrText(data.text);
      if (plate) return plate;
    }
    return null;
  } catch {
    return null;
  } finally {
    await worker?.terminate().catch(() => undefined);
  }
}
