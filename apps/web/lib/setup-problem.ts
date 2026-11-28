import type { PhrasesResponse } from "./contract";

export type PhraseField = "wake" | "safe" | "end";
export interface PhraseProblem {
  /** The phrase to record again. */
  field: PhraseField;
  /** A plain sentence for her. */
  message: string;
}

// Used only if the server is older and sends no `field` / `message`.
const FALLBACK: Record<NonNullable<PhrasesResponse["reason"]>, string> = {
  too_short: "One phrase was too short. Use at least three words.",
  too_similar: "Two of your phrases sound too alike, or one is like everyday talk. Pick a different one.",
  not_consistent: "Hera heard your three takes differently. Record all three again, the same way each time.",
};

/** What went wrong with her phrases and which one to record again; null when they were accepted. */
export function phraseProblem(r: PhrasesResponse): PhraseProblem | null {
  if (r.accepted) return null;
  const reason = r.reason ?? "not_consistent";
  return {
    field: r.field ?? (reason === "too_similar" ? "end" : "wake"),
    message: r.message ?? FALLBACK[reason],
  };
}
