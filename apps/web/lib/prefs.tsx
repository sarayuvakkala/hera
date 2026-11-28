"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { DEFAULT_FACES, sanitizeFaces, type RideFaces } from "./avatars";
import type { Home } from "./places";
import { localDb } from "./profile";

/**
 * Ride faces and friends' homes. Like the profile, they live only in IndexedDB on this phone: never
 * sent to our server, never in a URL or a log. Kept apart from the profile so they can be changed
 * any time (from a ride) without redoing the voice setup, and so the demo can use them too.
 */

const FACES_KEY = "faces";
const HOMES_KEY = "homes";

interface PrefsState {
  faces: RideFaces;
  homes: Home[];
  setFaces: (faces: RideFaces) => void;
  setHomes: (homes: Home[]) => void;
}

const PrefsContext = createContext<PrefsState | null>(null);

function sanitizeHomes(raw: unknown): Home[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter(
    (h): h is Home =>
      typeof h?.id === "string" &&
      typeof h?.label === "string" &&
      typeof h?.name === "string" &&
      typeof h?.position?.lat === "number" &&
      typeof h?.position?.lng === "number",
  );
}

export function PrefsProvider({ children }: { children: ReactNode }) {
  const [faces, setFacesState] = useState<RideFaces>(DEFAULT_FACES);
  const [homes, setHomesState] = useState<Home[]>([]);

  useEffect(() => {
    let alive = true;
    void Promise.all([localDb.load<unknown>(FACES_KEY), localDb.load<unknown>(HOMES_KEY)])
      .then(([f, h]) => {
        if (!alive) return;
        setFacesState(sanitizeFaces(f));
        setHomesState(sanitizeHomes(h));
      })
      .catch(() => undefined); // no IndexedDB (private window): defaults for this visit
    return () => {
      alive = false;
    };
  }, []);

  const setFaces = useCallback((next: RideFaces) => {
    setFacesState(next);
    void localDb.save(FACES_KEY, next).catch(() => undefined);
  }, []);

  const setHomes = useCallback((next: Home[]) => {
    setHomesState(next);
    void localDb.save(HOMES_KEY, next).catch(() => undefined);
  }, []);

  const value = useMemo(() => ({ faces, homes, setFaces, setHomes }), [faces, homes, setFaces, setHomes]);
  return <PrefsContext.Provider value={value}>{children}</PrefsContext.Provider>;
}

export function usePrefs(): PrefsState {
  const value = useContext(PrefsContext);
  if (!value) throw new Error("usePrefs must be used inside <PrefsProvider>");
  return value;
}
