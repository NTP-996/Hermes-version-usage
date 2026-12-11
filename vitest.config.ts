// vitest for the TypeScript of this repository (story 01.4.4): the tests are those of src/ only, so that no test of a
// worktree or of a build folder runs. Coverage, which `pnpm run test:coverage` measures and the push gate runs (R-082),
// counts every file of src/ but the tests and the type declarations, also one that no test loads (R-066), and fails
// under 80 % for lines, branches, functions or statements. The text report prints the measured figures.
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/**/*.test.{ts,tsx}", "src/**/*.d.ts"],
      reporter: ["text"],
      reportsDirectory: "coverage",
      thresholds: { lines: 80, branches: 80, functions: 80, statements: 80 },
    },
  },
});
