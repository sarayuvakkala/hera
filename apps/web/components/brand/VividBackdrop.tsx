import { cn } from "@/lib/cn";

/**
 * The colour field that sits behind every phone: a crimson (or deep night) base with three big
 * soft lights (coral, salmon, mustard) drifting slowly, a vignette, and film grain on top.
 * Pure CSS, so it costs nothing at runtime; drifting stops for reduced-motion users.
 */
export function VividBackdrop({ tone = "crimson", className }: { tone?: "crimson" | "night" | "app"; className?: string }) {
  if (tone === "app") {
    // Calmer version for app screens full of text: crimson light from the top, a coral glow low
    // on the right, deep wine everywhere text sits.
    return (
      <div aria-hidden className={cn("pointer-events-none absolute inset-0 overflow-hidden bg-wine", className)}>
        <div className="absolute -top-[28%] left-1/2 size-[130%] -translate-x-1/2 animate-drift-a rounded-full bg-crimson/80 blur-[90px] motion-reduce:animate-none" />
        <div className="absolute -right-[35%] -bottom-[25%] size-[90%] animate-drift-b rounded-full bg-coral/35 blur-[90px] motion-reduce:animate-none" />
        <div className="absolute top-[40%] -left-[40%] size-[70%] animate-drift-c rounded-full bg-salmon/20 blur-[90px] motion-reduce:animate-none" />
        <div className="grain-overlay absolute inset-0" />
      </div>
    );
  }
  return (
    <div aria-hidden className={cn("pointer-events-none absolute inset-0 overflow-hidden", tone === "crimson" ? "bg-crimson" : "bg-wine", className)}>
      <div className="absolute -top-[30%] -right-[10%] size-[65vmax] animate-drift-a rounded-full bg-coral/60 blur-[110px] motion-reduce:animate-none" />
      <div className="absolute top-[35%] right-[5%] size-[45vmax] animate-drift-b rounded-full bg-salmon/45 blur-[120px] motion-reduce:animate-none" />
      <div
        className={cn(
          "absolute -bottom-[35%] left-[30%] size-[50vmax] animate-drift-c rounded-full blur-[130px] motion-reduce:animate-none",
          tone === "crimson" ? "bg-mustard/30" : "bg-crimson/80",
        )}
      />
      <div className="absolute inset-0 bg-[radial-gradient(120%_90%_at_60%_35%,transparent_35%,rgba(31,7,16,0.6))]" />
      <div className="grain-overlay absolute inset-0" />
    </div>
  );
}
