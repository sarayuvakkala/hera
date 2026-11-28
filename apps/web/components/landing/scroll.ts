"use client";

import { animate } from "motion/react";
import type { MouseEvent } from "react";

/** Height of the fixed header plus a little breathing room. */
const HEADER_OFFSET = 88;

let current: ReturnType<typeof animate> | null = null;

/**
 * Glide to a section: eases in slowly, travels fast, settles softly, and stops just below the
 * fixed header. Any wheel/touch/key input from the user cancels the glide. Instant for
 * reduced-motion users.
 */
export function scrollToSection(id: string): void {
  const el = document.getElementById(id);
  if (!el) return;
  const target = Math.max(0, el.getBoundingClientRect().top + window.scrollY - HEADER_OFFSET);
  history.replaceState(null, "", `#${id}`);

  current?.stop();
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    window.scrollTo(0, target);
    return;
  }

  const distance = Math.abs(target - window.scrollY);
  const cancel = () => current?.stop();
  const events = ["wheel", "touchstart", "keydown"] as const;
  events.forEach((e) => window.addEventListener(e, cancel, { once: true, passive: true }));

  current = animate(window.scrollY, target, {
    duration: Math.min(1.4, 0.55 + distance / 4000),
    ease: [0.65, 0, 0.25, 1],
    onUpdate: (y) => window.scrollTo(0, y),
    onComplete: () => events.forEach((e) => window.removeEventListener(e, cancel)),
  });
}

/** onClick for in-page links like <a href="#how">: keeps the real href for no-JS and new tabs. */
export function onSectionLink(e: MouseEvent<HTMLAnchorElement>): void {
  const href = e.currentTarget.getAttribute("href") ?? "";
  if (!href.startsWith("#") || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
  e.preventDefault();
  scrollToSection(href.slice(1));
}
