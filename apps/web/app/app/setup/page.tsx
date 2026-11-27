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
  if (!loaded) return <div className="grid min-h-full place-items-center"><Loader2 aria-label="Loading" className="size-8 animate-spin text-mute" /></div>;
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
    <div className="flex min-h-full flex-col px-5 pt-6 pb-8">
      <div className="flex items-center gap-3">
        {step > 0 && !result && (
          <button type="button" onClick={() => go(-1)} className="press grid size-11 place-items-center rounded-full bg-ink-3 ring-1 ring-line" aria-label="Back">
            <ArrowLeft aria-hidden className="size-5" />
          </button>
        )}
        <div className="flex-1">
          <p className="text-[0.85rem] font-bold text-mute">
            Step {step + 1} of {STEPS.length} · {STEPS[step]}
          </p>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-ink-3" aria-hidden>
            <motion.div className="h-full rounded-full bg-rose" animate={{ width: `${((step + 1) / STEPS.length) * 100}%` }} transition={springGlide} />
          </div>
        </div>
      </div>

      <div className="relative mt-6 flex-1">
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
                <h1 id="step-title" className="text-[2rem] font-extrabold">Which language do you speak?</h1>
                <p className="mt-1 text-paper-2">The driver will hear you in Kannada. You&apos;ll hear him in this language.</p>
                <div className="mt-6 grid gap-3">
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
                      className={cn("flex items-center justify-between rounded-surface p-5 text-left ring-1", language === code ? "bg-rose text-rose-ink ring-rose" : "bg-ink-3 ring-line")}
                    >
                      <span>
                        <span lang={code.slice(0, 2)} className="block font-display text-[1.8rem] font-extrabold">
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
                <h1 id="step-title" className="text-[2rem] font-extrabold">Who should know where you are?</h1>
                <p className="mt-1 text-paper-2">They get your trip and any alert on Telegram. Type or dictate their names.</p>
                <div className="mt-6 grid gap-4">
                  {contacts.map((value, i) => (
                    <label key={i} className="block">
                      <span className="text-[0.9rem] font-bold text-mute">Contact {i + 1}</span>
                      <input
                        value={value}
                        onChange={(e) => setContacts(contacts.map((c, j) => (j === i ? e.target.value : c)))}
                        placeholder={i === 0 ? "Mom" : "Priya"}
                        autoComplete="off"
                        className="mt-1.5 w-full rounded-control bg-ink-3 px-4 py-3.5 text-lead ring-1 ring-line placeholder:text-faint focus:ring-2 focus:ring-rose focus:outline-none"
                      />
                    </label>
                  ))}
                </div>
                <p className="mt-4 text-[0.9rem] text-mute">Phone numbers and chat IDs are set on the server, never stored here.</p>
              </>
            )}

            {step === 2 && (
              <>
                <h1 id="step-title" className="text-[2rem] font-extrabold">How should the driver sound?</h1>
                <p className="mt-1 text-paper-2">
                  Hera tries to speak his words to you in his own voice. If that&apos;s too slow, or he says no, you hear this voice instead.
                </p>
                <motion.ul className="mt-6 grid gap-2.5" initial="hidden" animate="show" variants={{ show: { transition: stagger(0.05) } }}>
                  {DRIVER_VOICES.map((v) => (
                    <motion.li key={v.id} variants={popItem} className={cn("flex items-center gap-3 rounded-control p-3 ring-1", voice === v.id ? "bg-rose/14 ring-rose" : "bg-ink-3 ring-line")}>
                      <button type="button" onClick={() => setVoice(v.id)} aria-pressed={voice === v.id} className="flex flex-1 items-center gap-3 text-left">
                        <span className={cn("grid size-6 place-items-center rounded-full ring-2", voice === v.id ? "bg-rose ring-rose" : "ring-line")}>
                          {voice === v.id && <Check aria-hidden className="size-4 text-rose-ink" strokeWidth={3} />}
                        </span>
                        <span>
                          <span className="block font-bold">{v.name}</span>
                          <span className="block text-[0.88rem] text-mute">{v.style}</span>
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
                        className="flex items-center gap-1.5 rounded-chip bg-ink-4 px-3 py-2 text-[0.85rem] font-bold"
                        aria-label={`Preview ${v.name}`}
                      >
                        <Volume2 aria-hidden className="size-4" /> Preview
                      </motion.button>
                    </motion.li>
                  ))}
                </motion.ul>
                {previewNote && <p className="mt-3 text-[0.88rem] text-mute">{previewNote}</p>}
              </>
            )}

            {step === 3 && (
              <>
                <h1 id="step-title" className="text-[2rem] font-extrabold">Read three sentences</h1>
                <p className="mt-1 text-paper-2">About 20 seconds. Hera uses this to know it&apos;s you, and to speak your words in your voice.</p>
                <label className="mt-5 flex items-start gap-3 rounded-control bg-ink-3 p-4 ring-1 ring-line">
                  <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1 size-5 accent-[var(--color-rose)]" />
                  <span className="text-[0.95rem]">
                    <span className="font-bold">I agree to voice copying for my rides.</span> My voiceprint stays on this phone. A copy of my voice is only played on this phone&apos;s speaker, never sent to calls or contacts.
                  </span>
                </label>
                <div className={cn("mt-4 transition-opacity", !consent && "pointer-events-none opacity-40")} aria-disabled={!consent}>
                  <ClipRecorder takes={3} clips={reading} onChange={setReading} prompt={READING[language][Math.min(reading.length, 2)]} promptLang={language.slice(0, 2)} />
                </div>
              </>
            )}

            {step === 4 && (
              <>
                <h1 id="step-title" className="text-[2rem] font-extrabold">Your wake phrase</h1>
                <p className="mt-1 text-paper-2">Say it when you get in. Only your voice starts a ride.</p>
                <PhraseField label="Wake phrase" value={wakeText} onChange={setWakeText} />
                <div className="mt-4">
                  <ClipRecorder takes={3} clips={wake} onChange={setWake} prompt={`“${wakeText || EXAMPLE_WAKE}”`} promptLang="hi" />
                </div>
              </>
            )}

            {step === 5 && (
              <>
                <h1 id="step-title" className="text-[2rem] font-extrabold">Your secret safe phrase</h1>
                <p className="mt-1 text-paper-2">
                  Make it sound like normal talk. Saying it alerts your family quietly. Nothing on the screen changes.
                </p>
                <PhraseField label="Safe phrase" value={safeText} onChange={setSafeText} />
                {problem && (
                  <p role="alert" className="mt-2 text-[0.9rem] text-signal">
                    {problem}
                  </p>
                )}
                <div className="mt-4">
                  <ClipRecorder takes={3} clips={safe} onChange={setSafe} prompt={`“${safeText || EXAMPLE_SAFE}”`} promptLang="hi" />
                </div>
              </>
            )}

            {step === 6 && (
              <>
                <h1 id="step-title" className="text-[2rem] font-extrabold">{result ? "All set" : "Save to this phone"}</h1>
                <ul className="mt-5 grid gap-2 text-[1rem]">
                  <li>Language: {language === "hi-IN" ? "Hindi" : "English"}</li>
                  <li>Contacts: {contacts.filter((c) => c.trim()).join(", ") || "none"}</li>
                  <li>Driver&apos;s voice: {DRIVER_VOICES.find((v) => v.id === voice)?.name}</li>
                  <li>
                    Wake phrase: <span lang="hi">“{wakeText}”</span>
                  </li>
                  <li>Safe phrase: hidden</li>
                </ul>
                {result && (
                  <motion.p initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={springPop} role="status" className="mt-5 flex gap-2 rounded-control bg-leaf-soft p-4 font-bold text-leaf">
                    <ShieldCheck aria-hidden className="size-6 shrink-0" /> {result}
                  </motion.p>
                )}
              </>
            )}
          </motion.section>
        </AnimatePresence>
      </div>

      <div className="mt-8">
        {step < STEPS.length - 1 ? (
          <motion.button
            type="button"
            onClick={() => go(1)}
            disabled={!canNext}
            whileTap={{ scale: 0.95 }}
            transition={springPop}
            className="flex w-full items-center justify-center gap-2 rounded-control bg-rose py-4 text-lead font-extrabold text-rose-ink disabled:bg-ink-3 disabled:text-faint"
          >
            Next <ArrowRight aria-hidden className="size-5" />
          </motion.button>
        ) : result ? (
          <motion.button type="button" onClick={() => router.push("/app")} whileTap={{ scale: 0.95 }} transition={springPop} className="w-full rounded-control bg-rose py-4 text-lead font-extrabold text-rose-ink">
            Done
          </motion.button>
        ) : (
          <motion.button
            type="button"
            onClick={finish}
            disabled={saving}
            whileTap={{ scale: 0.95 }}
            transition={springPop}
            className="flex w-full items-center justify-center gap-2 rounded-control bg-rose py-4 text-lead font-extrabold text-rose-ink disabled:opacity-70"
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
    <label className="mt-5 block">
      <span className="text-[0.9rem] font-bold text-mute">{label} (type or dictate it)</span>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete="off"
        className="mt-1.5 w-full rounded-control bg-ink-3 px-4 py-3.5 text-lead ring-1 ring-line focus:ring-2 focus:ring-rose focus:outline-none"
      />
    </label>
  );
}
