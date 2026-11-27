"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "motion/react";
import { AudioLines, ReceiptText, ScrollText, UserRoundCog } from "lucide-react";
import { cn } from "@/lib/cn";
import { springGlide } from "@/lib/motion";

const TABS = [
  { href: "/app", label: "Ride", icon: AudioLines },
  { href: "/app/setup", label: "Setup", icon: UserRoundCog },
  { href: "/app/alerts", label: "Alert log", icon: ScrollText },
  { href: "/app/summary", label: "Summary", icon: ReceiptText },
] as const;

/**
 * Bottom tab bar with a pill that glides between tabs on a spring.
 * Deliberately has NO unread badge: the bar is visible on the Ride screen, and a badge
 * appearing on "Alert log" during an SOS would tell the driver something happened.
 */
export function TabBar() {
  const pathname = usePathname();

  return (
    <nav aria-label="Main" className="border-t border-line/70 bg-ink-2/95 px-3 pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur">
      <ul className="grid grid-cols-4 gap-1">
        {TABS.map(({ href, label, icon: Icon }) => {
          const active = href === "/app" ? pathname === "/app" : pathname.startsWith(href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "press relative flex flex-col items-center gap-1 rounded-control px-1 py-2 text-[0.8rem] font-bold",
                  active ? "text-rose-ink" : "text-mute hover:text-paper",
                )}
              >
                {active && (
                  <motion.span
                    layoutId="tab-pill"
                    transition={springGlide}
                    className="absolute inset-0 rounded-control bg-rose"
                    aria-hidden
                  />
                )}
                <Icon aria-hidden className="relative size-[22px]" strokeWidth={1.9} />
                <span className="relative">{label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
