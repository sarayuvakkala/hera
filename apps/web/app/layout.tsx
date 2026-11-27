import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Hera · Ride alone, never unheard",
  description: "A hands-free voice companion for women riding autos in a city whose language they don't speak.",
  applicationName: "Hera",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#2b0f1c" },
    { media: "(prefers-color-scheme: light)", color: "#fff5f7" },
  ],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="dark">
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-control focus:bg-rose focus:px-4 focus:py-2 focus:text-rose-ink"
        >
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}
