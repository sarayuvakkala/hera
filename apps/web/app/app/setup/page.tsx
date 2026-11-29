"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, ArrowRight, CheckCircle2, Loader2, ShieldCheck } from "lucide-react";
import { api, isDemoSite } from "@/lib/api";
import type { PassengerLang } from "@/lib/contract";
import { EXAMPLE_END, EXAMPLE_SAFE, EXAMPLE_WAKE, useProfile, type Profile } from "@/lib/profile";
import { base64WavToBlob } from "@/lib/audio/preview";
import { endProblem, safeProblem, wakeProblem } from "@/lib/phrase-rules";
import { phraseProblem } from "@/lib/setup-problem";
import { ClipRecorder } from "@/components/setup/ClipRecorder";
import { HomePinField } from "@/components/setup/HomePinField";
import { AvatarPicker } from "@/components/avatar/AvatarPicker";
import { usePrefs } from "@/lib/prefs";
import { cn } from "@/lib/cn";
import { easeInExpo, springGlide, springPop, springSoft } from "@/lib/motion";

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

const STEPS = ["Language", "Contacts", "Faces", "Your voice", "Wake phrase", "Safe phrase", "End phrase", "Save"] as const;
// Step numbers, so a rejected recording can send her back to the right screen.
const FACES_STEP = 2;
const VOICE_STEP = 3;
const WAKE_STEP = 4;
const SAFE_STEP = 5;
const END_STEP = 6;

export default function SetupPage() {
  const { loaded } = useProfile();
  // Wait for IndexedDB so the form starts from what's already saved.
  if (!loaded) return <div className="grid flex-1 place-items-center"><Loader2 aria-label="Loading" className="size-8 animate-spin text-peach/60" /></div>;
  return <SetupWizard />;
}

function SetupWizard() {
  const router = useRouter();
  const { profile, save } = useProfile();
  const { faces, setFaces, homes, setHomes } = usePrefs();
  const homeId = (i: number) => `home-${i}`;
  const [step, setStep] = useState(0);
  const [dir, setDir] = useState(1);
  const [language, setLanguage] = useState<PassengerLang>(profile?.language ?? "hi-IN");
  const [contacts, setContacts] = useState<string[]>(profile?.contacts.map((c) => c.label) ?? ["", ""]);
  const [consent, setConsent] = useState(profile?.consent ?? false);
  const [reading, setReading] = useState<string[]>([]);
  const [wake, setWake] = useState<string[]>([]);
  const [safe, setSafe] = useState<string[]>([]);
  const [end, setEnd] = useState<string[]>([]);
  const [wakeText, setWakeText] = useState(profile?.wakeText ?? EXAMPLE_WAKE);
  const [safeText, setSafeText] = useState(profile?.safeText ?? EXAMPLE_SAFE);
  const [endText, setEndText] = useState(profile?.endText ?? EXAMPLE_END);
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  // When the phone keyboard opens, bring the field being typed in to the middle of the visible area.
  useEffect(() => {
    const onFocus = (e: FocusEvent) => {
      const field = e.target;
      if (field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement) {
        window.setTimeout(() => field.scrollIntoView({ block: "center", behavior: "smooth" }), 300);
      }
    };
    document.addEventListener("focusin", onFocus);
    return () => document.removeEventListener("focusin", onFocus);
  }, []);
  const [problemNote, setProblemNote] = useState<string | null>(null);
  /** Why the server refused her phrases, shown on the step to redo (never in the success message). */
  const [phraseNote, setPhraseNote] = useState<{ step: number; text: string } | null>(null);

  const wakeIssue = wakeProblem(wakeText);
  const safeIssue = safeProblem(wakeText, safeText);
  const endIssue = endProblem(wakeText, safeText, endText);
  const canNext = [
    true,
    contacts.filter((c) => c.trim()).length >= 1,
    true,
    consent && reading.length >= 3,
    wake.length >= 3 && !wakeIssue,
    safe.length >= 3 && !safeIssue,
    end.length >= 3 && !endIssue,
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
    let voiceSample: string | null = null;
    let cloning: Profile["cloning"] = "unavailable";
    let finalWake = wakeText.trim();
    let finalSafe = safeText.trim();
    let finalEnd = endText.trim();
    let verified = false;

    const enrollForm = new FormData();
    reading.forEach((b64, i) => enrollForm.append("clips", base64WavToBlob(b64), `reading_${i + 1}.wav`));
    enrollForm.append("consent", String(consent));
    const enrolled = await api.enroll(enrollForm);
    if (enrolled.ok) {
      voiceprint = enrolled.data.voiceprint;
      voiceId = enrolled.data.voice_id;
      voiceSample = enrolled.data.voice_sample ?? null;
      cloning = enrolled.data.cloning;
    } else if (enrolled.status === 422 && ["voice_unreliable", "recording_too_short", "bad_audio"].includes(enrolled.code ?? "")) {
      // The server heard her three readings and they are not usable: read them again, not "saved anyway".
      setSaving(false);
      setReading([]);
      setResult(null);
      setProblemNote(
        enrolled.code === "voice_unreliable"
          ? "Hera couldn't tell your voice apart from other voices. Read the three sentences again, a little slower, in a quiet place."
          : "One of the readings was too short or unclear. Read the three sentences again.",
      );
      setDir(-1);
      setStep(VOICE_STEP);
      return;
    }

    const phraseForm = new FormData();
    wake.forEach((b64, i) => phraseForm.append("wake", base64WavToBlob(b64), `wake_${i + 1}.wav`));
    safe.forEach((b64, i) => phraseForm.append("safe", base64WavToBlob(b64), `safe_${i + 1}.wav`));
    end.forEach((b64, i) => phraseForm.append("end", base64WavToBlob(b64), `end_${i + 1}.wav`));
    if (voiceprint) phraseForm.append("voiceprint", voiceprint);
    const phrases = await api.phrases(phraseForm);
    const problem = phrases.ok ? phraseProblem(phrases.data) : null;
    if (problem) {
      // A refusal is NOT a result: clear the takes that were refused (so the same bad recordings are not sent
      // again), say plainly which phrase to redo and why, and go back to that step.
      const target = problem.field === "wake" ? WAKE_STEP : problem.field === "safe" ? SAFE_STEP : END_STEP;
      if (problem.field === "wake") setWake([]);
      else if (problem.field === "safe") setSafe([]);
      else setEnd([]);
      setSaving(false);
      setResult(null);
      setPhraseNote({ step: target, text: problem.message });
      setDir(-1);
      setStep(target);
      return;
    }
    if (phrases.ok) {
      finalWake = phrases.data.wake_text ?? finalWake;
      finalSafe = phrases.data.safe_text ?? finalSafe;
      finalEnd = phrases.data.end_text ?? finalEnd;
      verified = enrolled.ok && voiceprint !== null;
    }

    // Homes follow the contact names as they were saved (a renamed contact keeps their pin).
    setHomes(
      homes.flatMap((h) => {
        const i = contacts.findIndex((_, j) => homeId(j) === h.id);
        const label = contacts[i]?.trim();
        return label ? [{ ...h, label }] : [];
      }),
    );
    await save({
      language,
      contacts: contacts.map((label) => ({ label: label.trim() })).filter((c) => c.label),
      consent,
      voiceprint,
      voiceId,
      voiceSample,
      cloning,
      wakeText: finalWake,
      safeText: finalSafe,
      endText: finalEnd,
      verified,
      updatedAt: Date.now(),
    });
    setSaving(false);
    setPhraseNote(null);
    setResult(
      verified
        ? "Saved on this phone. Hera knows your voice now."
        : enrolled.ok && enrolled.data.voice_check === "unreliable"
          ? "Saved on this phone. Hera couldn't build a reliable voice check from your readings, so live rides will use your phrases and the language spoken. You can redo the readings in Setup, somewhere quiet."
          : isDemoSite()
            ? "Saved on this phone. This demo site has no voice server, so your voice wasn't checked here. Run Hera with Docker and a Sarvam key for live rides in your own cloned voice."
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

      {/* Scrolls inside itself: with the phone keyboard open there is little height left, and the field being typed in
          must stay visible above the Next button instead of spilling under it. */}
      <div className="relative mt-4 min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain scrollbar-none">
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
                    <div key={i}>
                    <label className="block">
                      <span className="text-[0.85rem] font-bold text-peach/70">Contact {i + 1}</span>
                      <input
                        value={value}
                        onChange={(e) => setContacts(contacts.map((c, j) => (j === i ? e.target.value : c)))}
                        placeholder={i === 0 ? "Mom" : "Priya"}
                        autoComplete="off"
                        className="mt-1.5 w-full rounded-control bg-peach/10 px-4 py-3 text-[1.1rem] text-cream ring-1 ring-peach/25 placeholder:text-peach/40 focus:ring-2 focus:ring-coral focus:outline-none"
                      />
                    </label>
                      <HomePinField
                        name={value}
                        home={homes.find((h) => h.id === homeId(i))}
                        onPick={(hit) => {
                          const rest = homes.filter((h) => h.id !== homeId(i));
                          setHomes(
                            hit
                              ? [...rest, { id: homeId(i), label: value.trim() || `Contact ${i + 1}`, name: hit.name, position: hit.position }]
                              : rest,
                          );
                        }}
                      />
                    </div>
                  ))}
                </div>
                <p className="mt-3 text-[0.85rem] text-peach/60">Phone numbers and chat IDs are set on the server, never stored here.</p>
              </>
            )}

            {step === FACES_STEP && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Faces for your rides</h1>
                <p className="mt-1.5 mb-4 text-[0.95rem] leading-snug text-peach/75">One for you, one for the driver. The face of whoever is speaking lights up during a ride.</p>
                <AvatarPicker value={faces} onChange={setFaces} />
              </>
            )}

            {step === VOICE_STEP && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Read three sentences</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">About 20 seconds, so Hera knows it&apos;s you.</p>
                <label className="mt-3 flex items-start gap-3 rounded-[20px] bg-peach/10 p-3 ring-1 ring-peach/20 backdrop-blur">
                  <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 size-5 shrink-0 accent-[var(--color-coral)]" />
                  <span className="text-[0.85rem] leading-snug text-peach/80">
                    <span className="font-bold text-cream">I agree to Hera copying my voice.</span> Only my own voice is copied, to speak for me in Kannada. The driver&apos;s voice is never copied. My voiceprint and voice sample stay on this phone.
                  </span>
                </label>
                {problemNote && (
                  <p role="alert" className="mt-2 text-[0.85rem] text-mustard">
                    {problemNote}
                  </p>
                )}
                <div className={cn("mt-3 transition-opacity", !consent && "pointer-events-none opacity-40")} aria-disabled={!consent}>
                  <ClipRecorder takes={3} clips={reading} onChange={(clips) => { setReading(clips); setProblemNote(null); }} prompt={READING[language][Math.min(reading.length, 2)]} promptLang={language.slice(0, 2)} />
                </div>
              </>
            )}

            {step === WAKE_STEP && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Your wake phrase</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">Say it when you get in. Only your voice starts a ride.</p>
                <PhraseField label="Wake phrase" value={wakeText} onChange={setWakeText} />
                {wakeIssue && (
                  <p role="alert" className="mt-2 text-[0.85rem] text-mustard">
                    {wakeIssue}
                  </p>
                )}
                {phraseNote?.step === WAKE_STEP && (
                  <p role="alert" className="mt-3 rounded-[16px] bg-mustard/15 p-3 text-[0.9rem] font-bold text-mustard ring-1 ring-mustard/40">
                    {phraseNote.text}
                  </p>
                )}
                <div className="mt-3">
                  <ClipRecorder takes={3} clips={wake} onChange={(clips) => { setWake(clips); setPhraseNote(null); }} prompt={`“${wakeText || EXAMPLE_WAKE}”`} promptLang="hi" />
                </div>
              </>
            )}

            {step === SAFE_STEP && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Your secret safe phrase</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">
                  Sounds like normal talk. Saying it quietly alerts your family; the screen never changes.
                </p>
                <PhraseField label="Safe phrase" value={safeText} onChange={setSafeText} />
                {safeIssue && (
                  <p role="alert" className="mt-2 text-[0.85rem] text-mustard">
                    {safeIssue}
                  </p>
                )}
                {phraseNote?.step === SAFE_STEP && (
                  <p role="alert" className="mt-3 rounded-[16px] bg-mustard/15 p-3 text-[0.9rem] font-bold text-mustard ring-1 ring-mustard/40">
                    {phraseNote.text}
                  </p>
                )}
                <div className="mt-3">
                  <ClipRecorder takes={3} clips={safe} onChange={(clips) => { setSafe(clips); setPhraseNote(null); }} prompt={`“${safeText || EXAMPLE_SAFE}”`} promptLang="hi" />
                </div>
              </>
            )}

            {step === END_STEP && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">Your end-of-ride phrase</h1>
                <p className="mt-1.5 text-[0.95rem] leading-snug text-peach/75">Say it when you reach, to end the ride. Only your voice ends it.</p>
                <PhraseField label="End phrase" value={endText} onChange={setEndText} />
                {endIssue && (
                  <p role="alert" className="mt-2 text-[0.85rem] text-mustard">
                    {endIssue}
                  </p>
                )}
                {phraseNote?.step === END_STEP && (
                  <p role="alert" className="mt-3 rounded-[16px] bg-mustard/15 p-3 text-[0.9rem] font-bold text-mustard ring-1 ring-mustard/40">
                    {phraseNote.text}
                  </p>
                )}
                <div className="mt-3">
                  <ClipRecorder takes={3} clips={end} onChange={(clips) => { setEnd(clips); setPhraseNote(null); }} prompt={`“${endText || EXAMPLE_END}”`} promptLang="hi" />
                </div>
              </>
            )}

            {step === STEPS.length - 1 && (
              <>
                <h1 id="step-title" className="font-display text-[clamp(1.5rem,7vw,1.85rem)] leading-[1.08] font-extrabold text-peach">{result ? "All set" : "Save to this phone"}</h1>
                <ul className="mt-4 grid gap-1.5 rounded-[22px] bg-peach/10 p-4 text-[1rem] text-cream ring-1 ring-peach/20">
                  <li>Language: {language === "hi-IN" ? "Hindi" : "English"}</li>
                  <li>Contacts: {contacts.filter((c) => c.trim()).join(", ") || "none"}</li>
                  <li>
                    Wake phrase: <span lang="hi">“{wakeText}”</span>
                  </li>
                  <li>Safe phrase: hidden</li>
                  <li>
                    End phrase: <span lang="hi">“{endText}”</span>
                  </li>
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
