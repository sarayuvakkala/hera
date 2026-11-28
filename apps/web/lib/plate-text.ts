const PLATE_RE = /([A-Z]{2})\s*-?\s*(\d{1,2})\s*-?\s*([A-Z]{0,3})\s*-?\s*(\d{1,4})/;

/** Pull a plate like "KA 05 AB 1234" out of what she typed or dictated: "KA05AB1234", or null. */
export function plateFromText(text: string): string | null {
  const m = PLATE_RE.exec(text.toUpperCase());
  if (!m) return null;
  return `${m[1]}${(m[2] ?? "").padStart(2, "0")}${m[3]}${m[4]}`;
}
