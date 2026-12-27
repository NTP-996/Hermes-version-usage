/** The entry (src/index.tsx) runs when the dashboard loads the bundle: it registers the panel, or does nothing. */

import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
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

const registry = () => ({ register: vi.fn(), registerSlot: vi.fn() });

it("registers its panel under the manifest's name, and at the top of the Analytics page", async () => {
  const plugins = registry();
  vi.stubGlobal("__HERMES_PLUGIN_SDK__", SDK);
  vi.stubGlobal("__HERMES_PLUGINS__", plugins);

  await import("./index");

  expect(plugins.register.mock.calls).toEqual([["version-usage", expect.any(Function)]]);
  expect(plugins.registerSlot.mock.calls).toEqual([["version-usage", "analytics:top", expect.any(Function)]]);
});

it("the panel holds the card of the versions, and below it the card of the lab", async () => {
  const plugins = registry();
  vi.stubGlobal("__HERMES_PLUGIN_SDK__", SDK);
  vi.stubGlobal("__HERMES_PLUGINS__", plugins);

  await import("./index");
  const Panel = plugins.registerSlot.mock.calls[0]?.[2] as React.ComponentType;
  const titles = renderToStaticMarkup(<Panel />).match(/(?<=<h3 class="vu-title">)[^<]+/g);

  expect(titles).toEqual(["Tokens by Hermes version", "Version lab"]);
});

it.each([
  ["outside the dashboard", {}],
  ["without a registry", { __HERMES_PLUGIN_SDK__: SDK }],
  ["without the SDK", { __HERMES_PLUGINS__: registry() }],
])("does nothing %s", async (_case, globals) => {
  Object.entries(globals).forEach(([name, value]) => vi.stubGlobal(name, value));

  await expect(import("./index")).resolves.toBeDefined();
});
