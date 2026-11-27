import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { AppShell } from "@/components/shell/AppShell";
import { Stage } from "@/components/stage/Stage";
import "./globals.css";

export const metadata: Metadata = {
  title: "Hera",
  description: "A hands-free ride companion. You speak Hindi, the auto driver hears Kannada.",
  applicationName: "Hera",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#0b1013" },
    { media: "(prefers-color-scheme: light)", color: "#f4efe5" },
  ],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-control focus:bg-auto focus:px-4 focus:py-2 focus:text-auto-ink"
        >
          Skip to content
        </a>
        <AppShell stage={<Stage />}>{children}</AppShell>
      </body>
    </html>
  );
}
