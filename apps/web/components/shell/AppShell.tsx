"use client";

import type { ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { MotionConfig } from "motion/react";
import { ArrowLeft } from "lucide-react";
import { HealthProvider } from "@/lib/health";
import { ProfileProvider } from "@/lib/profile";
import { RideProvider } from "@/lib/ride/RideProvider";
import { RideEngineProvider } from "@/lib/ride/engine";
import { Logo } from "@/components/brand/Logo";
import nightStreet from "@/public/images/bengaluru-night.webp";
import { StatusBanner } from "./StatusBanner";
import { TabBar } from "./TabBar";

/**
 * The app frame:
 *  - phone (<768 px): the app fills the screen, like a native app;
 *  - tablet and laptop: the same app in a centred phone, over a soft photo of Bengaluru at night.
 */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <MotionConfig reducedMotion="user">
      <HealthProvider>
        <ProfileProvider>
          <RideProvider>
            <RideEngineProvider>
              <div className="relative flex min-h-dvh items-stretch justify-center md:items-center md:px-8 md:py-8">
                {/* Laptop backdrop: the photo, blurred and washed in wine so the phone stays the focus. */}
                <div aria-hidden className="pointer-events-none fixed inset-0 hidden md:block">
                  <Image src={nightStreet} alt="" fill priority sizes="100vw" className="scale-110 object-cover blur-md" placeholder="blur" />
                  <div className="absolute inset-0 bg-wine/60" />
                  <div className="absolute inset-0 bg-[radial-gradient(55%_65%_at_50%_45%,transparent,color-mix(in_oklab,var(--color-wine)_85%,transparent))]" />
                </div>
                <Link
                  href="/"
                  className="press absolute top-6 left-8 z-10 hidden items-center gap-3 rounded-control py-1 pr-3 text-cream/85 hover:text-cream md:flex"
                >
                  <ArrowLeft aria-hidden className="size-5" />
                  <Logo size={34} />
                </Link>

                <div
                  className="relative flex h-dvh w-full flex-col overflow-hidden bg-ink md:h-[min(880px,calc(100dvh-4rem))] md:w-[430px] md:shrink-0 md:rounded-phone md:border-[10px] md:border-[#1a0811] md:shadow-[0_50px_140px_-30px_rgba(10,0,5,0.9),0_0_0_1px_rgba(255,211,222,0.15)]"
                  data-app-frame
                >
                  <StatusBanner />
                  <main id="main" className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain scrollbar-none">
                    {children}
                  </main>
                  <TabBar />
                </div>
              </div>
            </RideEngineProvider>
          </RideProvider>
        </ProfileProvider>
      </HealthProvider>
    </MotionConfig>
  );
}
