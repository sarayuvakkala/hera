"use client";

import type { ReactNode } from "react";
import { MotionConfig } from "motion/react";
import { HealthProvider } from "@/lib/health";
import { ProfileProvider } from "@/lib/profile";
import { RideProvider } from "@/lib/ride/RideProvider";
import { RideEngineProvider } from "@/lib/ride/engine";
import { StatusBanner } from "./StatusBanner";
import { TabBar } from "./TabBar";

/**
 * One responsive layout:
 *  - phone (<768 px): the app fills the screen, like a native app;
 *  - tablet and up: the same app inside a phone frame, centred;
 *  - laptop (≥1024 px): the frame sits beside a "stage" (added via the `stage` slot).
 */
export function AppShell({ children, stage }: { children: ReactNode; stage?: ReactNode }) {
  return (
    <MotionConfig reducedMotion="user">
      <HealthProvider>
      <ProfileProvider>
        <RideProvider>
          <RideEngineProvider>
          <div className="md:grain flex min-h-dvh items-stretch justify-center md:items-center md:gap-14 md:px-8 md:py-8">
            <div
              className="relative flex h-dvh w-full flex-col overflow-hidden bg-ink md:h-[min(880px,calc(100dvh-4rem))] md:w-[430px] md:shrink-0 md:rounded-phone md:border-[10px] md:border-[#05080a] md:shadow-[0_40px_120px_-30px_rgba(0,0,0,0.8),0_0_0_1px_var(--color-line)]"
              data-app-frame
            >
              <StatusBanner />
              <main id="main" className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain scrollbar-none">
                {children}
              </main>
              <TabBar />
            </div>
            {stage}
          </div>
          </RideEngineProvider>
        </RideProvider>
      </ProfileProvider>
      </HealthProvider>
    </MotionConfig>
  );
}
