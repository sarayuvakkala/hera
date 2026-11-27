"use client";

import { motion } from "motion/react";
import { CheckCircle2, Circle } from "lucide-react";
import { popItem, stagger } from "@/lib/motion";

const STEPS = [
  { title: "Your language", detail: "Hindi", done: true },
  { title: "Two family contacts", detail: "Mom, Priya", done: true },
  { title: "Read three sentences", detail: "About 20 seconds. Stays on this phone.", done: false },
  { title: "Wake phrase, three times", detail: "“Chalo Meera”", done: false },
  { title: "Safe phrase, three times", detail: "Sounds like everyday talk", done: false },
];

/** Setup on mock data. The recording flow arrives in Block 3. */
export default function SetupPage() {
  return (
    <motion.div className="px-5 pt-7 pb-10" initial="hidden" animate="show" variants={{ show: { transition: stagger(0.07) } }}>
      <motion.h1 variants={popItem} className="text-[2rem] font-extrabold">
        Set up once
      </motion.h1>
      <motion.p variants={popItem} className="mt-1 text-paper-2">
        Two minutes. After this, your voice is the only thing Hera needs.
      </motion.p>
      <motion.ol className="mt-7 flex flex-col gap-3">
        {STEPS.map((step) => (
          <motion.li key={step.title} variants={popItem} className="flex items-start gap-3 rounded-control bg-ink-3 p-4 ring-1 ring-line">
            {step.done ? <CheckCircle2 aria-hidden className="mt-0.5 size-6 text-leaf" /> : <Circle aria-hidden className="mt-0.5 size-6 text-faint" />}
            <div>
              <p className="font-bold">{step.title}</p>
              <p className="text-[0.92rem] text-mute">{step.detail}</p>
            </div>
          </motion.li>
        ))}
      </motion.ol>
    </motion.div>
  );
}
