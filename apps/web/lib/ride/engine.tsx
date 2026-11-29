"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { api, toWebSocketUrl } from "../api";
import { isServerEvent, type Announcement, type Chip, type DemoScript, type LatLng, type ServerEvent, type SimulateKind } from "../contract";
import { watchPosition } from "../geo";
import { AudioQueue } from "../audio/player";
import { createVadListener, micSupported, startRecording, type Turn, type VadListener } from "../audio/mic";
import { BUNDLED_DEMO } from "./demo-script";
import { demoClipsFor, preloadDemoClips } from "./demo-audio";
import { heraIsSpeaking, isOwnVoiceEcho } from "./half-duplex";
import { RouteSim } from "./route-sim";
import { SpeakingStore, talkerForSpeaker, talkerForTarget } from "./speaking";
import { RideSocket } from "./socket";
import { useRide, useRideDispatch } from "./RideProvider";

export const DEMO_PLATE = "KA05AB1234";

export type StartPoint = { source: "gps" } | { source: "fallback"; reason: string } | { source: "demo" };

export type MicState = "off" | "starting" | "on" | "hold_only" | "denied";
export type DemoSource = "api" | "bundled";

interface Engine {
  /** Unlock audio from a tap (iOS). Safe to call often. */
  unlockAudio: () => void;
  demo: { playing: boolean; source: DemoSource | null; start: () => Promise<void> };
  startLive: (args: {
    rideId: string;
    wsUrl: string;
    plate: string;
    announcement: Announcement | null;
    /** Where the ride starts. With `gps`, the phone's real position is followed for the whole ride. */
    origin: LatLng;
    gps: boolean;
    /** Shown when we fell back to the demo start point, e.g. "Location is off for Hera". */
    fallbackReason?: string;
  }) => Promise<void>;
  /** Where the current ride's positions come from, for the small label on the Ride screen. */
  startPoint: StartPoint | null;
  endRide: () => void;
  simulate: (kind: SimulateKind) => void;
  /** Demo only: the driver quotes more than the meter. */
  demoQuote: (amount: number) => void;
  backOnRoute: () => void;
  /** Demo only: Hera mishears twice, so the server would offer Kannada phrase chips. */
  demoChips: () => void;
  /** Play a fallback phrase to the driver in Kannada. */
  playChip: (chip: Chip) => void;
  hold: { start: () => Promise<boolean>; stop: () => Promise<void>; active: boolean };
  mic: MicState;
  sim: RouteSim;
  /** Whose avatar is lit (her or the driver). Read with useSyncExternalStore. */
  speaking: SpeakingStore;
}

const EngineContext = createContext<Engine | null>(null);

/**
 * Owns everything with side effects during a ride: the WebSocket, the microphone and VAD,
 * the playback queue, the simulated GPS and the demo player. Server events (live or scripted)
 * all pass through `handle()`, which updates state and then plays sound where allowed.
 *
 * `sos_state` gets NO side effect here: no sound, no vibration, nothing. It only reaches the
 * Alert log through the reducer.
 */
export function RideEngineProvider({ children }: { children: ReactNode }) {
  const dispatch = useRideDispatch();
  const ride = useRide();
  const player = useRef<AudioQueue | null>(null);
  const socket = useRef<RideSocket | null>(null);
  const vad = useRef<VadListener | null>(null);
  const recording = useRef<Awaited<ReturnType<typeof startRecording>> | null>(null);
  const demoTimers = useRef<number[]>([]);
  const router = useRouter();
  /** Set below once endRide exists: the demo ends its own ride when the script is over. */
  const finishDemo = useRef<() => void>(() => {});
  const seq = useRef(0);
  const modeRef = useRef(ride.mode);
  const [sim] = useState(() => new RouteSim());
  const [speaking] = useState(() => new SpeakingStore());
  const [startPoint, setStartPoint] = useState<StartPoint | null>(null);
  const stopWatch = useRef<(() => void) | null>(null);
  const [mic, setMic] = useState<MicState>("off");
  const [holding, setHolding] = useState(false);
  const [demoPlaying, setDemoPlaying] = useState(false);
  const [demoSource, setDemoSource] = useState<DemoSource | null>(null);
  const demoHasAudio = useRef(false);
  // Hera must not hear its own voice: see lib/ride/half-duplex.ts
  const playing = useRef(false);
  const playEndedAt = useRef<number | null>(null);
  const speechStartedWhileSpeaking = useRef(false);

  useEffect(() => {
    modeRef.current = ride.mode;
  }, [ride.mode]);

  const getPlayer = useCallback(() => {
    if (!player.current) {
      player.current = new AudioQueue();
      player.current.onClip((clip) => speaking.clip(clip?.who ?? null));
      player.current.onChange((nowPlaying) => {
        playing.current = nowPlaying;
        if (!nowPlaying) playEndedAt.current = performance.now();
        const mode = modeRef.current;
        if (mode !== "live" && mode !== "demo") return;
        dispatch({ type: "listen", value: nowPlaying ? "speaking" : "listening" });
      });
    }
    return player.current;
  }, [dispatch, speaking]);

  const unlockAudio = useCallback(() => getPlayer().unlock(), [getPlayer]);

  /** One entry point for every server event, live or scripted. */
  const handle = useCallback(
    (event: ServerEvent) => {
      dispatch({ type: "server", event });
      switch (event.type) {
        case "play_audio":
          getPlayer().enqueue({ audioB64: event.audio_b64, codec: event.codec, chime: true, who: talkerForTarget(event.target) });
          break;
        case "transcript": {
          speaking.pulse(talkerForSpeaker(event.speaker));
          if (modeRef.current !== "demo" || !event.translation || demoHasAudio.current) break;
          // The demo's own clips: the line in the speaker's language, then the translation (hers in her
          // cloned voice). A line with no clip keeps a chime, so the rhythm of a real ride is still there.
          const clips = demoClipsFor(event);
          if (clips) clips.forEach((clip) => getPlayer().enqueue(clip));
          else getPlayer().enqueue({ chime: true, who: talkerForSpeaker(event.speaker) });
          break;
        }
        case "ask_user":
          // Neutral Hera voice, no chime (it isn't a translation).
          if (event.audio_b64) getPlayer().enqueue({ audioB64: event.audio_b64, codec: event.codec ?? "mp3", chime: false });
          else if (modeRef.current === "demo" && !demoHasAudio.current) demoClipsFor(event)?.forEach((clip) => getPlayer().enqueue(clip));
          break;
        case "route_alert":
          if (event.state === "asking" && navigator.userActivation?.hasBeenActive) navigator.vibrate?.([120, 80, 120]);
          break;
        case "sos_state":
          // Deliberately nothing. See the comment on RideEngineProvider.
          break;
        default:
          break;
      }
    },
    [dispatch, getPlayer, speaking],
  );

  // --- Turns ---------------------------------------------------------------
  const sendTurn = useCallback(
    (turn: Turn, source: "vad" | "hold") => {
      seq.current += 1;
      dispatch({ type: "listen", value: "translating" });
      socket.current?.send({ type: "utterance", seq: seq.current, ts: Date.now() / 1000, source, audio_b64: turn.wavBase64 });
    },
    [dispatch],
  );

  const startMic = useCallback(async () => {
    if (!micSupported()) {
      setMic("hold_only");
      return;
    }
    setMic("starting");
    try {
      const listener = await createVadListener({
        onSpeechStart: () => {
          speechStartedWhileSpeaking.current = heraIsSpeaking(playing.current, playEndedAt.current, performance.now());
          if (!speechStartedWhileSpeaking.current) dispatch({ type: "listen", value: "listening" });
        },
        onTurn: (turn) => {
          // Heard while Hera's own voice was playing (or just after): that is Hera hearing itself, not her or the driver.
          if (isOwnVoiceEcho(speechStartedWhileSpeaking.current, playing.current, playEndedAt.current, performance.now())) {
            speechStartedWhileSpeaking.current = false;
            return;
          }
          sendTurn(turn, "vad");
        },
      });
      vad.current = listener;
      await listener.start();
      setMic("on");
    } catch (err) {
      const denied = err instanceof DOMException && err.name === "NotAllowedError";
      setMic(denied ? "denied" : "hold_only");
    }
  }, [dispatch, sendTurn]);

  const stopMic = useCallback(() => {
    void vad.current?.destroy();
    vad.current = null;
    recording.current?.cancel();
    recording.current = null;
    setHolding(false);
    setMic("off");
  }, []);

  // --- Demo ----------------------------------------------------------------
  const clearDemo = useCallback(() => {
    demoTimers.current.forEach((id) => window.clearTimeout(id));
    demoTimers.current = [];
    setDemoPlaying(false);
  }, []);

  const playScript = useCallback(
    (script: DemoScript, source: DemoSource) => {
      clearDemo();
      setDemoSource(source);
      setDemoPlaying(true);
      demoHasAudio.current = script.events.some((e) => e.event?.type === "play_audio");
      for (const { at, event } of script.events) {
        if (!isServerEvent(event)) continue; // also skips any entry that has no `event`
        demoTimers.current.push(window.setTimeout(() => handle(event), Math.max(0, at * 1000)));
      }
      demoTimers.current.push(
        window.setTimeout(() => {
          setDemoPlaying(false);
          finishDemo.current();
        }, (script.duration_s + 0.5) * 1000),
      );
    },
    [clearDemo, handle],
  );

  const startDemo = useCallback(async () => {
    unlockAudio();
    dispatch({ type: "ride/start", mode: "demo", plate: DEMO_PLATE, rideId: null });
    setStartPoint({ source: "demo" });
    modeRef.current = "demo";
    sim.start();
    void preloadDemoClips();
    const res = await api.demoRide();
    if (modeRef.current !== "demo") return; // ended while loading
    // The server's script is used only if it carries its own audio; otherwise the bundled script, whose
    // lines have voice clips here in the web app, so the demo sounds the same in Docker and on the demo site.
    const usable =
      res.ok && Array.isArray(res.data.events) && res.data.events.some((e) => e.event?.type === "play_audio");
    playScript(usable ? res.data : BUNDLED_DEMO, usable ? "api" : "bundled");
  }, [dispatch, playScript, sim, unlockAudio]);

  // --- Live ----------------------------------------------------------------
  const startLive = useCallback<Engine["startLive"]>(
    async ({ rideId, wsUrl, plate, announcement, origin, gps, fallbackReason }) => {
      unlockAudio();
      dispatch({ type: "ride/start", mode: "live", plate, rideId });
      modeRef.current = "live";
      const ws = new RideSocket(toWebSocketUrl(wsUrl), {
        onEvent: handle,
        onState: (value) => dispatch({ type: "connection", value }),
      });
      socket.current = ws;
      ws.connect();
      if (announcement) getPlayer().enqueue({ audioB64: announcement.audio_b64, codec: announcement.codec, chime: false });
      if (gps) {
        // Real ride: follow the phone. Send at most one location every 2 s.
        setStartPoint({ source: "gps" });
        sim.follow(origin);
        let lastSent = 0;
        stopWatch.current = watchPosition((p) => {
          sim.follow(p);
          const now = Date.now();
          if (now - lastSent < 2000) return;
          lastSent = now;
          ws.send({ type: "location", lat: p.lat, lng: p.lng, ts: now / 1000 });
        });
      } else {
        // No location: simulate the auto along the same demo route the server uses.
        setStartPoint({ source: "fallback", reason: fallbackReason ?? "Location not shared" });
        sim.start((s) => ws.send({ type: "location", lat: s.position.lat, lng: s.position.lng, ts: Date.now() / 1000 }), 2000);
      }
      await startMic();
    },
    [dispatch, getPlayer, handle, sim, startMic, unlockAudio],
  );

  const endRide = useCallback(() => {
    clearDemo();
    sim.stop();
    stopWatch.current?.();
    stopWatch.current = null;
    stopMic();
    socket.current?.close();
    socket.current = null;
    player.current?.clear();
    speaking.reset();
    const rideId = ride.rideId;
    dispatch({ type: "ride/end" });
    modeRef.current = "ended";
    if (rideId) void api.rideEnd(rideId);
  }, [clearDemo, dispatch, ride.rideId, sim, speaking, stopMic]);

  // The demo ride ends itself like a real one: once the script is over and Hera has stopped speaking,
  // the ride ends (the conversation is cleared) and, if she is on the Ride screen, the summary opens.
  useEffect(() => {
    finishDemo.current = () => {
      const tryEnd = (left: number) => {
        if (modeRef.current !== "demo") return; // she already ended it, or started something else
        if (playing.current && left > 0) {
          demoTimers.current.push(window.setTimeout(() => tryEnd(left - 1), 500));
          return;
        }
        endRide();
        if (window.location.pathname === "/app") router.push("/app/summary");
      };
      tryEnd(20);
    };
  }, [endRide, router]);

  // --- Route simulation ----------------------------------------------------
  const simulate = useCallback(
    (kind: SimulateKind) => {
      sim.setMode(kind);
      if (modeRef.current === "live") {
        socket.current?.send({ type: "simulate", kind });
        return;
      }
      // Demo: play the server's side of the exchange locally.
      handle({ type: "route_alert", kind, state: "asking" });
      handle({
        type: "ask_user",
        id: `q_${Date.now()}`,
        prompt_text: kind === "detour" ? "रास्ता बदल गया है। सब ठीक है?" : "गाड़ी काफ़ी देर से रुकी है। सब ठीक है?",
      });
    },
    [handle, sim],
  );

  const backOnRoute = useCallback(() => sim.setMode("driving"), [sim]);

  const demoQuote = useCallback(
    (amount: number) => {
      const meter = ride.fare?.meter ?? 126;
      handle({ type: "fare", state: "disputed", meter, quoted: amount });
    },
    [handle, ride.fare?.meter],
  );

  const demoChips = useCallback(
    () =>
      handle({
        type: "chips",
        items: [{ label: "Stop here" }, { label: "Left" }, { label: "Right" }, { label: "How much?" }],
      }),
    [handle],
  );

  const playChip = useCallback(
    (chip: Chip) => {
      unlockAudio();
      getPlayer().enqueue({ audioB64: chip.kannada_audio_b64 ?? null, codec: chip.codec ?? "mp3", chime: true, who: "you" });
    },
    [getPlayer, unlockAudio],
  );

  // --- Hold to talk --------------------------------------------------------
  const holdStart = useCallback(async () => {
    unlockAudio();
    if (!micSupported()) return false;
    try {
      await vad.current?.pause();
      recording.current = await startRecording();
      setHolding(true);
      dispatch({ type: "listen", value: "listening" });
      return true;
    } catch {
      setMic("denied");
      return false;
    }
  }, [dispatch, unlockAudio]);

  const holdStop = useCallback(async () => {
    const rec = recording.current;
    recording.current = null;
    setHolding(false);
    if (!rec) return;
    const turn = await rec.stop();
    if (modeRef.current !== "live") return; // ride ended while we were encoding
    if (turn) sendTurn(turn, "hold");
    else dispatch({ type: "listen", value: "listening" });
    await vad.current?.start();
  }, [dispatch, sendTurn]);

  useEffect(
    () => () => {
      clearDemo();
      sim.stop();
      stopWatch.current?.();
      socket.current?.close();
      void vad.current?.destroy();
    },
    [clearDemo, sim],
  );

  const value = useMemo<Engine>(
    () => ({
      unlockAudio,
      demo: { playing: demoPlaying, source: demoSource, start: startDemo },
      startLive,
      startPoint,
      endRide,
      simulate,
      demoQuote,
      backOnRoute,
      demoChips,
      playChip,
      hold: { start: holdStart, stop: holdStop, active: holding },
      mic,
      sim,
      speaking,
    }),
    [unlockAudio, demoPlaying, demoSource, startDemo, startLive, startPoint, endRide, simulate, demoQuote, backOnRoute, demoChips, playChip, holdStart, holdStop, holding, mic, sim, speaking],
  );

  return <EngineContext.Provider value={value}>{children}</EngineContext.Provider>;
}

export function useEngine(): Engine {
  const value = useContext(EngineContext);
  if (!value) throw new Error("useEngine must be used inside <RideEngineProvider>");
  return value;
}
