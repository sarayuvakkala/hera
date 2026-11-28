"use client";

import { useEffect, useRef, useState } from "react";
import { CameraOff, Loader2, ScanText, X } from "lucide-react";
import { createPlateReader, type PlateReader } from "@/lib/plate-ocr";

/**
 * The camera, inside Hera: she points it at the back plate of the auto and Hera reads the number by itself
 * (or when she taps "Read now"). Nothing is saved:
 *   - no photo is taken with the phone's camera app, so nothing lands in her gallery
 *   - frames are only looked at, in memory, on her phone; nothing is uploaded
 *   - the moment a plate is found (or she closes this) the camera is switched off and the picture is gone
 */
export function PlateCamera({ onPlate, onClose }: { onPlate: (plate: string) => void; onClose: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<"starting" | "watching" | "failed">("starting");
  const [note, setNote] = useState<string | null>(null);
  const force = useRef(false);
  const onPlateRef = useRef(onPlate);
  useEffect(() => {
    onPlateRef.current = onPlate;
  }, [onPlate]);

  useEffect(() => {
    let stopped = false;
    let stream: MediaStream | null = null;
    let reader: PlateReader | null = null;
    const frame = document.createElement("canvas"); // the working copy of one frame, cleared right after use

    const shutDown = async () => {
      stopped = true;
      stream?.getTracks().forEach((t) => t.stop());
      stream = null;
      if (video.current) video.current.srcObject = null;
      frame.width = 0;
      await reader?.close();
      reader = null;
    };

    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } },
          audio: false,
        });
      } catch {
        if (!stopped) setState("failed");
        return;
      }
      if (stopped) return void (await shutDown());
      const el = video.current;
      if (!el) return void (await shutDown());
      el.srcObject = stream;
      await el.play().catch(() => undefined);
      reader = await createPlateReader();
      if (stopped) return void (await shutDown());
      if (!reader) {
        setNote("Hera couldn't start the plate reader. Say or type the number instead.");
        setState("failed");
        return void (await shutDown());
      }
      setState("watching");
      while (!stopped) {
        if (el.readyState >= 2 && el.videoWidth > 0) {
          frame.width = el.videoWidth;
          frame.height = el.videoHeight;
          frame.getContext("2d")?.drawImage(el, 0, 0);
          const plate = await reader.read(frame);
          frame.width = 0; // the picture is gone as soon as it has been read
          if (stopped) break;
          if (plate) {
            await shutDown();
            onPlateRef.current(plate);
            return;
          }
          if (force.current) {
            force.current = false;
            setNote("Couldn't read a plate yet. Move closer and hold steady, with the plate in the box.");
          }
        }
        await new Promise((r) => setTimeout(r, 350));
      }
    })();

    return () => {
      void shutDown();
    };
  }, []);

  if (state === "failed") {
    return (
      <div className="grid gap-3 rounded-[18px] bg-peach/10 p-4 text-[0.95rem] text-peach/75 ring-1 ring-peach/20">
        <p className="flex items-center gap-3">
          <CameraOff aria-hidden className="size-5 shrink-0" /> {note ?? "Camera not available. Allow it in the browser, or say or type the number."}
        </p>
        <button type="button" onClick={onClose} className="press rounded-[14px] bg-peach/10 py-2.5 font-bold ring-1 ring-peach/20">
          Close
        </button>
      </div>
    );
  }

  return (
    <div>
      <div className="relative overflow-hidden rounded-[22px] bg-black/50 ring-1 ring-peach/25">
        <video ref={video} playsInline muted aria-label="Camera view: point it at the number plate" className="aspect-[4/3] w-full object-cover" />
        {/* the box she should fit the plate in */}
        <div aria-hidden className="pointer-events-none absolute inset-0 grid place-items-center">
          <div className="h-[34%] w-[78%] rounded-[14px] border-2 border-peach/80 shadow-[0_0_0_9999px_rgba(0,0,0,0.35)]" />
        </div>
        {state === "starting" && (
          <div className="absolute inset-0 grid place-items-center bg-black/40">
            <Loader2 aria-label="Starting the camera" className="size-8 animate-spin text-peach" />
          </div>
        )}
      </div>
      <p className="mt-2 text-[0.85rem] leading-snug text-peach/70">Point at the back number plate. Hera reads it by itself. Nothing is saved.</p>
      <div className="mt-2 grid grid-cols-2 gap-2">
        <button
          type="button"
          disabled={state !== "watching"}
          onClick={() => {
            force.current = true;
            setNote("Reading…");
          }}
          className="press flex items-center justify-center gap-2 rounded-[18px] bg-peach py-3 font-extrabold text-coral-ink disabled:opacity-50"
        >
          <ScanText aria-hidden className="size-5" /> Read now
        </button>
        <button type="button" onClick={onClose} className="press flex items-center justify-center gap-2 rounded-[18px] bg-peach/10 py-3 font-bold ring-1 ring-peach/20">
          <X aria-hidden className="size-5" /> Close
        </button>
      </div>
      {note && (
        <p role="status" className="mt-2 text-[0.85rem] text-mustard">
          {note}
        </p>
      )}
    </div>
  );
}
