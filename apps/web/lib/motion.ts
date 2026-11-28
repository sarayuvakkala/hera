import type { Transition } from "motion/react";

/**
 * Motion vocabulary for Hera. Two ideas, used everywhere:
 *  - things ARRIVE on a spring with a little overshoot (jumpy, elastic);
 *  - things LEAVE on an ease-in curve that starts slow and finishes fast.
 * Reduced-motion users get instant changes (see <MotionConfig reducedMotion="user">).
 */

/** Big, bouncy arrival: the listening orb, the fare lock stamp. */
export const springPop: Transition = { type: "spring", stiffness: 520, damping: 16, mass: 0.9 };

/** Everyday arrival: bubbles, cards, list rows. Settles quickly with a small overshoot. */
export const springSoft: Transition = { type: "spring", stiffness: 380, damping: 24, mass: 0.8 };

/** Shared-layout movement such as the tab pill sliding between tabs. */
export const springGlide: Transition = { type: "spring", stiffness: 300, damping: 26 };

/** Slow start, fast finish: exits and page departures. */
export const easeInExpo = [0.7, 0, 0.84, 0] as const;
/** Fast start, gentle landing: page entries that should not bounce. */
export const easeOutExpo = [0.16, 1, 0.3, 1] as const;

export const exitFast: Transition = { duration: 0.22, ease: easeInExpo };

/** Stagger children of a list container. */
export const stagger = (step = 0.06, delay = 0): Transition => ({ staggerChildren: step, delayChildren: delay });

/** Variants for a list item that pops in from below and drops out quickly. */
export const popItem = {
  hidden: { opacity: 0, y: 18, scale: 0.96 },
  show: { opacity: 1, y: 0, scale: 1, transition: springSoft },
  exit: { opacity: 0, y: -8, scale: 0.98, transition: exitFast },
} as const;
