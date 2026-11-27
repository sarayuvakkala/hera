"use client";

import { createContext, useContext, type ReactNode } from "react";
import { useDemoRide, type DemoRideControls } from "./useDemoRide";

const DemoContext = createContext<DemoRideControls | null>(null);

/** Hosts the demo player above the routes, so the demo keeps playing while you switch tabs. */
export function DemoProvider({ children }: { children: ReactNode }) {
  const controls = useDemoRide();
  return <DemoContext.Provider value={controls}>{children}</DemoContext.Provider>;
}

export function useDemo(): DemoRideControls {
  const value = useContext(DemoContext);
  if (!value) throw new Error("useDemo must be used inside <DemoProvider>");
  return value;
}
