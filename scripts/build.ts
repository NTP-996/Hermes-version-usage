// Bundle src/ into the files the Hermes dashboard loads: dashboard/dist/index.js (IIFE) and style.css.
// "react" resolves to src/react-shim.ts, i.e. the dashboard's own React from the plugin SDK.
// Node runs this file as it is and strips the types (story 01.4.1); tsc checks it with src/.
import { build } from "esbuild";
import type { BuildOptions, Message } from "esbuild";

// The one Node global this script uses: the repository has no Node type definitions.
declare const process: { exitCode: number | undefined };

const banner = "/* hermes-version-usage dashboard plugin, built from src/ by scripts/build.ts; do not edit */";

const bundle: Readonly<BuildOptions> = {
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
};

const style: Readonly<BuildOptions> = {
  entryPoints: ["src/style.css"],
  bundle: true,
  outfile: "dashboard/dist/style.css",
  banner: { css: banner },
  logLevel: "info",
};

// esbuild prints each warning as it builds; any warning fails the build (story 01.4.1).
const warnings: readonly Message[] = [...(await build(bundle)).warnings, ...(await build(style)).warnings];

if (warnings.length > 0) {
  const count = warnings.length === 1 ? "1 warning" : `${warnings.length} warnings`;
  console.error(`build: ${count}; a warning fails the build`);
  process.exitCode = 1;
}
