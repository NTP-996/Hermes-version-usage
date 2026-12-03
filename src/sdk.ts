/** Types for the globals the Hermes dashboard exposes to plugins (extending-the-dashboard.md). */

import type * as ReactNamespace from "react";

export interface HermesBoxProps {
  className?: string;
  children?: ReactNamespace.ReactNode;
}

export interface HermesPluginSdk {
  React: typeof ReactNamespace;
  components: {
    Card: ReactNamespace.ComponentType<HermesBoxProps>;
    CardContent: ReactNamespace.ComponentType<HermesBoxProps>;
  };
  /** Same-origin fetch with the dashboard session token; throws on HTTP errors, parses JSON. */
  fetchJSON: (url: string, options?: RequestInit) => Promise<unknown>;
}

export interface HermesPluginRegistry {
  register: (name: string, component: ReactNamespace.ComponentType) => void;
  registerSlot: (name: string, slot: string, component: ReactNamespace.ComponentType) => void;
}

declare global {
  interface Window {
    __HERMES_PLUGIN_SDK__?: HermesPluginSdk;
    __HERMES_PLUGINS__?: HermesPluginRegistry;
  }
}
