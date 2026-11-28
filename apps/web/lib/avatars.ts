import { createAvatar } from "@dicebear/core";
import { notionists } from "@dicebear/collection";

/**
 * The two faces on the Ride screen: hers and the driver's. Illustrated "Notionists" faces by Zoish
 * (CC0), drawn by DiceBear on the phone itself: no photo is taken and nothing is downloaded.
 */

export const AVATAR_COLORS = {
  coral: "#ff6464",
  salmon: "#ff9398",
  teal: "#49c5b6",
  mustard: "#ecd06f",
  peach: "#fee5ca",
  crimson: "#b00e2f",
} as const;

export type AvatarColor = keyof typeof AVATAR_COLORS;

export interface AvatarChoice {
  seed: string;
  color: AvatarColor;
}

export interface RideFaces {
  me: AvatarChoice;
  driver: AvatarChoice;
}

/** Eight faces to choose from for each side. The seed decides the drawing. */
export const FACE_SEEDS = {
  me: ["Asha", "Meera", "Kavya", "Zoya", "Ananya", "Riya", "Noor", "Lakshmi"],
  driver: ["Raju", "Manju", "Suresh", "Imran", "Gowda", "Anil", "Prakash", "Venkatesh"],
} as const;

export const DEFAULT_FACES: RideFaces = {
  me: { seed: "Asha", color: "coral" },
  driver: { seed: "Raju", color: "teal" },
};

const cache = new Map<string, string>();

/** The face as an SVG data URI, memoised (the same few seeds are drawn many times). */
export function faceUri(seed: string): string {
  let uri = cache.get(seed);
  if (!uri) {
    uri = createAvatar(notionists, { seed, size: 128, backgroundColor: ["transparent"] }).toDataUri();
    cache.set(seed, uri);
  }
  return uri;
}

export function colorHex(color: AvatarColor): string {
  return AVATAR_COLORS[color] ?? AVATAR_COLORS.coral;
}

/** Saved choices from an older or edited store: fall back to the defaults for anything unknown. */
export function sanitizeFaces(raw: unknown): RideFaces {
  const pick = (v: unknown, fallback: AvatarChoice): AvatarChoice => {
    const o = v as Partial<AvatarChoice> | null;
    const seed = typeof o?.seed === "string" && o.seed.length > 0 && o.seed.length < 40 ? o.seed : fallback.seed;
    const color = typeof o?.color === "string" && o.color in AVATAR_COLORS ? (o.color as AvatarColor) : fallback.color;
    return { seed, color };
  };
  const r = raw as Partial<RideFaces> | null;
  return { me: pick(r?.me, DEFAULT_FACES.me), driver: pick(r?.driver, DEFAULT_FACES.driver) };
}
