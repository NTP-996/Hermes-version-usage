/** Types for the globals the Hermes dashboard exposes to plugins (extending-the-dashboard.md). */

import type * as ReactNamespace from "react";

export interface HermesBoxProps {
  readonly className?: string;
  readonly children?: ReactNamespace.ReactNode;
}

export interface HermesPluginSdk {
  readonly React: typeof ReactNamespace;
  readonly components: {
    readonly Card: ReactNamespace.ComponentType<HermesBoxProps>;
    readonly CardContent: ReactNamespace.ComponentType<HermesBoxProps>;
  };
  /** Same-origin fetch with the dashboard session token; throws on HTTP errors, parses JSON. */
  readonly fetchJSON: (url: string, options?: Readonly<RequestInit>) => Promise<unknown>;
}

/** What the plugin registers: a component that takes no props. */
export type HermesPluginComponent = () => ReactNamespace.ReactNode;

export interface HermesPluginRegistry {
  readonly register: (name: string, component: HermesPluginComponent) => void;
  readonly registerSlot: (name: string, slot: string, component: HermesPluginComponent) => void;
}

/** The two globals the dashboard sets for its plugins. */
export interface HermesGlobals {
  readonly __HERMES_PLUGIN_SDK__?: HermesPluginSdk;
  readonly __HERMES_PLUGINS__?: HermesPluginRegistry;
}

/** The dashboard's globals, read-only: a view of `globalThis`, which is the page's `window` in the dashboard. */
export function hermes(): HermesGlobals {
  return globalThis as unknown as HermesGlobals;
}
