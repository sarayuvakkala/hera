"use client";

import { createContext, useContext, useMemo, useReducer, type Dispatch, type ReactNode } from "react";
import { initialStore, rideReducer, type LogEntry, type RideAction, type RideView } from "./store";

/*
 * Two contexts, so the Ride screen can subscribe to ride state without ever subscribing to the
 * Alert log. An SOS event only changes the log, so Ride screen components never re-render.
 */
const RideContext = createContext<RideView | null>(null);
const LogContext = createContext<LogEntry[] | null>(null);
const DispatchContext = createContext<Dispatch<RideAction> | null>(null);

export function RideProvider({ children }: { children: ReactNode }) {
  const [store, dispatch] = useReducer(rideReducer, initialStore);
  const ride = store.ride;
  const log = store.log;
  // useMemo keeps the provided value stable across unrelated updates.
  const rideValue = useMemo(() => ride, [ride]);
  const logValue = useMemo(() => log, [log]);
  return (
    <DispatchContext.Provider value={dispatch}>
      <RideContext.Provider value={rideValue}>
        <LogContext.Provider value={logValue}>{children}</LogContext.Provider>
      </RideContext.Provider>
    </DispatchContext.Provider>
  );
}

function need<T>(value: T | null, name: string): T {
  if (value === null) throw new Error(`${name} must be used inside <RideProvider>`);
  return value;
}

/** Ride state for the Ride screen. Never contains SOS state. */
export const useRide = () => need(useContext(RideContext), "useRide");
/** Alert log, for the Alert log screen and the laptop stage only. */
export const useAlertLog = () => need(useContext(LogContext), "useAlertLog");
export const useRideDispatch = () => need(useContext(DispatchContext), "useRideDispatch");
