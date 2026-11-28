/**
 * Hera API contract: a TypeScript mirror of PRD section 9 and services/api/app/models.py.
 *
 * Sarayu owns the contract. Never invent event or field names here: if something is
 * missing, agree it in chat, update the PRD first, then mirror it in both files.
 */

// --- Shared ------------------------------------------------------------------
export type Lang = "hi-IN" | "en-IN" | "kn-IN";
export type PassengerLang = "hi-IN" | "en-IN";
export type ProviderState = "ok" | "key_not_set" | "error";
export type Codec = "wav" | "mp3";
export type Voice = "cloned" | "neutral";
export type SttProvider = "sarvam" | "wispr" | "wispr_then_sarvam";
export type AlertsMode = "mock" | "telegram";

export interface LatLng {
  lat: number;
  lng: number;
}

export interface Contact {
  label: string;
}

// --- REST --------------------------------------------------------------------
export interface Providers {
  sarvam: ProviderState;
  wispr: ProviderState;
  telegram: ProviderState;
  speaker_model: "loaded" | "fallback";
}

/** GET /health */
export interface HealthResponse {
  status: "ok";
  alerts_mode: AlertsMode;
  stt_provider: SttProvider;
  providers: Providers;
}

/** POST /setup/enroll (multipart: clips[] = 3 wav files, consent = true) */
export interface EnrollResponse {
  voiceprint: string | null;
  /** Always null: no voice is saved at the speech provider. */
  voice_id: string | null;
  cloning: "ok" | "unavailable";
  /**
   * "ok": voiceprint made. "unreliable": her readings could not make a reliable one, so rides use language
   * routing (setup still goes through). "unavailable": no speaker model at the moment.
   */
  voice_check?: "ok" | "unreliable" | "unavailable";
  /**
   * Her cloning sample (base64 WAV, about 10 s). Keep it on her phone (IndexedDB) and send it back in
   * every POST /ride/start with clone_consent. Null when cloning is unavailable.
   */
  voice_sample: string | null;
}

/** POST /setup/phrases (multipart: wake[] = 3 wav, safe[] = 3 wav, end[] = 3 wav (optional), voiceprint) */
export interface PhrasesResponse {
  accepted: boolean;
  wake_text: string | null;
  safe_text: string | null;
  /** Her own end-of-ride phrase; null if she did not record one. */
  end_text: string | null;
  reason: "too_short" | "too_similar" | "not_consistent" | null;
  /** When not accepted: which phrase to record again. */
  field?: "wake" | "safe" | "end" | null;
  /** When not accepted: a plain sentence to show her (never what she said). */
  message?: string | null;
}

/** POST /plate/read (JSON: audio_b64 = a short WAV of her saying the number plate) */
export interface PlateReadResponse {
  /** "KA05AB1234", or null when no plate could be made of what she said. */
  plate: string | null;
}

/** POST /wake/check */
export interface WakeCheckRequest {
  audio_b64: string;
  wake_text: string;
  voiceprint: string | null;
}

export interface WakeCheckResponse {
  matched: boolean;
  similarity: number | null;
  text_score: number;
}

/** POST /ride/start */
export interface RideStartRequest {
  language: Lang;
  contacts: Contact[];
  wake_text: string;
  safe_text: string;
  /** Her own end-of-ride phrase (optional: without it the built-in words end the ride). */
  end_text?: string | null;
  voiceprint: string | null;
  voice_id: string | null;
  /** From /setup/enroll. Used only together with clone_consent. Only HER voice is ever cloned. */
  voice_sample?: string | null;
  /** The consent tick from setup. */
  clone_consent?: boolean;
  plate: string;
  origin: LatLng;
  driver_language: "kn-IN";
}

export interface Announcement {
  audio_b64: string;
  codec: Codec;
  voice: Voice;
  label: string;
}

export interface RideStartResponse {
  ride_id: string;
  ws_url: string;
  announcement: Announcement | null;
}

/** POST /ride/end */
export interface RideEndRequest {
  ride_id: string;
}

export interface AlertSummary {
  ts: number;
  kind: string;
  detail: string;
}

export interface RideEndResponse {
  fare_locked: number | null;
  duration_s: number;
  alerts: AlertSummary[];
}

/** POST /ride/complaint (only if time) */
export interface ComplaintRequest {
  ride_id: string;
  text: string;
}

export interface ComplaintResponse {
  kannada: string;
  english: string;
}

// --- WebSocket: client -> server --------------------------------------------
export interface UtteranceEvent {
  type: "utterance";
  seq: number;
  ts: number;
  source: "vad" | "hold";
  /** 16 kHz mono 16-bit WAV, base64 */
  audio_b64: string;
}

export interface LocationEvent {
  type: "location";
  lat: number;
  lng: number;
  ts: number;
}

export type SimulateKind = "detour" | "long_stop";

export interface SimulateEvent {
  type: "simulate";
  kind: SimulateKind;
}

export interface PingEvent {
  type: "ping";
}

export type ClientEvent = UtteranceEvent | LocationEvent | SimulateEvent | PingEvent;

// --- WebSocket: server -> client --------------------------------------------
export type Speaker = "you" | "driver" | "unknown";

export interface TranscriptEvent {
  type: "transcript";
  id: string;
  speaker: Speaker;
  text: string;
  translation: string | null;
  lang: string;
  ts: number;
}

export interface PlayAudioEvent {
  type: "play_audio";
  id: string;
  audio_b64: string;
  codec: Codec;
  voice: Voice;
  label: string;
  target: "speaker" | "earphone";
}

export type FareState = "quoted" | "locked" | "disputed";

export interface FareEvent {
  type: "fare";
  state: FareState;
  meter: number;
  quoted: number | null;
  /** The place she named, when the server found it on the map (absent or null for the demo route). */
  destination?: string | null;
  distance_km?: number | null;
}

export type RouteAlertState = "asking" | "ok" | "escalating";

export interface RouteAlertEvent {
  type: "route_alert";
  kind: SimulateKind;
  state: RouteAlertState;
}

export interface AskUserEvent {
  type: "ask_user";
  id: string;
  prompt_text: string;
  audio_b64?: string | null;
  codec?: Codec | null;
}

export interface Chip {
  label: string;
  kannada_audio_b64?: string | null;
  codec?: Codec | null;
}

export interface ChipsEvent {
  type: "chips";
  items: Chip[];
}

export type SosState = "armed" | "alerting" | "countdown" | "simulated_112" | "cancelled";

/** Log only. The Ride screen must NEVER render or react to this. */
export interface SosStateEvent {
  type: "sos_state";
  state: SosState;
}

export interface StatusEvent {
  type: "status";
  providers: Partial<Record<string, string>>;
}

export interface ErrorEvent {
  type: "error";
  code: string;
  message: string;
}

export type ServerEvent =
  | TranscriptEvent
  | PlayAudioEvent
  | FareEvent
  | RouteAlertEvent
  | AskUserEvent
  | ChipsEvent
  | SosStateEvent
  | StatusEvent
  | ErrorEvent;

const SERVER_EVENT_TYPES: ReadonlySet<string> = new Set<ServerEvent["type"]>([
  "transcript",
  "play_audio",
  "fare",
  "route_alert",
  "ask_user",
  "chips",
  "sos_state",
  "status",
  "error",
]);

/** Narrow unknown JSON from the socket or the demo script to a known server event. */
export function isServerEvent(value: unknown): value is ServerEvent {
  return (
    typeof value === "object" &&
    value !== null &&
    "type" in value &&
    typeof (value as { type: unknown }).type === "string" &&
    SERVER_EVENT_TYPES.has((value as { type: string }).type)
  );
}

// --- Demo ride (GET /demo/ride) ---------------------------------------------
export interface DemoScriptEntry {
  /** seconds from the start of the demo */
  at: number;
  event: ServerEvent;
}

/** What Hera would say, as text (the live server sends play_audio with audio). Optional to render. */
export interface DemoCaption {
  at: number;
  id: string;
  speaker: "hera" | Speaker;
  lang: string;
  text: string;
  label: string;
  target: "speaker" | "earphone";
  voice: Voice;
  audio_url: string | null;
}

export interface DemoSummary extends RideEndResponse {
  at: number;
}

export interface DemoScript {
  title: string;
  placeholder?: boolean;
  note?: string;
  duration_s: number;
  /** Only `{at, event}` entries: every one has an `event`. */
  events: DemoScriptEntry[];
  captions?: DemoCaption[];
  summary?: DemoSummary | null;
  /** Added by the API; relative to the API base URL. */
  audio_base_url?: string;
}

// --- Thresholds (keep identical to services/api/app/config.py) --------------
export const WAKE_SIMILARITY_MIN = 0.75;
export const SAFE_SIMILARITY_MIN = 0.6;
export const CANCEL_SIMILARITY_MIN = 0.8;
/** Her own end-of-ride phrase: its own bar, lower than the wake phrase's (ending a ride is low risk). */
export const END_SIMILARITY_MIN = 0.6;
/** Cancelling the alarm by saying the safe phrase again: not in the first seconds, at the SAFE bar. */
export const SOS_CANCEL_MIN_DELAY_SECONDS = 3;
export const UNCLEAR_BAND = [0.6, 0.75] as const;
export const PHRASE_MATCH_MIN = 80;

export const TURN_END_SILENCE_MS = 800;
export const MIN_SPEECH_MS = 500;
export const ECHO_MATCH_MIN = 90;

export const DETOUR_DISTANCE_M = 300;
export const DETOUR_SECONDS = 60;
export const LONG_STOP_SECONDS = 180;
export const ASK_TIMEOUT_SECONDS = 20;

export const SOS_CANCEL_WINDOW_SECONDS = 20;
export const CLONE_TIMEOUT_SECONDS = 3;

// Fare: verify against the current Bengaluru tariff.
export const FARE_BASE_RUPEES = 36;
export const FARE_BASE_KM = 2;
export const FARE_PER_KM_RUPEES = 18;

export const PASSENGER_LANGUAGES: readonly PassengerLang[] = ["hi-IN", "en-IN"];
export const DRIVER_LANGUAGE = "kn-IN" as const;

/** Meter fare for a distance, rounded to the rupee. 7 km → ₹126. */
export function meterFare(km: number): number {
  const extraKm = Math.max(0, km - FARE_BASE_KM);
  return Math.round(FARE_BASE_RUPEES + extraKm * FARE_PER_KM_RUPEES);
}
