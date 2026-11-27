"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { isServerEvent, type DemoScript, type ServerEvent } from "../contract";
import { useRideDispatch } from "./RideProvider";
import { BUNDLED_DEMO } from "./demo-script";

export const DEMO_PLATE = "KA05AB1234";

export type DemoSource = "api" | "bundled";

export interface DemoRideControls {
  playing: boolean;
  source: DemoSource | null;
  start: (script?: DemoScript, source?: DemoSource) => void;
  stop: () => void;
}

/**
 * Plays a scripted ride by feeding its events, on their timestamps, through the same reducer
 * the live WebSocket uses. So the demo exercises exactly the real UI paths, SOS rule included.
 */
export function useDemoRide(onEvent?: (event: ServerEvent) => void): DemoRideControls {
  const dispatch = useRideDispatch();
  const timers = useRef<number[]>([]);
  const [playing, setPlaying] = useState(false);
  const [source, setSource] = useState<DemoSource | null>(null);
  const onEventRef = useRef(onEvent);
  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  const clear = useCallback(() => {
    timers.current.forEach((id) => window.clearTimeout(id));
    timers.current = [];
  }, []);

  const stop = useCallback(() => {
    clear();
    setPlaying(false);
  }, [clear]);

  const start = useCallback(
    (script: DemoScript = BUNDLED_DEMO, from: DemoSource = "bundled") => {
      clear();
      setSource(from);
      setPlaying(true);
      dispatch({ type: "ride/start", mode: "demo", plate: DEMO_PLATE, rideId: null });
      for (const { at, event } of script.events) {
        if (!isServerEvent(event)) continue;
        const id = window.setTimeout(() => {
          dispatch({ type: "server", event });
          onEventRef.current?.(event);
        }, Math.max(0, at * 1000));
        timers.current.push(id);
      }
      // The demo ride keeps running after the script so the screen can be explored; only the
      // player stops. The rider ends it with "End ride".
      timers.current.push(window.setTimeout(() => setPlaying(false), (script.duration_s + 0.5) * 1000));
    },
    [clear, dispatch],
  );

  useEffect(() => clear, [clear]);

  return { playing, source, start, stop };
}
