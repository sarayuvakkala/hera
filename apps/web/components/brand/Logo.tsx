import { cn } from "@/lib/cn";

/**
 * The Hera mark: an "H" drawn as two speech bubbles facing each other (her and the driver),
 * joined by a sound wave instead of a crossbar. Two languages, one conversation, held by voice.
 * Colours are fixed brand colours, so the mark looks the same on light and dark grounds.
 */
export function LogoMark({ size = 40, className, title = "Hera" }: { size?: number; className?: string; title?: string | null }) {
  return (
    <svg
      viewBox="0 0 64 64"
      width={size}
      height={size}
      className={className}
      role={title ? "img" : undefined}
      aria-label={title ?? undefined}
      aria-hidden={title ? undefined : true}
    >
      <rect width="64" height="64" rx="18" fill="#1F0710" />
      {/* Her bubble: coral, tail to the bottom-left */}
      <path d="M17 11h2a7 7 0 0 1 7 7v19a7 7 0 0 1-7 7h-3l-6 7V18a7 7 0 0 1 7-7Z" fill="#FF6464" />
      {/* Driver's bubble: salmon, tail to the bottom-right */}
      <path d="M47 11h-2a7 7 0 0 0-7 7v19a7 7 0 0 0 7 7h3l6 7V18a7 7 0 0 0-7-7Z" fill="#FF9398" />
      {/* The crossbar of the H, drawn as a small voice waveform */}
      <rect x="21" y="27.25" width="22" height="3" rx="1.5" fill="#FFF6EC" />
      <rect x="26.6" y="23.75" width="3" height="10" rx="1.5" fill="#FFF6EC" />
      <rect x="30.5" y="19.75" width="3" height="18" rx="1.5" fill="#FFF6EC" />
      <rect x="34.4" y="22.25" width="3" height="13" rx="1.5" fill="#FFF6EC" />
    </svg>
  );
}

/** Mark + wordmark. `tone` picks the wordmark colour: fixed light/dark, or "theme" to follow the app theme. */
export function Logo({ size = 36, tone = "light", className }: { size?: number; tone?: "light" | "dark" | "theme"; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark size={size} title={null} />
      <span
        className={cn("font-display font-extrabold tracking-tight", tone === "light" ? "text-cream" : tone === "dark" ? "text-wine" : "text-paper")}
        style={{ fontSize: size * 0.72, lineHeight: 1 }}
      >
        Hera
      </span>
    </span>
  );
}
