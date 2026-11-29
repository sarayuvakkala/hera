import type {
  DemoScript,
  HealthResponse,
  PhrasesResponse,
  PlateReadResponse,
  EnrollResponse,
  RideEndResponse,
  RideStartRequest,
  RideStartResponse,
  WakeCheckRequest,
  WakeCheckResponse,
} from "./contract";

/** Base URL of the FastAPI backend. Baked in at build time (Docker build arg / Vercel env). */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

const LOOPBACK_HOST = /^(?:(?:.+\.)?localhost|127(?:\.\d{1,3}){3}|\[::1\])$/i;

/**
 * True when this page has no voice server to talk to, so Hera should not even try: the hosted
 * demo site. Either it was built with a reserved `.invalid` API address on purpose, or the API
 * address is this computer (localhost) while the page itself is served from somewhere else, which
 * can never work (and makes browsers ask about the local network). Docker and local dev are
 * unaffected.
 */
export function isDemoSite(apiUrl: string = API_URL, pageHost?: string): boolean {
  let apiHost: string;
  try {
    apiHost = new URL(apiUrl).hostname;
  } catch {
    return false; // relative or unusual address: let the request decide
  }
  if (apiHost === "invalid" || apiHost.endsWith(".invalid")) return true;
  const here = pageHost ?? (typeof window !== "undefined" ? window.location.hostname : undefined);
  return here !== undefined && LOOPBACK_HOST.test(apiHost) && !LOOPBACK_HOST.test(here);
}

export type ApiResult<T> =
  | { ok: true; data: T }
  | {
      ok: false;
      reason: "offline" | "not_implemented" | "http_error" | "bad_response";
      status?: number;
      /** The server's error code, e.g. "voice_unreliable" or "key_not_set" (from {detail: {code}}). */
      code?: string;
    };

/** The `{detail: {code}}` of an HTTP error body, if there is one. */
async function errorCode(res: Response): Promise<string | undefined> {
  try {
    const body = (await res.json()) as { detail?: { code?: unknown } | string };
    const code = typeof body.detail === "object" && body.detail !== null ? body.detail.code : undefined;
    return typeof code === "string" ? code : undefined;
  } catch {
    return undefined;
  }
}

/**
 * Fetch JSON from the API without ever throwing. The app must keep working with no backend,
 * so every caller gets a result it can branch on instead of an exception.
 */
async function request<T>(path: string, init?: RequestInit, timeoutMs = 8000): Promise<ApiResult<T>> {
  if (isDemoSite()) return { ok: false, reason: "offline" };
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, signal: AbortSignal.timeout(timeoutMs) });
  } catch {
    return { ok: false, reason: "offline" };
  }
  if (res.status === 501) return { ok: false, reason: "not_implemented", status: 501 };
  if (!res.ok) return { ok: false, reason: "http_error", status: res.status, code: await errorCode(res) };
  try {
    return { ok: true, data: (await res.json()) as T };
  } catch {
    return { ok: false, reason: "bad_response", status: res.status };
  }
}

function postJson<T>(path: string, body: unknown): Promise<ApiResult<T>> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** A /health body we can trust: anything else (another server on the port, an old API) is "bad_response". */
function isHealth(value: unknown): value is HealthResponse {
  if (typeof value !== "object" || value === null) return false;
  const providers = (value as { providers?: unknown }).providers;
  return typeof providers === "object" && providers !== null && typeof (providers as { sarvam?: unknown }).sarvam === "string";
}

async function health(): Promise<ApiResult<HealthResponse>> {
  const res = await request<unknown>("/health", undefined, 4000);
  if (!res.ok) return res;
  return isHealth(res.data) ? { ok: true, data: res.data } : { ok: false, reason: "bad_response" };
}

export const api = {
  health,
  demoRide: () => request<DemoScript>("/demo/ride"),
  plateRead: (audioB64: string) => postJson<PlateReadResponse>("/plate/read", { audio_b64: audioB64 }),
  enroll: (form: FormData) => request<EnrollResponse>("/setup/enroll", { method: "POST", body: form }, 30000),
  phrases: (form: FormData) => request<PhrasesResponse>("/setup/phrases", { method: "POST", body: form }, 30000),
  wakeCheck: (body: WakeCheckRequest) => postJson<WakeCheckResponse>("/wake/check", body),
  rideStart: (body: RideStartRequest) => postJson<RideStartResponse>("/ride/start", body),
  rideEnd: (rideId: string) => postJson<RideEndResponse>("/ride/end", { ride_id: rideId }),
};

/** Absolute URL for a file the API serves, such as demo audio. */
export function apiAsset(path: string): string {
  if (/^https?:\/\//.test(path)) return path;
  return `${API_URL}${path.startsWith("/") ? "" : "/"}${path}`;
}

/** Turn the server's ws_url into something the browser can open (relative or http → ws). */
export function toWebSocketUrl(wsUrl: string): string {
  if (/^wss?:\/\//.test(wsUrl)) return wsUrl;
  const absolute = apiAsset(wsUrl);
  return absolute.replace(/^http/, "ws");
}
