"use client";

import Image from "next/image";
import { motion } from "motion/react";
import { VividBackdrop } from "@/components/brand/VividBackdrop";
import { Float } from "@/components/landing/bits";
import { PHOTOS } from "@/lib/photos";
import { springPop } from "@/lib/motion";

/**
 * What surrounds the phone on tablets and laptops: the vivid crimson field, two tilted photo
 * cards and a few phrases drifting by, so the phone sits in a scene rather than on a flat wall.
 * Decorative only (aria-hidden); hidden on phones, where the app fills the screen.
 */
export function PhoneStage() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 hidden md:block">
      <VividBackdrop />

      {/* Huge outlined wordmark, cropped by the edges. */}
      <p
        className="absolute -bottom-[0.18em] left-1/2 -translate-x-1/2 font-display text-[34vw] leading-none font-extrabold tracking-tight whitespace-nowrap text-transparent select-none"
        style={{ WebkitTextStroke: "2px rgba(254, 229, 202, 0.14)" }}
      >
        Hera
      </p>

      <div className="absolute inset-0 hidden xl:block">
        <motion.div
          initial={{ opacity: 0, x: -80, rotate: -14 }}
          animate={{ opacity: 1, x: 0, rotate: -7 }}
          transition={{ ...springPop, delay: 0.2 }}
          className="absolute top-[14%] left-[calc(50%-560px)]"
        >
          <Float distance={12}>
            <div className="w-[230px] rounded-[28px] bg-peach p-2.5 shadow-[0_40px_80px_-30px_rgba(31,7,16,0.8)]">
              <div className="relative aspect-[4/5] overflow-hidden rounded-[20px]">
                <Image src={PHOTOS.womenInAuto.src} alt="" fill sizes="230px" className="object-cover" placeholder="blur" />
              </div>
              <p lang="hi" className="px-2 pt-2.5 pb-1 font-display text-[1.05rem] font-bold text-crimson">
                इंदिरानगर मेट्रो जाना है
              </p>
            </div>
          </Float>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, x: 80, rotate: 14 }}
          animate={{ opacity: 1, x: 0, rotate: 6 }}
          transition={{ ...springPop, delay: 0.35 }}
          className="absolute top-[34%] right-[calc(50%-580px)]"
        >
          <Float distance={10} delay={1.2}>
            <div className="w-[240px] rounded-[28px] bg-peach p-2.5 shadow-[0_40px_80px_-30px_rgba(31,7,16,0.8)]">
              <div className="relative aspect-[4/3] overflow-hidden rounded-[20px]">
                <Image src={PHOTOS.autoDriver.src} alt="" fill sizes="240px" className="object-cover" placeholder="blur" />
              </div>
              <p lang="kn" className="px-2 pt-2.5 pb-1 font-display text-[1.05rem] font-bold text-crimson">
                ಸರಿ, ಹೋಗ್ತೀನಿ
              </p>
            </div>
          </Float>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 40 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ ...springPop, delay: 0.5 }}
          className="absolute bottom-[12%] left-[calc(50%-470px)]"
        >
          <Float distance={8} delay={0.6}>
            <span className="flex items-center gap-2 rounded-full bg-teal px-4 py-2.5 font-display text-[1rem] font-bold text-wine shadow-[0_20px_40px_-20px_rgba(31,7,16,0.8)]">
              Fare locked ₹126
            </span>
          </Float>
        </motion.div>
      </div>
    </div>
  );
}
