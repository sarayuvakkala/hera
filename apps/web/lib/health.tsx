"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";
import type { HealthResponse } from "./contract";

export type HealthStatus =
  | { state: "checking" }
  | { state: "offline" }
  | { state: "online"; health: HealthResponse };

const HealthContext = createContext<HealthStatus>({ state: "checking" });

const POLL_MS = 30_000;

/** Polls GET /health. Never throws: a missing backend is just "offline". */
export function HealthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<HealthStatus>({ state: "checking" });

  useEffect(() => {
    let alive = true;
    const check = async () => {
      const res = await api.health();
      if (!alive) return;
      setStatus(res.ok ? { state: "online", health: res.data } : { state: "offline" });
    };
    void check();
    const timer = window.setInterval(check, POLL_MS);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  return <HealthContext.Provider value={status}>{children}</HealthContext.Provider>;
}

export const useHealth = () => useContext(HealthContext);

/** True when real voice AI can run: the API is up and Sarvam has a key. */
export function useVoiceAiReady(): boolean {
  const health = useHealth();
  return health.state === "online" && health.health.providers.sarvam === "ok";
}
