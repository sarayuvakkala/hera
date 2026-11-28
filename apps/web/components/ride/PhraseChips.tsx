"use client";

import { motion } from "motion/react";
import { Volume2 } from "lucide-react";
import type { Chip } from "@/lib/contract";
import { useEngine } from "@/lib/ride/engine";
import { popItem, springPop, stagger } from "@/lib/motion";

/**
 * After two misheard turns the server sends ready-made Kannada phrases (PRD §6, noise).
 * One tap plays the phrase to the driver.
 */
export function PhraseChips({ items }: { items: Chip[] }) {
  const { playChip } = useEngine();
  if (items.length === 0) return null;
  return (
    <section aria-label="Quick phrases for the driver" className="px-3 pb-2">
      <p className="px-2 pb-1.5 text-[0.82rem] font-bold text-peach/70">Hera didn&apos;t catch that. Tap to tell the driver:</p>
      <motion.ul className="flex gap-2 overflow-x-auto px-1 pb-1 scrollbar-none" initial="hidden" animate="show" variants={{ show: { transition: stagger(0.05) } }}>
        {items.map((chip) => (
          <motion.li key={chip.label} variants={popItem} className="shrink-0">
            <motion.button
              type="button"
              whileTap={{ scale: 0.88 }}
              transition={springPop}
              onClick={() => playChip(chip)}
              className="flex items-center gap-1.5 rounded-full bg-peach px-4 py-2.5 font-bold text-crimson"
            >
              <Volume2 aria-hidden className="size-4" /> {chip.label}
            </motion.button>
          </motion.li>
        ))}
      </motion.ul>
    </section>
  );
}
