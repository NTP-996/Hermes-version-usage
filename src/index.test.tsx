/** The entry (src/index.tsx) runs when the dashboard loads the bundle: it registers the panel, or does nothing. */

import React from "react";
import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});

const SDK = {
  React,
  components: { Card: "section", CardContent: "div" },
  fetchJSON: () => new Promise<unknown>(() => undefined),
};

it("registers its panel under the manifest's name, and at the top of the Analytics page", async () => {
  const plugins = { register: vi.fn(), registerSlot: vi.fn() };
  vi.stubGlobal("__HERMES_PLUGIN_SDK__", SDK);
  vi.stubGlobal("__HERMES_PLUGINS__", plugins);

  await import("./index");

  expect(plugins.register).toHaveBeenCalledWith("version-usage", expect.any(Function));
  expect(plugins.registerSlot).toHaveBeenCalledWith("version-usage", "analytics:top", expect.any(Function));
});

it("does nothing outside the dashboard", async () => {
  await expect(import("./index")).resolves.toBeDefined();
});
