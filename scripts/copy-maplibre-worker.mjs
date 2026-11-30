// MapLibre GL v6 loads its worker from a separate file next to the main module. Bundlers move the
// main module into /_next/static/chunks, so we copy the worker to /public/maplibre and point
// MapLibre at it with setWorkerUrl (see src/components/ConstituencyMap.tsx). Runs on postinstall.
import { copyFileSync, mkdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const require = createRequire(import.meta.url);
const pkgPath = require.resolve("maplibre-gl/package.json");
const { version } = JSON.parse(readFileSync(pkgPath, "utf8"));
const out = path.resolve("public/maplibre");
mkdirSync(out, { recursive: true });
copyFileSync(path.join(path.dirname(pkgPath), "dist/maplibre-gl-worker.mjs"), path.join(out, `maplibre-gl-worker-${version}.mjs`));
console.log(`copied maplibre-gl worker ${version} to public/maplibre/`);
