// Copies what the number-plate reader (tesseract.js) loads by URL at runtime into public/ocr, so it works with
// `docker compose up` and no internet: the worker, the OCR engine (wasm) and the English text model.
// Runs before `dev` and `build`. The copies are not committed (they are model files; see .gitignore).
import { cpSync, existsSync, mkdirSync, readdirSync, realpathSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(root, "public", "ocr");
mkdirSync(join(out, "lang"), { recursive: true });

// tesseract.js-core is a dependency of tesseract.js, not of ours, so find it from there.
// pnpm links packages, so resolve from the real location.
const fromTesseract = createRequire(realpathSync(join(root, "node_modules", "tesseract.js", "package.json")));
const coreDir = dirname(fromTesseract.resolve("tesseract.js-core/package.json"));
const dataDir = join(root, "node_modules", "@tesseract.js-data", "eng", "4.0.0_best_int");

cpSync(join(root, "node_modules", "tesseract.js", "dist", "worker.min.js"), join(out, "worker.min.js"));
let cores = 0;
for (const file of readdirSync(coreDir)) {
  if (/^tesseract-core.*-lstm\.wasm\.js$/.test(file)) {
    cpSync(join(coreDir, file), join(out, file));
    cores += 1;
  }
}
cpSync(join(dataDir, "eng.traineddata.gz"), join(out, "lang", "eng.traineddata.gz"));
if (!existsSync(join(out, "lang", "eng.traineddata.gz")) || cores === 0) throw new Error("OCR assets missing after copy");
console.log(`[hera] copied the plate reader (worker, ${cores} engines, English model) to public/ocr`);
