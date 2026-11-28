import { formatPlate } from "./format";

/**
 * "Share my trip" on WhatsApp: a wa.me link that opens WhatsApp with the message already typed.
 *
 * It is a convenience she taps BEFORE the ride, when she is calm. It is NOT the safety alert:
 * WhatsApp only sends after a person taps Send, so it can't be silent or hands-free. The silent alert
 * goes out from the server (Telegram). No phone number is used: with no number in the link, WhatsApp
 * lets her pick who to send it to, so Hera never stores a family phone number. Nothing here is sent
 * to Hera's server.
 */
export const WA_SHARE_BASE = "https://wa.me/";

/** The sentence she sends. Only the plate and the time: no names, no location, no voice data. */
export function shareTripText(plate: string, at: Date = new Date()): string {
  const time = at.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
  return `I'm taking an auto now (${time}). Number plate: ${formatPlate(plate)}.`;
}

/** https://wa.me/?text=... (no number, so WhatsApp asks who to send it to). */
export function waShareUrl(text: string): string {
  return `${WA_SHARE_BASE}?text=${encodeURIComponent(text)}`;
}
