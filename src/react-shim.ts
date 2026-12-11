/**
 * The bundle's "react" (esbuild alias): the dashboard's own React instance from the plugin SDK, so the
 * plugin never ships or mixes a second copy. Undefined outside the dashboard; index.tsx checks first.
 */

import type * as ReactNamespace from "react";

import { hermes } from "./sdk";

const React = hermes().__HERMES_PLUGIN_SDK__?.React as typeof ReactNamespace;

export default React;
