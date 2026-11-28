import type {
  AskUserEvent,
  Chip,
  ErrorEvent,
  FareEvent,
  RouteAlertEvent,
  ServerEvent,
  SosState,
  TranscriptEvent,
  Voice,
} from "../contract";

/**
 * Ride state, split in two on purpose:
 *  - `ride`: everything the Ride screen may show.
 *  - `log`:  the Alert log. SOS events go here and ONLY here.
 *
 * When an `sos_state` event arrives the reducer returns the very same `ride` object, so nothing
 * that reads ride state can re-render, flash, or move. That is the silent SOS rule, enforced by
 * object identity rather than by remembering to not render something.
 */

export type ListenState = "idle" | "listening" | "speaking" | "translating";
export type ConnectionState = "offline" | "connecting" | "open" | "closed";
export type RideMode = "idle" | "live" | "demo" | "ended";

export interface TranscriptItem extends TranscriptEvent {
  /** Set when the matching play_audio arrives. */
  voice?: Voice;
  audioLabel?: string;
}

export interface RideView {
  mode: RideMode;
  rideId: string | null;
  plate: string | null;
  startedAt: number | null;
  endedAt: number | null;
  connection: ConnectionState;
  listen: ListenState;
  transcripts: TranscriptItem[];
  fare: FareEvent | null;
  routeAlert: RouteAlertEvent | null;
  ask: AskUserEvent | null;
  chips: Chip[];
  providers: Partial<Record<string, string>>;
  lastError: ErrorEvent | null;
}

export type LogKind = "sos" | "route" | "fare" | "error" | "ride";

export interface LogEntry {
  id: string;
  ts: number;
  kind: LogKind;
  title: string;
  detail?: string;
  sos?: SosState;
  /** Counts as an alert on the Summary: a route check-in or the family actually being alerted. */
  alert?: boolean;
}

export interface RideStore {
  ride: RideView;
  log: LogEntry[];
}

export type FareChoice = "accept_quote" | "use_meter" | "end_ride";

export type RideAction =
  | { type: "server"; event: ServerEvent; now?: number }
  | { type: "ride/start"; mode: "live" | "demo"; plate: string; rideId: string | null; now?: number }
  | { type: "ride/end"; now?: number }
  | { type: "ride/reset" }
  | { type: "listen"; value: ListenState }
  | { type: "connection"; value: ConnectionState }
  | { type: "fare/choose"; choice: FareChoice; now?: number }
  | { type: "ask/answered" };

export const initialRide: RideView = {
  mode: "idle",
  rideId: null,
  plate: null,
  startedAt: null,
  endedAt: null,
  connection: "offline",
  listen: "idle",
  transcripts: [],
  fare: null,
  routeAlert: null,
  ask: null,
  chips: [],
  providers: {},
  lastError: null,
};

export const initialStore: RideStore = { ride: initialRide, log: [] };

const SOS_TITLES: Record<SosState, string> = {
  armed: "Silent alarm ready",
  alerting: "Family alerted with live location",
  countdown: "112 message in 20 s unless cancelled",
  simulated_112: "Simulated 112 message played",
  cancelled: "Alert cancelled by your voice",
};

let logSeq = 0;
function entry(kind: LogKind, title: string, now: number, extra: Partial<LogEntry> = {}): LogEntry {
  logSeq += 1;
  return { id: `log_${now}_${logSeq}`, ts: now, kind, title, ...extra };
}

function withRide(store: RideStore, patch: Partial<RideView>): RideStore {
  return { ...store, ride: { ...store.ride, ...patch } };
}

function applyServerEvent(store: RideStore, event: ServerEvent, now: number): RideStore {
  switch (event.type) {
    case "sos_state":
      // Log only. `store.ride` is returned untouched (same reference).
      return {
        ride: store.ride,
        log: [...store.log, entry("sos", SOS_TITLES[event.state], now, { sos: event.state, alert: event.state === "alerting" })],
      };

    case "transcript": {
      const exists = store.ride.transcripts.some((t) => t.id === event.id);
      const transcripts = exists
        ? store.ride.transcripts.map((t) => (t.id === event.id ? { ...t, ...event } : t))
        : [...store.ride.transcripts, { ...event }];
      return withRide(store, { transcripts, listen: event.translation ? "speaking" : "translating" });
    }

    case "play_audio": {
      const transcripts = store.ride.transcripts.map((t) =>
        t.id === event.id ? { ...t, voice: event.voice, audioLabel: event.label } : t,
      );
      return withRide(store, { transcripts, listen: "speaking" });
    }

    case "fare": {
      const next = withRide(store, { fare: event });
      if (event.state === "quoted") return next;
      const title =
        event.state === "locked"
          ? `Fare locked at ₹${event.quoted ?? event.meter}`
          : `Driver asked ₹${event.quoted ?? "?"}, meter says ₹${event.meter}`;
      return { ...next, log: [...next.log, entry("fare", title, now)] };
    }

    case "route_alert": {
      const settled = event.state === "ok";
      const next = withRide(store, settled ? { routeAlert: null, ask: null } : { routeAlert: event });
      const what = event.kind === "detour" ? "Route changed" : "Stopped for a long time";
      const title =
        event.state === "asking" ? `${what}: Hera asked if you're OK` : event.state === "ok" ? "You said all is well" : `${what}: no answer, escalating`;
      return { ...next, log: [...next.log, entry("route", title, now, { alert: event.state === "asking" })] };
    }

    case "ask_user":
      return withRide(store, { ask: event });

    case "chips":
      return withRide(store, { chips: event.items });

    case "status":
      return withRide(store, { providers: { ...store.ride.providers, ...event.providers } });

    case "error": {
      const next = withRide(store, { lastError: event });
      if (event.code === "not_implemented") return next;
      return { ...next, log: [...next.log, entry("error", event.message, now, { detail: event.code })] };
    }
  }
}

export function rideReducer(store: RideStore, action: RideAction): RideStore {
  const now = "now" in action && action.now !== undefined ? action.now : Date.now();
  switch (action.type) {
    case "server":
      return applyServerEvent(store, action.event, now);

    case "ride/start":
      return {
        ride: {
          ...initialRide,
          mode: action.mode,
          plate: action.plate,
          rideId: action.rideId,
          startedAt: now,
          connection: action.mode === "demo" ? "open" : "connecting",
          listen: "listening",
        },
        log: [...store.log, entry("ride", action.mode === "demo" ? "Demo ride started" : "Ride started", now, { detail: action.plate })],
      };

    case "ride/end":
      if (store.ride.mode === "idle" || store.ride.mode === "ended") return store;
      // The conversation exists only for the ride: it is dropped here, and was only ever in memory.
      return {
        ride: { ...store.ride, mode: "ended", endedAt: now, listen: "idle", ask: null, routeAlert: null, chips: [], transcripts: [], connection: "closed" },
        log: [...store.log, entry("ride", "Ride ended", now)],
      };

    case "ride/reset":
      return { ride: initialRide, log: store.log };

    case "listen":
      if (store.ride.listen === action.value) return store;
      return withRide(store, { listen: action.value });

    case "connection":
      if (store.ride.connection === action.value) return store;
      return withRide(store, { connection: action.value });

    case "fare/choose": {
      const fare = store.ride.fare;
      if (!fare) return store;
      if (action.choice === "end_ride") return rideReducer(store, { type: "ride/end", now });
      const amount = action.choice === "accept_quote" ? fare.quoted ?? fare.meter : fare.meter;
      return applyServerEvent(store, { type: "fare", state: "locked", meter: fare.meter, quoted: amount === fare.meter ? null : amount, destination: fare.destination ?? null, distance_km: fare.distance_km ?? null }, now);
    }

    case "ask/answered":
      return withRide(store, { ask: null });
  }
}

/** Ride duration in whole seconds, or 0 before the ride starts. */
export function rideDurationSeconds(ride: RideView, now = Date.now()): number {
  if (!ride.startedAt) return 0;
  return Math.max(0, Math.round(((ride.endedAt ?? now) - ride.startedAt) / 1000));
}
