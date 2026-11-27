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
    <nav aria-label="Main" className="relative border-t border-peach/10 bg-wine/55 px-3 pt-2 pb-[max(0.6rem,env(safe-area-inset-bottom))] backdrop-blur-xl">
      <ul className="grid grid-cols-4 gap-1">
        {TABS.map(({ href, label, icon: Icon }) => {
          const active = href === "/app" ? pathname === "/app" : pathname.startsWith(href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "press relative flex flex-col items-center gap-0.5 rounded-[18px] px-1 py-1.5 text-[0.78rem] font-bold",
                  active ? "text-wine" : "text-peach/65 hover:text-peach",
                )}
              >
                {active && (
                  <motion.span
                    layoutId="tab-pill"
                    transition={springGlide}
                    className="absolute inset-0 rounded-[18px] bg-peach shadow-[0_8px_24px_-10px_rgba(254,229,202,0.6)]"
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
