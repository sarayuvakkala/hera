"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Contact, PassengerLang } from "./contract";

/**
 * Her profile lives ONLY in IndexedDB on her own phone (PRD §7.3). Never localStorage,
 * never a URL, never a log. The voiceprint and voice_id are sent per request and kept nowhere else.
 */
export interface Profile {
  language: PassengerLang;
  contacts: Contact[];
  consent: boolean;
  voiceprint: string | null;
  voiceId: string | null;
  /** Her cloning sample from /setup/enroll. Only her voice is copied; the driver's never is. */
  voiceSample?: string | null;
  cloning: "ok" | "unavailable";
  wakeText: string;
  safeText: string;
  /** Her own end-of-ride phrase (older saved profiles do not have one). */
  endText?: string | null;
  /** False when the server couldn't verify her recordings (offline / not built yet). */
  verified: boolean;
  updatedAt: number;
}

const DB_NAME = "hera";
const STORE = "profile";
const KEY = "me";

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function tx<T>(mode: IDBTransactionMode, run: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await openDb();
  try {
    return await new Promise<T>((resolve, reject) => {
      const req = run(db.transaction(STORE, mode).objectStore(STORE));
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  } finally {
    db.close();
  }
}

export const profileDb = {
  load: () => tx<Profile | undefined>("readonly", (s) => s.get(KEY) as IDBRequest<Profile | undefined>),
  save: (p: Profile) => tx("readwrite", (s) => s.put(p, KEY)),
  clear: () => tx("readwrite", (s) => s.delete(KEY)),
};

/** Other small things kept on this phone only (ride faces, friends' homes), beside the profile. */
export const localDb = {
  load: <T,>(key: string) => tx<T | undefined>("readonly", (s) => s.get(key) as IDBRequest<T | undefined>),
  save: <T,>(key: string, value: T) => tx("readwrite", (s) => s.put(value, key)),
};

interface ProfileState {
  profile: Profile | null;
  loaded: boolean;
  save: (p: Profile) => Promise<void>;
  clear: () => Promise<void>;
}

const ProfileContext = createContext<ProfileState | null>(null);

export function ProfileProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let alive = true;
    profileDb
      .load()
      .then((p) => alive && setProfile(p ?? null))
      .catch(() => alive && setProfile(null))
      .finally(() => alive && setLoaded(true));
    return () => {
      alive = false;
    };
  }, []);

  const save = useCallback(async (p: Profile) => {
    await profileDb.save(p);
    setProfile(p);
  }, []);

  const clear = useCallback(async () => {
    await profileDb.clear();
    setProfile(null);
  }, []);

  const value = useMemo(() => ({ profile, loaded, save, clear }), [profile, loaded, save, clear]);
  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
}

export function useProfile(): ProfileState {
  const value = useContext(ProfileContext);
  if (!value) throw new Error("useProfile must be used inside <ProfileProvider>");
  return value;
}

/** Example phrases from the PRD, used as placeholders and in the demo. */
export const EXAMPLE_WAKE = "Chalo Meera ride shuru karo";
export const EXAMPLE_SAFE = "Amma, kal neeli saree dhulwa dena";
export const EXAMPLE_END = "Shaam ko chai peene chalenge";

export function contactNames(contacts: Contact[]): string {
  const names = contacts.map((c) => c.label.trim()).filter(Boolean);
  if (names.length === 0) return "your family";
  return names.join(", ");
}
