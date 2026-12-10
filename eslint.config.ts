// ESLint for the TypeScript of this repository (story 01.4.2): typescript-eslint's strict type-aware rules, the
// functional rules of docs/coding-standards.md and its size limits, and no focused test. Node loads this file as it
// is and strips the types, under ESLint's flag unstable_native_nodejs_ts_config (package.json, lint:ts), so no
// loader package is needed. Today's breaches of the functional rules and the size limits are listed in
// eslint-suppressions.json: temporary exceptions owned by story 01.4.3, which empties the list. ESLint fails on a
// breach beyond a listed count and on a listed one that no longer occurs.
import js from "@eslint/js";
import functional from "eslint-plugin-functional";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

const focused = "A focused test hides the others: remove .only (01.4.2).";

export default defineConfig([
  {
    name: "hermes-version-usage/typescript",
    files: ["src/**/*.{ts,tsx}", "scripts/**/*.ts", "eslint.config.ts"],
    extends: [js.configs.recommended, tseslint.configs.strictTypeChecked],
    languageOptions: { parserOptions: { projectService: true } },
    linterOptions: { reportUnusedDisableDirectives: "error" },
    plugins: { functional },
    rules: {
      // Numbers read the same in any template; objects, any and nullish values stay refused.
      "@typescript-eslint/restrict-template-expressions": ["error", { allowNumber: true }],
      "functional/no-classes": "error",
      "functional/no-let": "error",
      "functional/no-throw-statements": "error",
      "functional/immutable-data": "error",
      "no-param-reassign": ["error", { props: true }],
      "functional/type-declaration-immutability": [
        "error",
        { rules: [{ identifiers: "^.+$", immutability: "ReadonlyShallow", comparator: "AtLeast" }] },
      ],
      "functional/prefer-immutable-types": [
        "error",
        { enforcement: "None", ignoreInferredTypes: true, parameters: { enforcement: "ReadonlyShallow" } },
      ],
      complexity: ["error", { max: 10 }],
      "max-depth": ["error", { max: 3 }],
      "max-lines-per-function": ["error", { max: 49 }],
      "no-restricted-syntax": [
        "error",
        { selector: "MemberExpression[property.name='only']", message: focused },
        { selector: "MemberExpression[property.value='only']", message: focused },
      ],
    },
  },
  {
    name: "hermes-version-usage/build-script",
    files: ["scripts/**/*.ts"],
    rules: {
      // The build's one effect at the edge: its exit status.
      "functional/immutable-data": ["error", { ignoreAccessorPattern: ["process.exitCode"] }],
    },
  },
]);
