// vitest for the TypeScript of this repository (story 01.4.4): the tests are those of src/ only, so that no test of a
// worktree or of a build folder runs. Coverage, which `pnpm run test:coverage` measures and the push gate runs (R-082),
// counts every TypeScript file of src/ but the tests, declarations and .mts and .cts files included, also one that no
// test loads (R-066, R-083), and fails under 80 % for lines, branches, functions or statements. The text report
// prints the measured figures. A test refuses a coverage hint in src/, which would take code out of the count.
// The tests run in UTC, because the panel shows a day in the time zone of the computer it runs on.
import { defineConfig } from "vitest/config";

export default defineConfig({
  // vite's esbuild reads .ts, .mts and .tsx; .cts too, so that a test can load one and its coverage counts (R-083).
  esbuild: { include: /\.(m?ts|cts|[jt]sx)$/ },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    env: { TZ: "UTC" },
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx,mts,cts}"],
      exclude: ["src/**/*.test.{ts,tsx}"],
      reporter: ["text"],
      reportsDirectory: "coverage",
      thresholds: { lines: 80, branches: 80, functions: 80, statements: 80 },
    },
  },
});
