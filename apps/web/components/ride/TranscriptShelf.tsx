"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { animate, motion, useMotionValue, type PanInfo } from "motion/react";
import { ChevronUp } from "lucide-react";
import { springSoft } from "@/lib/motion";

export type ShelfSnap = "peek" | "half" | "full";

/** Height of the one-line "latest" strip shown when the shelf is down. */
const PEEK_WINDOW = 40;
/** Gap kept between the floating header and the shelf when it is all the way up. */
const TOP_GAP = 10;

function useHeight(ref: RefObject<HTMLElement | null>): number {
  const [h, setH] = useState(0);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setH(el.offsetHeight));
    ro.observe(el);
    setH(el.offsetHeight);
    return () => ro.disconnect();
  }, [ref]);
  return h;
}

/**
 * The conversation shelf, like the bottom sheet in a ride app. Down ("peek") it shows the two faces,
 * the newest line and the controls over the map; drag the handle up (or tap it) to read the whole
 * conversation. Only the conversation inside it scrolls.
 */
export function TranscriptShelf({
  top,
  bottom,
  latest,
  count,
  children,
  onVisibleHeight,
  onSnap,
  reserveTop = 0,
}: {
  /** Height of the floating header: the shelf never goes over it. */
  reserveTop?: number;
  onSnap?: (snap: ShelfSnap) => void;
  /** The newest line, shown on its own when the shelf is down (null hides the strip). */
  latest: ReactNode | null;
  /** Always shown at the top of the shelf (the two faces). */
  top: ReactNode;
  /** Always shown at the bottom (check-ins, chips, the talk/end dock). */
  bottom: ReactNode;
  count: number;
  /** The conversation. */
  children: ReactNode;
  /** How much of the screen the shelf covers, so the map can keep her in the clear part. */
  onVisibleHeight?: (px: number) => void;
}) {
  const frame = useRef<HTMLDivElement>(null);
  const topRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const frameH = useHeight(frame);
  const topH = useHeight(topRef);
  const bottomH = useHeight(bottomRef);
  const [snap, setSnap] = useState<ShelfSnap>("peek");
  const height = useMotionValue(0);
  const dragStart = useRef(0);
  const panned = useRef(false);

  const peekH = topH + bottomH + (latest ? PEEK_WINDOW : 0) + 28; // 28: the handle
  const fullH = Math.max(peekH, frameH - reserveTop - TOP_GAP);
  const halfH = Math.min(fullH, Math.max(peekH + 150, Math.round(frameH * 0.6)));
  const target = useCallback((s: ShelfSnap) => (s === "full" ? fullH : s === "half" ? halfH : peekH), [fullH, halfH, peekH]);

  // Settle on the current snap point whenever the pieces change size (a check-in appears, the phone rotates).
  useEffect(() => {
    if (!frameH || !topH) return;
    const to = target(snap);
    onVisibleHeight?.(to);
    if (height.get() === 0) {
      height.set(to); // first layout: no animation from zero
      return;
    }
    const ctl = animate(height, to, springSoft);
    return () => ctl.stop();
  }, [frameH, topH, snap, target, height, onVisibleHeight]);

  useEffect(() => {
    onSnap?.(snap);
  }, [snap, onSnap]);

  // Keep the newest line in view.
  useEffect(() => {
    const el = list.current;
    if (!el) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollTo({ top: el.scrollHeight, behavior: reduce ? "auto" : "smooth" });
  }, [count, snap]);

  const onPanStart = () => {
    panned.current = true;
    dragStart.current = height.get();
  };
  const onPan = (_: PointerEvent, info: PanInfo) => {
    height.set(Math.min(fullH + 24, Math.max(peekH - 24, dragStart.current - info.offset.y)));
  };
  const onPanEnd = (_: PointerEvent, info: PanInfo) => {
    // Where it would come to rest with this flick, then the nearest snap point.
    const projected = height.get() - info.velocity.y * 0.18;
    const options: ShelfSnap[] = ["peek", "half", "full"];
    const best = options.reduce((a, b) => (Math.abs(target(b) - projected) < Math.abs(target(a) - projected) ? b : a));
    if (best === snap) animate(height, target(best), springSoft);
    setSnap(best);
  };

  const open = snap !== "peek";

  return (
    <div ref={frame} className="pointer-events-none absolute inset-0">
      <motion.section
        aria-label="Conversation and controls"
        style={{ height }}
        className="pointer-events-auto absolute inset-x-0 bottom-0 flex flex-col overflow-hidden rounded-t-[28px] bg-wine/88 shadow-[0_-24px_60px_-20px_rgba(0,0,0,0.85)] ring-1 ring-peach/15 backdrop-blur-xl"
      >
        <motion.button
          type="button"
          onPanStart={onPanStart}
          onPan={onPan}
          onPanEnd={onPanEnd}
          onClick={() => {
            // A drag also ends in a click: only a real tap toggles.
            if (panned.current) {
              panned.current = false;
              return;
            }
            setSnap(open ? "peek" : "full");
          }}
          aria-expanded={open}
          aria-label={open ? "Lower the conversation" : `Show the whole conversation (${count} lines)`}
          className="flex h-7 shrink-0 cursor-grab touch-none items-center justify-center gap-2 active:cursor-grabbing"
        >
          <span aria-hidden className="h-1.5 w-11 rounded-full bg-peach/35" />
          <motion.span aria-hidden animate={{ rotate: open ? 180 : 0 }} transition={springSoft} className="text-peach/50">
            <ChevronUp className="size-4" strokeWidth={2.6} />
          </motion.span>
        </motion.button>

        <div ref={topRef} className="shrink-0">
          {top}
        </div>

        {open ? (
          <div ref={list} className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pt-2 scrollbar-none" aria-label="Conversation" role="region">
            {children}
            <p className="pt-3 pb-2 text-center text-[0.75rem] font-bold text-peach/45">This conversation is deleted when the ride ends.</p>
          </div>
        ) : latest ? (
          <button
            type="button"
            onClick={() => setSnap("half")}
            className="flex min-h-0 flex-1 items-center px-4"
            aria-label={`Latest line. Show the whole conversation (${count} lines)`}
          >
            {latest}
          </button>
        ) : (
          <div className="min-h-0 flex-1" />
        )}

        <div ref={bottomRef} className="shrink-0">
          {bottom}
        </div>
      </motion.section>
    </div>
  );
}
