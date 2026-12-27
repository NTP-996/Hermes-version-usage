// ESLint for the TypeScript of this repository (story 01.4.2): typescript-eslint's strict type-aware rules, the
// functional rules and the size limits of this project, and no focused test. Node loads this file as it
// is and strips the types, under ESLint's flag unstable_native_nodejs_ts_config (package.json, lint:ts), so no
// loader package is needed. No breach is excepted: story 01.4.3 emptied and removed the list of exceptions that
// 01.4.2 left, and tests/test_lint_ts.py refuses a new one: eslint-suppressions.json, or a list that a lint script
// reads or writes with --suppress options. An inline comment cannot switch a rule off.
import js from "@eslint/js";
import functional from "eslint-plugin-functional";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

const focused = "A focused test hides the others: remove .only (01.4.2).";
// Every TypeScript file that tsc reads in src/ and scripts/ (R-078).
const typescript = "{ts,tsx,mts,cts}";

export default defineConfig([
  {
    name: "hermes-version-usage/typescript",
    files: [`src/**/*.${typescript}`, `scripts/**/*.${typescript}`, "eslint.config.ts", "vitest.config.ts"],
    extends: [js.configs.recommended, tseslint.configs.strictTypeChecked],
    languageOptions: { parserOptions: { projectService: true } },
    linterOptions: { noInlineConfig: true },
    plugins: { functional },
    rules: {
      // Numbers read the same in any template. The other options stay as the strict preset sets them: an option
      // object replaces the preset's whole, and the rule's own defaults would allow any, booleans and nullish values.
      "@typescript-eslint/restrict-template-expressions": [
        "error",
        {
          allowAny: false,
          allowBoolean: false,
          allowNever: false,
          allowNullish: false,
          allowNumber: true,
          allowRegExp: false,
        },
      ],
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
      "max-params": ["error", { max: 3 }],
      // No debug log stays in the code; the build script's message to people goes to console.error.
      "no-console": ["error", { allow: ["error", "warn"] }],
      "no-restricted-syntax": [
        "error",
        { selector: "MemberExpression[property.name='only']", message: focused },
        { selector: "MemberExpression[property.value='only']", message: focused },
        { selector: "MemberExpression[property.quasis.0.value.cooked='only']", message: focused },
        { selector: "ObjectPattern > Property[key.name='only']", message: focused },
        { selector: "ObjectPattern > Property[key.value='only']", message: focused },
      ],
    },
  },
  {
    name: "hermes-version-usage/build-script",
    files: [`scripts/**/*.${typescript}`],
    rules: {
      // The build's one effect at the edge: its exit status.
      "functional/immutable-data": ["error", { ignoreAccessorPattern: ["process.exitCode"] }],
    },
  },
]);
