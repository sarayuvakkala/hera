"use client";

import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useInView } from "motion/react";
import { AudioLines, BellRing, Lock, MapPin, Mic } from "lucide-react";
import { exitFast, springPop, springSoft } from "@/lib/motion";
import { VividBackdrop } from "@/components/brand/VividBackdrop";

const STEPS = [
  {
    title: "Say your wake phrase",
    quote: "“Chalo Meera”",
    body: "Only your voice starts a ride. Point the camera at the auto's number plate, or say or type it. Hera reads it back to you before you go.",
  },
  {
    title: "Agree the fare before you move",
    quote: "Meter fare about ₹126. OK?",
    body: "Hera says the meter fare to each of you, in your own language. When you both say yes, it's locked and on screen.",
  },
  {
    title: "Just talk",
    quote: "“Main road se chaliye.”",
    body: "You speak Hindi, he hears Kannada. He answers, you hear Hindi. Every translated line plays after a soft chime and is labelled as an AI voice.",
  },
  {
    title: "Say your safe phrase",
    quote: "“Amma, main dus minute mein pahunch jaungi.”",
    body: "It sounds like an ordinary call home. Your screen doesn't change. Your family gets your live location and the auto number, and a 112 message follows in 20 seconds unless you cancel.",
  },
] as const;

/** One step of the story. Reports when it's the step in the middle of the screen. */
function Step({ index, active, onActive }: { index: number; active: boolean; onActive: (i: number) => void }) {
  const ref = useRef<HTMLLIElement>(null);
  const inView = useInView(ref, { margin: "-45% 0px -45% 0px" });
  useEffect(() => {
    if (inView) onActive(index);
  }, [inView, index, onActive]);
  const step = STEPS[index];
  if (!step) return null;

  return (
    <li ref={ref} className="flex min-h-[46vh] items-center lg:min-h-[62vh]">
      <motion.div animate={{ opacity: active ? 1 : 0.45, x: active ? 0 : -8 }} transition={springSoft}>
        <p className="inline-block rounded-full bg-peach px-3 py-1 font-display text-[0.95rem] font-bold text-crimson">Step {index + 1}</p>
        <h3 className="mt-2 font-display text-[clamp(1.8rem,3.4vw,2.8rem)] leading-[1.05] font-extrabold text-cream">{step.title}</h3>
        <p lang="hi" className="mt-4 text-[1.35rem] font-semibold text-peach">
          {step.quote}
        </p>
        <p className="mt-3 max-w-[46ch] text-[1.1rem] leading-relaxed text-peach/90">{step.body}</p>
      </motion.div>
    </li>
  );
}

/** A small, simplified phone that shows what the screen looks like at each step. */
function MiniPhone({ step }: { step: number }) {
  return (
    <div className="relative mx-auto w-[300px] rounded-[40px] border-[9px] border-[#14040a] bg-wine-2 p-5 shadow-[0_50px_100px_-30px_rgba(0,0,0,0.85),0_0_80px_-20px_rgba(255,100,100,0.6)]">
      <div className="mx-auto mb-5 h-1.5 w-16 rounded-full bg-wine-3" aria-hidden />
      <div className="relative h-[380px]">
        <AnimatePresence mode="wait">
          <motion.div
            key={Math.min(step, 2)}
            initial={{ opacity: 0, y: 24, scale: 0.94 }}
            animate={{ opacity: 1, y: 0, scale: 1, transition: springSoft }}
            exit={{ opacity: 0, y: -16, transition: exitFast }}
            className="absolute inset-0 flex flex-col"
          >
            {step === 0 && (
              <div className="flex flex-1 flex-col items-center justify-center gap-5 text-center">
                <div className="relative grid size-32 place-items-center">
                  <span className="absolute inset-0 animate-ripple rounded-full border-2 border-coral/70" aria-hidden />
                  <span className="absolute inset-0 animate-ripple rounded-full border-2 border-coral/70 [animation-delay:0.8s]" aria-hidden />
                  <span className="grid size-24 place-items-center rounded-full bg-coral text-wine shadow-[0_0_50px_-6px_var(--color-coral)]">
                    <Mic aria-hidden className="size-10" />
                  </span>
                </div>
                <p className="font-display text-xl font-bold text-cream">Listening</p>
                <p className="rounded-full bg-wine-3 px-4 py-2 text-[0.95rem] text-peach">KA 05 AB 1234 · trip shared</p>
              </div>
            )}
            {step === 1 && (
              <div className="flex flex-1 flex-col justify-center gap-3">
                <div className="rounded-[24px] bg-[#0f2f2b] p-5 ring-1 ring-teal/60">
                  <p className="text-[0.8rem] font-bold tracking-wide text-[#bdeee8] uppercase">Fare locked</p>
                  <div className="mt-1 flex items-center justify-between">
                    <p className="font-display text-[3rem] leading-none font-extrabold text-cream">₹126</p>
                    <motion.span
                      initial={{ scale: 2, rotate: -30, opacity: 0 }}
                      animate={{ scale: 1, rotate: -8, opacity: 1 }}
                      transition={{ ...springPop, delay: 0.25 }}
                      className="grid size-14 place-items-center rounded-full bg-teal text-wine"
                    >
                      <Lock aria-hidden className="size-6" />
                    </motion.span>
                  </div>
                </div>
                <p lang="kn" className="rounded-[20px] bg-wine-3 p-4 text-[1rem] text-peach">
                  ಮೀಟರ್ ದರ ₹126
                </p>
              </div>
            )}
            {step >= 2 && (
              <div className="flex flex-1 flex-col justify-end gap-3">
                <div className="self-end rounded-[20px] rounded-br-[6px] bg-coral/25 p-3.5 ring-1 ring-coral/50">
                  <p lang="hi" className="font-semibold text-cream">मेन रोड से चलिए</p>
                  <p lang="kn" className="mt-1 text-[0.9rem] text-peach">ಮೇನ್ ರೋಡ್‌ನಲ್ಲಿ ಹೋಗಿ</p>
                  <p className="mt-1.5 flex items-center gap-1 text-[0.72rem] font-bold text-cream/60">
                    <AudioLines aria-hidden className="size-3" /> Translated · AI voice
                  </p>
                </div>
                <div className="self-start rounded-[20px] rounded-bl-[6px] bg-wine-3 p-3.5 ring-1 ring-wine-3">
                  <p lang="kn" className="font-semibold text-cream">ಸರಿ, ಹೋಗ್ತೀನಿ</p>
                  <p lang="hi" className="mt-1 text-[0.9rem] text-peach">ठीक है, चलता हूँ</p>
                </div>
              </div>
            )}
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Step 4: the family's phone lights up. Her screen above stays exactly as it was. */}
      <AnimatePresence>
        {step === 3 && (
          <motion.div
            key="family"
            initial={{ opacity: 0, x: 60, y: -10, rotate: 6, scale: 0.9 }}
            animate={{ opacity: 1, x: 0, y: 0, rotate: 3, scale: 1, transition: springPop }}
            exit={{ opacity: 0, x: 40, transition: exitFast }}
            className="absolute -top-6 -right-10 w-[230px] rounded-[20px] bg-cream p-4 text-wine shadow-[0_30px_60px_-20px_rgba(0,0,0,0.7)] sm:-right-28"
          >
            <p className="text-[0.7rem] font-bold tracking-wide uppercase opacity-60">Mom&apos;s phone</p>
            <p className="mt-1 flex items-center gap-1.5 font-bold">
              <BellRing aria-hidden className="size-4 text-crimson" /> Hera alert
            </p>
            <p className="mt-1 text-[0.9rem] leading-snug">She may need help. Auto KA 05 AB 1234, near Indiranagar.</p>
            <p className="mt-2 flex items-center gap-1 text-[0.8rem] font-bold text-[#1e8c80]">
              <MapPin aria-hidden className="size-3.5" /> Live location
            </p>
          </motion.div>
        )}
      </AnimatePresence>
      {step === 3 && <p className="absolute -bottom-9 inset-x-0 text-center text-[0.9rem] text-peach">Her screen: unchanged.</p>}
    </div>
  );
}

export function HowItWorks() {
  const [active, setActive] = useState(0);

  return (
    <section id="how" aria-labelledby="how-title" className="relative isolate overflow-x-clip px-5 py-24 sm:px-8 lg:py-32">
      {/* The colour field stays pinned to the viewport while the steps scroll past. */}
      <div aria-hidden className="absolute inset-0 -z-10">
        <div className="sticky top-0 h-screen overflow-hidden">
          <VividBackdrop />
        </div>
      </div>
      <div className="relative mx-auto max-w-6xl">
        <h2 id="how-title" className="max-w-[18ch] font-display text-[clamp(2.4rem,5vw,4.2rem)] leading-[1] font-extrabold text-cream">
          A whole ride, by voice.
        </h2>
        <div className="mt-10 grid gap-10 lg:grid-cols-[1fr_1fr] lg:gap-20">
          <ol className="order-2 lg:order-1">
            {STEPS.map((_, i) => (
              <Step key={i} index={i} active={active === i} onActive={setActive} />
            ))}
          </ol>
          <div className="order-1 lg:order-2">
            <div className="sticky top-24 py-6 lg:top-[calc(50vh-240px)]">
              <MiniPhone step={active} />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
