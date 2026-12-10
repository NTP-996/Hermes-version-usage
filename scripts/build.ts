// Bundle src/ into the files the Hermes dashboard loads: dashboard/dist/index.js (IIFE) and style.css.
// "react" resolves to src/react-shim.ts, i.e. the dashboard's own React from the plugin SDK.
// Node runs this file as it is and strips the types (story 01.4.1); tsc checks it with src/.
import { build } from "esbuild";

const banner = "/* hermes-version-usage dashboard plugin, built from src/ by scripts/build.ts; do not edit */";

await build({
  entryPoints: ["src/index.tsx"],
  bundle: true,
  format: "iife",
  target: "es2020",
  jsx: "transform",
  alias: { react: "./src/react-shim.ts" },
  outfile: "dashboard/dist/index.js",
  banner: { js: banner },
  legalComments: "none",
  logLevel: "info",
});

await build({
  entryPoints: ["src/style.css"],
  bundle: true,
  outfile: "dashboard/dist/style.css",
  banner: { css: banner },
  logLevel: "info",
});
