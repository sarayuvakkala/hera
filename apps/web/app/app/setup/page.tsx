"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, ArrowRight, Check, CheckCircle2, Loader2, ShieldCheck, Volume2 } from "lucide-react";
import { api } from "@/lib/api";
import type { PassengerLang } from "@/lib/contract";
import { EXAMPLE_SAFE, EXAMPLE_WAKE, useProfile, type Profile } from "@/lib/profile";
import { DEFAULT_DRIVER_VOICE, DRIVER_VOICES, PREVIEW_LINE } from "@/lib/voices";
import { base64WavToBlob, previewVoice } from "@/lib/audio/preview";
import { ClipRecorder } from "@/components/setup/ClipRecorder";
import { cn } from "@/lib/cn";
import { easeInExpo, popItem, springGlide, springPop, springSoft, stagger } from "@/lib/motion";

const READING: Record<PassengerLang, string[]> = {
  "hi-IN": [
    "बेंगलुरु में ऑटो से सफ़र करना मुझे अच्छा लगता है।",
    "कृपया मेन रोड से चलिए, मुझे मेट्रो स्टेशन जाना है।",
    "आज ऑफ़िस में देर हो गई, इसलिए मैं अभी घर जा रही हूँ।",
  ],
  "en-IN": [
    "I like taking an auto across Bengaluru in the evening.",
    "Please go by the main road, I need to reach the metro station.",
    "I got late at the office today, so I am heading home now.",
  ],
};

const STEPS = ["Language", "Contacts", "Driver's voice", "Your voice", "Wake phrase", "Safe phrase", "Save"] as const;

function words(text: string) {
  return text.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, "").split(/\s+/).filter(Boolean);
}

/** Same checks the server does (PRD step 1), so she hears about problems before uploading. */
function phraseProblem(wake: string, safe: string): string | null {
  if (words(wake).length < 2) return "Make the wake phrase at least two words, like “Chalo Meera”.";
  if (words(safe).length < 3) return "Make the safe phrase at least three words, so it can't be said by accident.";
  const a = new Set(words(wake));
  const overlap = words(safe).filter((w) => a.has(w)).length / Math.max(1, a.size);
  if (overlap > 0.6) return "The two phrases are too alike. Pick a safe phrase that sounds different.";
  return null;
}

export default function SetupPage() {
  const { loaded } = useProfile();
  // Wait for IndexedDB so the form starts from what's already saved.
  if (!loaded) return <div className="grid flex-1 place-items-center"><Loader2 aria-label="Loading" className="size-8 animate-spin text-peach/60" /></div>;
  return <SetupWizard />;
}

function SetupWizard() {
  const router = useRouter();
  const { profile, save } = useProfile();
  const [step, setStep] = useState(0);
  const [dir, setDir] = useState(1);
  const [language, setLanguage] = useState<PassengerLang>(profile?.language ?? "hi-IN");
  const [contacts, setContacts] = useState<string[]>(profile?.contacts.map((c) => c.label) ?? ["", ""]);
  const [voice, setVoice] = useState(profile?.neutralVoice ?? DEFAULT_DRIVER_VOICE);
  const [previewNote, setPreviewNote] = useState<string | null>(null);
  const [consent, setConsent] = useState(profile?.consent ?? false);
  const [reading, setReading] = useState<string[]>([]);
  const [wake, setWake] = useState<string[]>([]);
  const [safe, setSafe] = useState<string[]>([]);
  const [wakeText, setWakeText] = useState(profile?.wakeText ?? EXAMPLE_WAKE);
  const [safeText, setSafeText] = useState(profile?.safeText ?? EXAMPLE_SAFE);
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  const problem = phraseProblem(wakeText, safeText);
  const canNext = [
    true,
    contacts.filter((c) => c.trim()).length >= 1,
    !!voice,
    consent && reading.length >= 3,
    wake.length >= 3 && !!wakeText.trim(),
    safe.length >= 3 && !!safeText.trim() && !problem,
    true,
  ][step];

  const go = (delta: number) => {
    setDir(delta);
    setStep((s) => Math.min(STEPS.length - 1, Math.max(0, s + delta)));
  };

  const finish = async () => {
    setSaving(true);
    let voiceprint: string | null = null;
    let voiceId: string | null = null;
    let cloning: Profile["cloning"] = "unavailable";
    let finalWake = wakeText.trim();
    let finalSafe = safeText.trim();
    let verified = false;

    const enrollForm = new FormData();
    reading.forEach((b64, i) => enrollForm.append("clips", base64WavToBlob(b64), `reading_${i + 1}.wav`));
    enrollForm.append("consent", String(consent));
    const enrolled = await api.enroll(enrollForm);
    if (enrolled.ok) {
      voiceprint = enrolled.data.voiceprint;
      voiceId = enrolled.data.voice_id;
      cloning = enrolled.data.cloning;
    }

    const phraseForm = new FormData();
    wake.forEach((b64, i) => phraseForm.append("wake", base64WavToBlob(b64), `wake_${i + 1}.wav`));
    safe.forEach((b64, i) => phraseForm.append("safe", base64WavToBlob(b64), `safe_${i + 1}.wav`));
    if (voiceprint) phraseForm.append("voiceprint", voiceprint);
    const phrases = await api.phrases(phraseForm);
    if (phrases.ok && !phrases.data.accepted) {
      setSaving(false);
      setResult(
        phrases.data.reason === "too_similar"
          ? "Hera heard two phrases that sound too alike. Record a different safe phrase."
          : phrases.data.reason === "too_short"
            ? "One phrase was too short. Use at least three words."
            : "The three takes didn't match. Say the phrase the same way each time.",
      );
      setDir(-1);
      setStep(phrases.data.reason === "too_similar" ? 5 : 4);
      return;
    }
    if (phrases.ok) {
      finalWake = phrases.data.wake_text ?? finalWake;
      finalSafe = phrases.data.safe_text ?? finalSafe;
      verified = enrolled.ok;
    }

    await save({
      language,
      contacts: contacts.map((label) => ({ label: label.trim() })).filter((c) => c.label),
      neutralVoice: voice,
      consent,
      voiceprint,
      voiceId,
      cloning,
      wakeText: finalWake,
      safeText: finalSafe,
      verified,
      updatedAt: Date.now(),
    });
    setSaving(false);
    setResult(
      verified
        ? "Saved on this phone. Hera knows your voice now."
        : "Saved on this phone. The server couldn't check your voice yet, so live rides will match your phrases by words only.",
    );
  };

  return (
    <div className="flex min-h-full flex-1 flex-col px-5 pt-4 pb-4">
      <div className="flex items-center gap-3">
        {step > 0 && !result && (
          <button type="button" onClick={() => go(-1)} className="press grid size-10 place-items-center rounded-full bg-peach/10 text-peach ring-1 ring-peach/25" aria-label="Back">
            <ArrowLeft aria-hidden className="size-5" />
          </button>
        )}
        <div className="flex-1">
          <p className="text-[0.82rem] font-bold text-peach/70">
            Step {step + 1} of {STEPS.length} · {STEPS[step]}
          </p>
          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-peach/15" aria-hidden>
            <motion.div className="h-full rounded-full bg-[linear-gradient(90deg,var(--color-coral),var(--color-mustard))]" animate={{ width: `${((step + 1) / STEPS.length) * 100}%` }} transition={springGlide} />
          </div>
        </div>
      </div>

      <div className="relative mt-4 min-h-0 flex-1">
        <AnimatePresence mode="wait" custom={dir} initial={false}>
          <motion.section
            key={step}
            custom={dir}
            variants={{
              enter: (d: number) => ({ x: d * 60, opacity: 0 }),
              center: { x: 0, opacity: 1, transition: springSoft },
              exit: (d: number) => ({ x: d * -60, opacity: 0, transition: { duration: 0.18, ease: easeInExpo } }),
            }}
            initial="enter"
            animate="center"
            exit="exit"
            aria-labelledby="step-title"
          >
            {step === 0 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Which language do you speak?</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">The driver will hear you in Kannada. You&apos;ll hear him in this language.</p>
                <div className="mt-4 grid gap-2.5">
                  {(
                    [
                      ["hi-IN", "हिंदी", "Hindi (Hinglish is fine)"],
                      ["en-IN", "English", "Indian English"],
                    ] as const
                  ).map(([code, big, small]) => (
                    <motion.button
                      key={code}
                      type="button"
                      onClick={() => setLanguage(code)}
                      whileTap={{ scale: 0.95 }}
                      transition={springPop}
                      aria-pressed={language === code}
                      className={cn("flex items-center justify-between rounded-[24px] p-4 text-left ring-1", language === code ? "bg-peach text-crimson ring-peach" : "bg-peach/10 text-peach ring-peach/20 backdrop-blur")}
                    >
                      <span>
                        <span lang={code.slice(0, 2)} className="block font-display text-[1.6rem] font-extrabold">
                          {big}
                        </span>
                        <span className="block text-[0.95rem] opacity-80">{small}</span>
                      </span>
                      {language === code && <CheckCircle2 aria-hidden className="size-7" />}
                    </motion.button>
                  ))}
                </div>
              </>
            )}

            {step === 1 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Who should know where you are?</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">They get your trip and any alert. Type or dictate names.</p>
                <div className="mt-4 grid gap-3">
                  {contacts.map((value, i) => (
                    <label key={i} className="block">
                      <span className="text-[0.85rem] font-bold text-peach/70">Contact {i + 1}</span>
                      <input
                        value={value}
                        onChange={(e) => setContacts(contacts.map((c, j) => (j === i ? e.target.value : c)))}
                        placeholder={i === 0 ? "Mom" : "Priya"}
                        autoComplete="off"
                        className="mt-1.5 w-full rounded-control bg-peach/10 px-4 py-3 text-[1.1rem] text-cream ring-1 ring-peach/25 placeholder:text-peach/40 focus:ring-2 focus:ring-coral focus:outline-none"
                      />
                    </label>
                  ))}
                </div>
                <p className="mt-3 text-[0.85rem] text-peach/60">Phone numbers and chat IDs are set on the server, never stored here.</p>
              </>
            )}

            {step === 2 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">How should the driver sound?</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">
                  Hera tries his own voice first. If that&apos;s slow or he says no, you hear this one.
                </p>
                <motion.ul className="mt-4 grid gap-2" initial="hidden" animate="show" variants={{ show: { transition: stagger(0.05) } }}>
                  {DRIVER_VOICES.map((v) => (
                    <motion.li key={v.id} variants={popItem} className={cn("flex items-center gap-3 rounded-[18px] p-2.5 ring-1 backdrop-blur", voice === v.id ? "bg-coral/20 ring-coral" : "bg-peach/10 ring-peach/20")}>
                      <button type="button" onClick={() => setVoice(v.id)} aria-pressed={voice === v.id} className="flex flex-1 items-center gap-3 text-left">
                        <span className={cn("grid size-6 place-items-center rounded-full ring-2", voice === v.id ? "bg-coral ring-coral" : "ring-peach/30")}>
                          {voice === v.id && <Check aria-hidden className="size-4 text-wine" strokeWidth={3} />}
                        </span>
                        <span>
                          <span className="block font-bold text-cream">{v.name}</span>
                          <span className="block text-[0.85rem] text-peach/60">{v.style}</span>
                        </span>
                      </button>
                      <motion.button
                        type="button"
                        whileTap={{ scale: 0.85 }}
                        transition={springPop}
                        onClick={async () => {
                          const how = await previewVoice(v.id, PREVIEW_LINE);
                          setPreviewNote(how === "sample" ? null : how === "device" ? "No Sarvam sample on the server yet, so this preview uses your phone's own Hindi voice." : "This browser can't play a preview.");
                        }}
                        className="flex items-center gap-1.5 rounded-full bg-peach/15 px-3 py-2 text-[0.82rem] font-bold text-peach"
                        aria-label={`Preview ${v.name}`}
                      >
                        <Volume2 aria-hidden className="size-4" /> Preview
                      </motion.button>
                    </motion.li>
                  ))}
                </motion.ul>
                {previewNote && <p className="mt-2 text-[0.82rem] leading-snug text-peach/60">{previewNote}</p>}
              </>
            )}

            {step === 3 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Read three sentences</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">About 20 seconds, so Hera knows it&apos;s you.</p>
                <label className="mt-3 flex items-start gap-3 rounded-[20px] bg-peach/10 p-3 ring-1 ring-peach/20 backdrop-blur">
                  <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 size-5 shrink-0 accent-[var(--color-coral)]" />
                  <span className="text-[0.85rem] leading-snug text-peach/80">
                    <span className="font-bold text-cream">I agree to voice copying for my rides.</span> My voiceprint stays on this phone. My voice copy only plays on this phone&apos;s speaker.
                  </span>
                </label>
                <div className={cn("mt-3 transition-opacity", !consent && "pointer-events-none opacity-40")} aria-disabled={!consent}>
                  <ClipRecorder takes={3} clips={reading} onChange={setReading} prompt={READING[language][Math.min(reading.length, 2)]} promptLang={language.slice(0, 2)} />
                </div>
              </>
            )}

            {step === 4 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Your wake phrase</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">Say it when you get in. Only your voice starts a ride.</p>
                <PhraseField label="Wake phrase" value={wakeText} onChange={setWakeText} />
                <div className="mt-3">
                  <ClipRecorder takes={3} clips={wake} onChange={setWake} prompt={`“${wakeText || EXAMPLE_WAKE}”`} promptLang="hi" />
                </div>
              </>
            )}

            {step === 5 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Your secret safe phrase</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">
                  Sounds like normal talk. Saying it quietly alerts your family; the screen never changes.
                </p>
                <PhraseField label="Safe phrase" value={safeText} onChange={setSafeText} />
                {problem && (
                  <p role="alert" className="mt-2 text-[0.85rem] text-mustard">
                    {problem}
                  </p>
                )}
                <div className="mt-3">
                  <ClipRecorder takes={3} clips={safe} onChange={setSafe} prompt={`“${safeText || EXAMPLE_SAFE}”`} promptLang="hi" />
                </div>
              </>
            )}

            {step === 6 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">{result ? "All set" : "Save to this phone"}</h1>
                <ul className="mt-4 grid gap-1.5 rounded-[22px] bg-peach/10 p-4 text-[1rem] text-cream ring-1 ring-peach/20">
                  <li>Language: {language === "hi-IN" ? "Hindi" : "English"}</li>
                  <li>Contacts: {contacts.filter((c) => c.trim()).join(", ") || "none"}</li>
                  <li>Driver&apos;s voice: {DRIVER_VOICES.find((v) => v.id === voice)?.name}</li>
                  <li>
                    Wake phrase: <span lang="hi">“{wakeText}”</span>
                  </li>
                  <li>Safe phrase: hidden</li>
                </ul>
                {result && (
                  <motion.p initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={springPop} role="status" className="mt-4 flex gap-2 rounded-[20px] bg-teal/15 p-4 font-bold text-teal ring-1 ring-teal/50">
                    <ShieldCheck aria-hidden className="size-6 shrink-0" /> {result}
                  </motion.p>
                )}
              </>
            )}
          </motion.section>
        </AnimatePresence>
      </div>

      <div className="mt-3 shrink-0">
        {step < STEPS.length - 1 ? (
          <motion.button
            type="button"
            onClick={() => go(1)}
            disabled={!canNext}
            whileTap={{ scale: 0.95 }}
            transition={springPop}
            className="flex w-full items-center justify-center gap-2 rounded-full bg-peach py-3.5 text-[1.1rem] font-extrabold text-crimson shadow-[0_14px_36px_-14px_rgba(254,229,202,0.5)] disabled:bg-peach/15 disabled:text-peach/40 disabled:shadow-none"
          >
            Next <ArrowRight aria-hidden className="size-5" />
          </motion.button>
        ) : result ? (
          <motion.button type="button" onClick={() => router.push("/app")} whileTap={{ scale: 0.95 }} transition={springPop} className="w-full rounded-full bg-peach py-3.5 text-[1.1rem] font-extrabold text-crimson">
            Done
          </motion.button>
        ) : (
          <motion.button
            type="button"
            onClick={finish}
            disabled={saving}
            whileTap={{ scale: 0.95 }}
            transition={springPop}
            className="flex w-full items-center justify-center gap-2 rounded-full bg-peach py-3.5 text-[1.1rem] font-extrabold text-crimson disabled:opacity-70"
          >
            {saving ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <ShieldCheck aria-hidden className="size-5" />}
            {saving ? "Checking your voice…" : "Save on this phone"}
          </motion.button>
        )}
      </div>
    </div>
  );
}

function PhraseField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="mt-3 block">
      <span className="text-[0.85rem] font-bold text-peach/70">{label} (type or dictate it)</span>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete="off"
        className="mt-1.5 w-full rounded-control bg-peach/10 px-4 py-3 text-[1.1rem] text-cream ring-1 ring-peach/25 focus:ring-2 focus:ring-coral focus:outline-none"
      />
    </label>
  );
}
