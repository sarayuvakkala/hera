"use client";

import Image from "next/image";
import Link from "next/link";
import { useRef, useState } from "react";
import { motion, useMotionValueEvent, useScroll, useTransform } from "motion/react";
import { ArrowRight, AudioLines, EarOff, Eye, Lock, PhoneOff, ShieldCheck, Smartphone, Users } from "lucide-react";
import { Logo } from "@/components/brand/Logo";
import { PHOTOS } from "@/lib/photos";
import { cn } from "@/lib/cn";
import { springPop, springSoft } from "@/lib/motion";
import { CountUp, Float, Reveal } from "./bits";
import { HowItWorks } from "./HowItWorks";

const NAV = [
  { href: "#how", label: "How it works" },
  { href: "#promises", label: "Safety" },
  { href: "#drivers", label: "For drivers" },
];

function Header() {
  const { scrollY } = useScroll();
  const [solid, setSolid] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setSolid(y > 40));

  return (
    <header
      className={cn(
        "fixed inset-x-0 top-0 z-50 transition-[background-color,box-shadow,backdrop-filter] duration-300",
        solid ? "bg-wine/85 shadow-[0_10px_30px_-20px_rgba(0,0,0,0.8)] backdrop-blur-md" : "bg-transparent",
      )}
    >
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-4 sm:px-8">
        <Link href="/" aria-label="Hera, home" className="rounded-control">
          <Logo size={38} />
        </Link>
        <nav aria-label="Sections" className="hidden items-center gap-8 md:flex">
          {NAV.map((n) => (
            <a key={n.href} href={n.href} className="font-bold text-cream/80 transition-colors hover:text-cream">
              {n.label}
            </a>
          ))}
        </nav>
        <motion.div whileHover={{ scale: 1.04 }} whileTap={{ scale: 0.94 }} transition={springPop}>
          <Link href="/app" className="flex items-center gap-2 rounded-full bg-rose px-5 py-2.5 font-extrabold text-wine">
            Try the demo <ArrowRight aria-hidden className="size-4" />
          </Link>
        </motion.div>
      </div>
    </header>
  );
}

function Hero() {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end start"] });
  const photoY = useTransform(scrollYProgress, [0, 1], [0, 90]);
  const cardsY = useTransform(scrollYProgress, [0, 1], [0, -60]);

  const words = ["Ride", "alone.", "Never", "unheard."];

  return (
    <section ref={ref} className="relative overflow-hidden bg-wine px-5 pt-32 pb-20 sm:px-8 lg:pt-40 lg:pb-28">
      {/* A rose glow behind the photo, the only "light source" on the page. */}
      <div aria-hidden className="pointer-events-none absolute top-24 right-[-10%] size-[620px] rounded-full bg-rose/25 blur-[120px]" />
      <div className="relative mx-auto grid max-w-6xl items-center gap-14 lg:grid-cols-[1.1fr_0.9fr]">
        <div>
          <h1 className="font-display text-[clamp(3.2rem,8vw,6.6rem)] leading-[0.92] font-extrabold tracking-tight text-cream">
            {words.map((w, i) => (
              <motion.span
                key={w}
                className={cn("mr-[0.22em] inline-block", i >= 2 && "text-rose")}
                initial={{ opacity: 0, y: 60, rotate: 4 }}
                animate={{ opacity: 1, y: 0, rotate: 0 }}
                transition={{ ...springPop, delay: 0.08 * i }}
              >
                {w}
                {i === 1 && <br />}
              </motion.span>
            ))}
          </h1>
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ ...springSoft, delay: 0.4 }}
            className="mt-7 max-w-[44ch] text-[1.2rem] leading-relaxed text-cream/80"
          >
            Hera is a voice companion for women taking autos in a city whose language they don&apos;t speak. You speak Hindi, the driver hears Kannada,
            the fare is agreed before you move, and one everyday sentence quietly tells your family you need help.
          </motion.p>
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ ...springSoft, delay: 0.55 }}
            className="mt-9 flex flex-wrap items-center gap-3"
          >
            <motion.div whileHover={{ scale: 1.04 }} whileTap={{ scale: 0.94 }} transition={springPop}>
              <Link href="/app" className="flex items-center gap-2 rounded-full bg-rose px-7 py-4 text-[1.1rem] font-extrabold text-wine shadow-[0_18px_50px_-15px_var(--color-rose)]">
                Try the demo ride <ArrowRight aria-hidden className="size-5" />
              </Link>
            </motion.div>
            <a href="#how" className="press rounded-full px-6 py-4 text-[1.05rem] font-bold text-cream ring-2 ring-petal-2/40 hover:ring-petal-2">
              See how it works
            </a>
          </motion.div>
          <p className="mt-6 text-[0.95rem] text-cream/60">
            <span lang="hi">हिंदी</span> · English · <span lang="kn">ಕನ್ನಡ</span> &nbsp;·&nbsp; Runs in the browser, nothing to install
          </p>
        </div>

        <div className="relative mx-auto w-full max-w-[440px]">
          <motion.div style={{ y: photoY }} className="relative">
            <motion.div
              initial={{ opacity: 0, scale: 0.92, y: 40 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              transition={{ ...springSoft, delay: 0.15 }}
              className="relative aspect-[3/4] overflow-hidden rounded-t-[999px] rounded-b-[40px] ring-1 ring-petal-2/20"
            >
              <Image src={PHOTOS.heroRider.src} alt={PHOTOS.heroRider.alt} fill priority placeholder="blur" sizes="(min-width: 1024px) 440px, 90vw" className="object-cover" />
              <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-wine/60 via-transparent to-transparent" />
            </motion.div>
          </motion.div>

          <motion.div style={{ y: cardsY }} className="pointer-events-none absolute inset-0">
            <motion.div initial={{ opacity: 0, x: -40 }} animate={{ opacity: 1, x: 0 }} transition={{ ...springPop, delay: 0.7 }} className="absolute top-[14%] -left-4 sm:-left-16">
              <Float distance={8}>
                <div className="rounded-[22px] rounded-bl-[6px] bg-cream p-4 text-wine shadow-[0_24px_50px_-20px_rgba(0,0,0,0.7)]">
                  <p className="text-[0.75rem] font-bold text-berry uppercase">You</p>
                  <p lang="hi" className="text-[1.1rem] font-semibold">इंदिरानगर मेट्रो जाना है</p>
                  <p lang="kn" className="mt-1 text-[0.95rem] text-berry">ಇಂದಿರಾನಗರ ಮೆಟ್ರೋಗೆ ಹೋಗಬೇಕು</p>
                  <p className="mt-1.5 flex items-center gap-1 text-[0.72rem] font-bold text-wine/55">
                    <AudioLines aria-hidden className="size-3" /> Translated · AI voice
                  </p>
                </div>
              </Float>
            </motion.div>
            <motion.div initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} transition={{ ...springPop, delay: 0.95 }} className="absolute top-[52%] -right-3 sm:-right-12">
              <Float distance={10} delay={0.8}>
                <div className="flex items-center gap-3 rounded-[22px] bg-[#1d3a2f] px-4 py-3 text-cream shadow-[0_24px_50px_-20px_rgba(0,0,0,0.7)] ring-1 ring-[#2fbf8a]/50">
                  <span className="grid size-10 place-items-center rounded-full bg-[#2fbf8a] text-wine">
                    <Lock aria-hidden className="size-5" />
                  </span>
                  <div>
                    <p className="text-[0.72rem] font-bold tracking-wide text-[#bfe9d6] uppercase">Fare locked</p>
                    <p className="font-display text-[1.6rem] leading-none font-extrabold">₹126</p>
                  </div>
                </div>
              </Float>
            </motion.div>
            <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ ...springPop, delay: 1.2 }} className="absolute bottom-[6%] left-[8%]">
              <Float distance={6} delay={1.6}>
                <div className="flex items-center gap-2 rounded-full bg-wine-2/95 px-4 py-2.5 text-[0.95rem] font-bold text-cream ring-1 ring-petal-2/20 backdrop-blur">
                  <Users aria-hidden className="size-4 text-rose" /> Trip shared with Mom
                </div>
              </Float>
            </motion.div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}

const PHRASES: Array<[string, string]> = [
  ["इंदिरानगर मेट्रो जाना है", "hi"],
  ["ಇಂದಿರಾನಗರ ಮೆಟ್ರೋಗೆ ಹೋಗಬೇಕು", "kn"],
  ["Meter fare, please", "en"],
  ["मेन रोड से चलिए", "hi"],
  ["ಸರಿ, ಹೋಗ್ತೀನಿ", "kn"],
  ["Stop here", "en"],
  ["कितना हुआ?", "hi"],
  ["ಎಷ್ಟು ಆಯ್ತು?", "kn"],
];

function Marquee() {
  const row = [...PHRASES, ...PHRASES];
  return (
    <section aria-label="Phrases Hera translates" className="overflow-hidden bg-rose py-6 text-wine">
      <div className="flex w-max animate-marquee gap-10 whitespace-nowrap motion-reduce:animate-none">
        {row.map(([text, lang], i) => (
          <span key={i} lang={lang} className="flex items-center gap-10 font-display text-[clamp(1.4rem,2.6vw,2.2rem)] font-extrabold" aria-hidden={i >= PHRASES.length}>
            {text}
            <span className="size-2.5 rounded-full bg-wine/40" aria-hidden />
          </span>
        ))}
      </div>
    </section>
  );
}

const FACTS = [
  {
    value: 40,
    suffix: "%",
    text: "of women in Indian cities say they feel unsafe, most of all on public transport and at night. Only about 1 in 3 report harassment.",
    source: "NARI 2025, via Free Press Journal",
    href: "https://www.freepressjournal.in/amp/india/nari-2025-report-40-women-feel-unsafe-in-cities-only-one-in-3-report-harassment",
  },
  {
    value: 45,
    prefix: "~",
    suffix: "%",
    text: "of people in Bengaluru have Kannada as their mother tongue. Everyone else is a guest in the driver's language.",
    source: "Census 2011, via Deccan Herald",
    href: "https://www.deccanherald.com/opinion/the-world-s-here-in-bengaluru-1031000.html",
  },
  {
    value: 1,
    prefix: "<",
    suffix: "%",
    text: "of public service vehicles have the GPS tracker and panic button the law requires.",
    source: "Supreme Court hearing, via ThePrint",
    href: "https://theprint.in/judiciary/less-than-1-public-vehicles-have-trackers-panic-buttons-sc-says-no-fitness-certificate-without-them/2930433/",
  },
];

function Problem() {
  return (
    <section aria-labelledby="problem-title" className="bg-petal px-5 py-24 text-wine sm:px-8 lg:py-32">
      <div className="mx-auto grid max-w-6xl gap-14 lg:grid-cols-[0.9fr_1.1fr] lg:gap-20">
        <Reveal>
          <div className="relative aspect-[4/5] overflow-hidden rounded-[40px] rounded-tl-[140px]">
            <Image src={PHOTOS.womenInAuto.src} alt={PHOTOS.womenInAuto.alt} fill placeholder="blur" sizes="(min-width: 1024px) 480px, 92vw" className="object-cover" />
          </div>
        </Reveal>
        <div>
          <Reveal>
            <h2 id="problem-title" className="font-display text-[clamp(2.2rem,4.4vw,3.8rem)] leading-[1.02] font-extrabold">
              In a new city, two things go quiet: your voice, and your way to ask for help.
            </h2>
          </Reveal>
          <Reveal delay={0.1}>
            <p className="mt-6 max-w-[52ch] text-[1.15rem] leading-relaxed text-wine/80">
              You can&apos;t confirm the route, question a detour or settle a fare without it turning into an argument. And today&apos;s SOS apps want you
              to unlock your phone and tap through menus, in front of the driver.
            </p>
          </Reveal>
          <dl className="mt-12 grid gap-8">
            {FACTS.map((f, i) => (
              <Reveal key={f.source} delay={0.08 * i}>
                <div className="grid grid-cols-[7.5rem_1fr] items-start gap-5 border-t-2 border-wine/15 pt-6 sm:grid-cols-[9rem_1fr]">
                  <dt className="font-display text-[clamp(2.6rem,5vw,3.6rem)] leading-none font-extrabold text-rose-deep">
                    <CountUp to={f.value} prefix={f.prefix} suffix={f.suffix} />
                  </dt>
                  <dd>
                    <p className="text-[1.08rem] leading-snug">{f.text}</p>
                    <a href={f.href} target="_blank" rel="noreferrer" className="mt-1.5 inline-block text-[0.85rem] font-bold text-berry underline decoration-berry/30 underline-offset-4 hover:decoration-berry">
                      {f.source}
                    </a>
                  </dd>
                </div>
              </Reveal>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}

const PROMISES = [
  { icon: Eye, title: "Nothing on screen changes during an alert", body: "No colour, no sound, no pop-up. The driver sees a translator." },
  { icon: EarOff, title: "The driver's voice is never stored", body: "It's used for one sentence and then dropped." },
  { icon: Smartphone, title: "Your voiceprint stays on your phone", body: "Kept in the browser on your device, sent only with each request." },
  { icon: AudioLines, title: "Every AI voice is labelled", body: "A soft chime and a “Translated · AI voice” tag on every line." },
  { icon: PhoneOff, title: "112 is simulated in this demo", body: "Hera never places a real emergency call. Family alerts go by Telegram." },
];

function Promises() {
  return (
    <section id="promises" aria-labelledby="promises-title" className="bg-cream px-5 py-24 text-wine sm:px-8 lg:py-32">
      <div className="mx-auto grid max-w-6xl gap-14 lg:grid-cols-[1.15fr_0.85fr] lg:gap-20">
        <div>
          <Reveal>
            <p className="flex items-center gap-2 font-bold text-rose-deep">
              <ShieldCheck aria-hidden className="size-5" /> Built-in promises
            </p>
            <h2 id="promises-title" className="mt-3 font-display text-[clamp(2.2rem,4.4vw,3.8rem)] leading-[1.02] font-extrabold">
              Safe for her. Honest with everyone.
            </h2>
          </Reveal>
          <ul className="mt-10 grid gap-3">
            {PROMISES.map(({ icon: Icon, title, body }, i) => (
              <Reveal key={title} delay={0.06 * i} y={24}>
                <li className="group flex gap-4 rounded-[24px] bg-petal p-5 transition-colors hover:bg-petal-2">
                  <motion.span whileHover={{ rotate: -10, scale: 1.1 }} transition={springPop} className="grid size-12 shrink-0 place-items-center rounded-full bg-wine text-petal-2">
                    <Icon aria-hidden className="size-6" strokeWidth={1.9} />
                  </motion.span>
                  <div>
                    <p className="text-[1.12rem] font-bold">{title}</p>
                    <p className="mt-0.5 text-wine/70">{body}</p>
                  </div>
                </li>
              </Reveal>
            ))}
          </ul>
        </div>
        <Reveal delay={0.15} className="lg:pt-16">
          <div className="relative aspect-[9/14] overflow-hidden rounded-[40px] rounded-br-[140px]">
            <Image src={PHOTOS.callHome.src} alt={PHOTOS.callHome.alt} fill placeholder="blur" sizes="(min-width: 1024px) 400px, 92vw" className="object-cover" />
          </div>
          <p className="mt-4 max-w-[34ch] text-[1rem] text-wine/70">
            The safe phrase is something you&apos;d say on any call home. That&apos;s the point.
          </p>
        </Reveal>
      </div>
    </section>
  );
}

function Drivers() {
  return (
    <section id="drivers" aria-labelledby="drivers-title" className="relative overflow-hidden bg-wine">
      <div className="relative min-h-[620px]">
        <Image src={PHOTOS.autoDriver.src} alt={PHOTOS.autoDriver.alt} fill placeholder="blur" sizes="100vw" className="object-cover" />
        <div aria-hidden className="absolute inset-0 bg-gradient-to-r from-wine via-wine/85 to-wine/10" />
        <div className="relative mx-auto flex min-h-[620px] max-w-6xl items-center px-5 py-24 sm:px-8">
          <Reveal className="max-w-[560px]">
            <h2 id="drivers-title" className="font-display text-[clamp(2.2rem,4.4vw,3.8rem)] leading-[1.02] font-extrabold text-cream">
              Fair for drivers, too.
            </h2>
            <ul className="mt-8 grid gap-4 text-[1.15rem] text-cream/85">
              {[
                "The fare is agreed out loud, in his language, before the meter runs.",
                "No guessing what the passenger wants. He hears every sentence in Kannada.",
                "A clear record of the ride if a complaint isn't true.",
              ].map((t) => (
                <li key={t} className="flex gap-3">
                  <span aria-hidden className="mt-2.5 size-2.5 shrink-0 rounded-full bg-rose" />
                  {t}
                </li>
              ))}
            </ul>
            <p className="mt-8 text-cream/60">He installs nothing and never touches her phone.</p>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

function FinalCta() {
  return (
    <section aria-labelledby="cta-title" className="bg-rose px-5 py-24 text-wine sm:px-8">
      <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-8 lg:flex-row lg:items-center">
        <Reveal>
          <h2 id="cta-title" className="font-display text-[clamp(2.4rem,5vw,4.4rem)] leading-[0.98] font-extrabold">
            Take a ride with Hera.
          </h2>
          <p className="mt-3 text-[1.15rem] text-wine/80">The demo ride needs no sign-up, no keys and no microphone.</p>
        </Reveal>
        <Reveal delay={0.1}>
          <motion.div whileHover={{ scale: 1.05, rotate: -1 }} whileTap={{ scale: 0.94 }} transition={springPop}>
            <Link href="/app" className="flex items-center gap-3 rounded-full bg-wine px-8 py-5 text-[1.2rem] font-extrabold text-cream shadow-[0_20px_50px_-20px_rgba(43,15,28,0.9)]">
              Start the demo ride <ArrowRight aria-hidden className="size-5" />
            </Link>
          </motion.div>
        </Reveal>
      </div>
    </section>
  );
}

function Footer() {
  const credits = Object.values(PHOTOS);
  return (
    <footer className="bg-wine px-5 py-14 text-cream/70 sm:px-8">
      <div className="mx-auto grid max-w-6xl gap-10 md:grid-cols-[1fr_1fr]">
        <div>
          <Logo size={40} />
          <p className="mt-4 max-w-[40ch]">
            Built by Sarayu and Deepak for <span className="text-cream">India Runs on Voice</span>, the Scaler × Wispr Flow hackathon, 2026.
          </p>
        </div>
        <div>
          <p className="font-bold text-cream">Photos from Pexels</p>
          <ul className="mt-2 grid gap-1 text-[0.95rem]">
            {credits.map((p) => (
              <li key={p.url}>
                <a href={p.url} target="_blank" rel="noreferrer" className="underline decoration-cream/25 underline-offset-4 hover:text-cream hover:decoration-cream">
                  {p.by}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </footer>
  );
}

export function Landing() {
  return (
    <>
      <Header />
      <main id="main">
        <Hero />
        <Marquee />
        <Problem />
        <HowItWorks />
        <Promises />
        <Drivers />
        <FinalCta />
      </main>
      <Footer />
    </>
  );
}
