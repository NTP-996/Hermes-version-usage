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

/** The registry of a dashboard that has loaded the bundle. */
async function loaded(): Promise<ReturnType<typeof registry>> {
  const plugins = registry();
  vi.stubGlobal("__HERMES_PLUGIN_SDK__", SDK);
  vi.stubGlobal("__HERMES_PLUGINS__", plugins);
  await import("./index");
  return plugins;
}

it("registers its panel under the manifest's name, and at the top of the Analytics page", async () => {
  const plugins = await loaded();

  expect(plugins.register.mock.calls).toEqual([["version-usage", expect.any(Function)]]);
  expect(plugins.registerSlot.mock.calls).toEqual([["version-usage", "analytics:top", expect.any(Function)]]);
});

it("the panel holds the card of the versions, and below it the card of the lab", async () => {
  const plugins = await loaded();
  const Panel = plugins.registerSlot.mock.calls[0]?.[2] as React.ComponentType;

  const titles = renderToStaticMarkup(<Panel />).match(/(?<=<h3 class="vu-title">)[^<]+/g);

  expect(titles).toEqual(["Tokens by Hermes version", "Version lab"]);
});

it("the panel shows the same cards at each render: with new ones, the user's picks would be lost", async () => {
  const plugins = await loaded();
  const Panel = plugins.registerSlot.mock.calls[0]?.[2] as () => React.ReactElement<{ children: React.ReactElement[] }>;
  const cards = () => Panel().props.children.map((card) => card.type);

  expect(cards()).toEqual(cards());
});

it.each([
  ["outside the dashboard", {}],
  ["without a registry", { __HERMES_PLUGIN_SDK__: SDK }],
])("does nothing %s", async (_case, globals) => {
  Object.entries(globals).forEach(([name, value]) => vi.stubGlobal(name, value));

  await expect(import("./index")).resolves.toBeDefined();
});

it("registers nothing without the SDK", async () => {
  const plugins = registry();
  vi.stubGlobal("__HERMES_PLUGINS__", plugins);

  await import("./index");

  expect(plugins.register).not.toHaveBeenCalled();
  expect(plugins.registerSlot).not.toHaveBeenCalled();
});
