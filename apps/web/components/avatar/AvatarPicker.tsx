"use client";

import { useMemo, useState } from "react";
import { motion } from "motion/react";
import { Check } from "lucide-react";
import { AVATAR_COLORS, FACE_SEEDS, colorHex, faceUri, type AvatarChoice, type AvatarColor, type RideFaces } from "@/lib/avatars";
import { cn } from "@/lib/cn";
import { springGlide, springPop } from "@/lib/motion";

/** One face in its colour. Decorative by default: the name next to it says who it is. */
export function Face({ choice, size = 56, className }: { choice: AvatarChoice; size?: number; className?: string }) {
  const src = useMemo(() => faceUri(choice.seed), [choice.seed]);
  return (
    <span
      className={cn("relative block shrink-0 overflow-hidden rounded-full ring-[3px]", className)}
      style={{ width: size, height: size, background: colorHex(choice.color), ["--tw-ring-color" as string]: colorHex(choice.color) }}
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- an inline SVG data URI drawn on the phone */}
      <img src={src} alt="" width={size} height={size} className="size-full scale-[1.08] object-cover" draggable={false} />
    </span>
  );
}

type Who = keyof RideFaces;

/**
 * Pick a face and a colour for her and for the driver. Faces are illustrations drawn on the phone
 * (no photos). Changes apply straight away.
 */
export function AvatarPicker({ value, onChange }: { value: RideFaces; onChange: (next: RideFaces) => void }) {
  const [who, setWho] = useState<Who>("me");
  const current = value[who];
  const set = (patch: Partial<AvatarChoice>) => onChange({ ...value, [who]: { ...current, ...patch } });

  return (
    <div>
      <div className="relative grid grid-cols-2 rounded-full bg-peach/10 p-1 ring-1 ring-peach/20" role="tablist" aria-label="Whose face">
        {(["me", "driver"] as const).map((w) => (
          <button
            key={w}
            type="button"
            role="tab"
            aria-selected={who === w}
            onClick={() => setWho(w)}
            className={cn("relative z-10 flex items-center justify-center gap-2 rounded-full py-2 font-bold transition-colors", who === w ? "text-crimson" : "text-peach/75")}
          >
            {who === w && <motion.span layoutId="face-tab" className="absolute inset-0 -z-10 rounded-full bg-peach" transition={springGlide} />}
            <Face choice={value[w]} size={26} className="ring-2" />
            {w === "me" ? "You" : "Driver"}
          </button>
        ))}
      </div>

      <div className="mt-3 grid grid-cols-4 gap-2.5" role="radiogroup" aria-label={who === "me" ? "Your face" : "Driver's face"}>
        {FACE_SEEDS[who].map((seed, i) => {
          const on = current.seed === seed;
          return (
            <motion.button
              key={seed}
              type="button"
              role="radio"
              aria-checked={on}
              aria-label={`Face ${i + 1}`}
              onClick={() => set({ seed })}
              whileTap={{ scale: 0.88 }}
              animate={{ scale: on ? 1.06 : 1 }}
              transition={springPop}
              className={cn("relative grid place-items-center rounded-[20px] p-1.5", on ? "bg-peach/20 ring-2 ring-peach" : "bg-peach/5 ring-1 ring-peach/15")}
            >
              <Face choice={{ seed, color: current.color }} size={58} className="ring-0" />
              {on && (
                <span className="absolute -top-1 -right-1 grid size-5 place-items-center rounded-full bg-peach text-crimson">
                  <Check aria-hidden className="size-3.5" strokeWidth={3} />
                </span>
              )}
            </motion.button>
          );
        })}
      </div>

      <div className="mt-3 flex items-center justify-between gap-1.5 px-2 py-1.5" role="radiogroup" aria-label="Colour">
        {(Object.keys(AVATAR_COLORS) as AvatarColor[]).map((c) => (
          <motion.button
            key={c}
            type="button"
            role="radio"
            aria-checked={current.color === c}
            aria-label={c}
            onClick={() => set({ color: c })}
            whileTap={{ scale: 0.8 }}
            animate={{ scale: current.color === c ? 1.15 : 1 }}
            transition={springPop}
            className={cn("size-8 shrink-0 rounded-full ring-offset-2 ring-offset-wine", current.color === c ? "ring-2 ring-peach" : "ring-1 ring-peach/20")}
            style={{ background: colorHex(c) }}
          />
        ))}
      </div>
    </div>
  );
}
