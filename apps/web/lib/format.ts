/** "KA05AB1234" → "KA 05 AB 1234". Leaves anything unusual as typed, upper-cased. */
export function formatPlate(raw: string): string {
  const plate = raw.replace(/[\s-]/g, "").toUpperCase();
  const m = /^([A-Z]{2})(\d{1,2})([A-Z]{0,3})(\d{1,4})$/.exec(plate);
  if (!m) return plate;
  return [m[1], m[2]?.padStart(2, "0"), m[3], m[4]].filter(Boolean).join(" ");
}

/** Normalise a plate for the API: no spaces, upper case. */
export function normalisePlate(raw: string): string {
  return raw.replace(/[^a-zA-Z0-9]/g, "").toUpperCase();
}

/** 1260 → "21 min"; 75 → "1 min 15 s". */
export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds} s`;
  const min = Math.floor(seconds / 60);
  const s = seconds % 60;
  if (min >= 10 || s === 0) return `${min} min`;
  return `${min} min ${s} s`;
}

export function formatClock(ms: number): string {
  return new Date(ms).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", second: "2-digit" });
}
