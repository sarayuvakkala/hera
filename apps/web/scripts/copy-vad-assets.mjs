// Copies the Silero VAD worklet + model and the onnxruntime-web wasm files into public/vad,
// because @ricky0123/vad-web loads them by URL at runtime. Runs before `dev` and `build`.
import { cpSync, existsSync, mkdirSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(root, "public", "vad");
mkdirSync(out, { recursive: true });

// Both are direct dependencies, so pnpm links them at the top of node_modules.
const vadDist = join(root, "node_modules", "@ricky0123", "vad-web", "dist");
const ortDist = join(root, "node_modules", "onnxruntime-web", "dist");

const copied = [];
for (const file of ["vad.worklet.bundle.min.js", "silero_vad_v5.onnx", "silero_vad_legacy.onnx"]) {
  cpSync(join(vadDist, file), join(out, file));
  copied.push(file);
}
for (const file of readdirSync(ortDist)) {
  if (/^ort-wasm-simd-threaded\.(wasm|mjs)$/.test(file)) {
    cpSync(join(ortDist, file), join(out, file));
    copied.push(file);
  }
}
if (!existsSync(join(out, "silero_vad_v5.onnx"))) throw new Error("VAD model missing after copy");
console.log(`[hera] copied ${copied.length} VAD assets to public/vad`);
