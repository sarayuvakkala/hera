"use client";

import { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { CameraOff, ScanLine } from "lucide-react";

const PLATE_RE = /([A-Z]{2})\s*-?\s*(\d{1,2})\s*-?\s*([A-Z]{0,3})\s*-?\s*(\d{1,4})/;

/** Pull a plate like "KA 05 AB 1234" out of whatever the auto's QR card encodes. */
export function plateFromText(text: string): string | null {
  const m = PLATE_RE.exec(text.toUpperCase());
  if (!m) return null;
  return `${m[1]}${(m[2] ?? "").padStart(2, "0")}${m[3]}${m[4]}`;
}

/**
 * Camera QR scan with @zxing/browser. Stops the camera as soon as a plate is found or the
 * component unmounts. On any failure the parent's typed field is the fallback.
 */
export function PlateScanner({ onPlate }: { onPlate: (plate: string) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<"starting" | "scanning" | "failed">("starting");
  const reduce = useReducedMotion();
  const onPlateRef = useRef(onPlate);
  useEffect(() => {
    onPlateRef.current = onPlate;
  }, [onPlate]);

  useEffect(() => {
    let stop: (() => void) | null = null;
    let cancelled = false;
    (async () => {
      try {
        const { BrowserQRCodeReader } = await import("@zxing/browser");
        const reader = new BrowserQRCodeReader();
        const controls = await reader.decodeFromConstraints({ video: { facingMode: "environment" } }, video.current ?? undefined, (result) => {
          if (!result) return;
          const plate = plateFromText(result.getText());
          if (plate) {
            controls.stop();
            onPlateRef.current(plate);
          }
        });
        stop = () => controls.stop();
        if (cancelled) stop();
        else setState("scanning");
      } catch {
        if (!cancelled) setState("failed");
      }
    })();
    return () => {
      cancelled = true;
      stop?.();
    };
  }, []);

  if (state === "failed") {
    return (
      <div className="flex items-center gap-3 rounded-[18px] bg-peach/10 p-4 text-[0.95rem] text-peach/65 ring-1 ring-peach/20">
        <CameraOff aria-hidden className="size-5 shrink-0" /> Camera not available. Type the number below instead.
      </div>
    );
  }

  return (
    <div className="relative aspect-[4/3] overflow-hidden rounded-surface bg-black ring-1 ring-peach/20">
      <video ref={video} className="size-full object-cover" muted playsInline aria-label="Camera preview for the auto's QR card" />
      <div className="pointer-events-none absolute inset-8 rounded-[18px] border-2 border-coral/80" aria-hidden />
      <motion.div
        aria-hidden
        className="pointer-events-none absolute inset-x-8 h-0.5 bg-peach shadow-[0_0_12px_var(--color-rose)]"
        initial={{ top: "15%" }}
        animate={reduce ? { top: "50%" } : { top: ["15%", "85%", "15%"] }}
        transition={{ duration: 2.4, repeat: Infinity, ease: [0.45, 0, 0.55, 1] }}
      />
      <p className="absolute inset-x-0 bottom-3 flex items-center justify-center gap-1.5 text-[0.9rem] font-bold text-white">
        <ScanLine aria-hidden className="size-4" /> {state === "starting" ? "Opening camera…" : "Point at the auto's QR card"}
      </p>
    </div>
  );
}
