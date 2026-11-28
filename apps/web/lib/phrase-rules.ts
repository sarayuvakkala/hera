/**
 * The same checks the server makes on her three phrases (PRD step 1, services/api matching.validate_enrollment),
 * so she hears about a problem on the phrase's own screen before she records it three times.
 * The server still has the last word: it also rejects everyday sentences and inconsistent takes.
 */
export const PHRASE_MIN_WORDS = 3;
const TOO_ALIKE = 0.6;

export function words(text: string): string[] {
  return text.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, "").split(/\s+/).filter(Boolean);
}

/** How much of phrase `y` is also in phrase `x` (0 to 1), by words. */
export function overlap(x: string, y: string): number {
  const other = new Set(words(y));
  return words(x).filter((w) => other.has(w)).length / Math.max(1, other.size);
}

export function wakeProblem(wake: string): string | null {
  return words(wake).length < PHRASE_MIN_WORDS ? "Make the wake phrase at least three words, like “Chalo Meera ride shuru karo”." : null;
}

export function safeProblem(wake: string, safe: string): string | null {
  if (words(safe).length < PHRASE_MIN_WORDS) return "Make the safe phrase at least three words, so it can't be said by accident.";
  if (overlap(safe, wake) > TOO_ALIKE) return "The wake and safe phrases are too alike. Pick a safe phrase that sounds different.";
  return null;
}

export function endProblem(wake: string, safe: string, end: string): string | null {
  if (words(end).length < PHRASE_MIN_WORDS) return "Make the end phrase at least three words, like “Shaam ko chai peene chalenge”.";
  if (overlap(end, wake) > TOO_ALIKE || overlap(end, safe) > TOO_ALIKE) return "The end phrase is too like another phrase. Pick one that sounds different.";
  return null;
}
