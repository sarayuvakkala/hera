"use client";

import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, motion, type PanInfo } from "motion/react";
import { X } from "lucide-react";
import { easeInExpo, exitFast, springSoft } from "@/lib/motion";

/**
 * Bottom sheet rendered inside the phone frame. Springs up, flings down to close,
 * Escape closes it, and focus moves into it when it opens.
 */
export function Sheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const [frame, setFrame] = useState<Element | null>(null);

  useEffect(() => {
    // Look the frame up once on the client; the sheet then stays inside the phone on laptops.
    const el = document.querySelector("[data-app-frame]");
    const id = window.requestAnimationFrame(() => setFrame(el));
    return () => window.cancelAnimationFrame(id);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const onDragEnd = (_: unknown, info: PanInfo) => {
    if (info.offset.y > 90 || info.velocity.y > 550) onClose();
  };

  if (!frame) return null;
  return createPortal(
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            key="scrim"
            className="absolute inset-0 z-40 bg-black/55"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0, transition: exitFast }}
            onClick={onClose}
          />
          <motion.div
            key="sheet"
            role="dialog"
            aria-modal="true"
            aria-label={title}
            tabIndex={-1}
            ref={(el) => el?.focus({ preventScroll: true })}
            className="absolute inset-x-0 bottom-0 z-50 max-h-[92%] overflow-y-auto rounded-t-[30px] bg-wine/95 backdrop-blur-xl text-cream px-5 pt-3 pb-[max(1.5rem,env(safe-area-inset-bottom))] ring-1 ring-peach/20 outline-none scrollbar-none"
            initial={{ y: "100%" }}
            animate={{ y: 0, transition: springSoft }}
            exit={{ y: "100%", transition: { duration: 0.28, ease: easeInExpo } }}
            drag="y"
            dragConstraints={{ top: 0, bottom: 0 }}
            dragElastic={{ top: 0.04, bottom: 0.6 }}
            onDragEnd={onDragEnd}
          >
            <div className="mx-auto mb-4 h-1.5 w-12 rounded-full bg-peach/25" aria-hidden />
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-lead font-bold">{title}</h2>
              <button type="button" onClick={onClose} className="press grid size-11 place-items-center rounded-full bg-peach/10" aria-label="Close">
                <X aria-hidden className="size-5" />
              </button>
            </div>
            {children}
          </motion.div>
        </>
      )}
    </AnimatePresence>,
    frame,
  );
}
