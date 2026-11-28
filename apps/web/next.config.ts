import type { NextConfig } from "next";

const config: NextConfig = {
  // Standalone output keeps the Docker image small: only the files the server needs.
  output: "standalone",
  reactStrictMode: true,
  poweredByHeader: false,
};

export default config;
