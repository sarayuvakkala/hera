"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, isDemoSite } from "./api";
import type { HealthResponse } from "./contract";

export type HealthStatus =
  | { state: "checking" }
  /** The hosted demo site: there is no voice server here on purpose, and only the demo ride runs. */
  | { state: "demo_site" }
  | { state: "offline" }
  | { state: "online"; health: HealthResponse };

const HealthContext = createContext<HealthStatus>({ state: "checking" });

const POLL_MS = 30_000;

/** Polls GET /health. Never throws: a missing backend is just "offline". */
export function HealthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<HealthStatus>({ state: "checking" });

  useEffect(() => {
    let alive = true;
    if (isDemoSite()) {
      // Nothing to poll. Set after a tick so the first render matches the server-rendered page.
      const id = window.setTimeout(() => setStatus({ state: "demo_site" }), 0);
      return () => window.clearTimeout(id);
    }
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
