/** Plugin entry: a slot-only plugin that adds the version panel to the top of the Analytics page. */

import React from "react";

import { makeLabSection } from "./LabSection";
import { hermes } from "./sdk";
import { makeVersionPanel } from "./VersionPanel";

const PLUGIN_NAME = "version-usage";

const { __HERMES_PLUGIN_SDK__: sdk, __HERMES_PLUGINS__: plugins } = hermes();

if (sdk && plugins) {
  const VersionPanel = makeVersionPanel(sdk);
  const LabSection = makeLabSection(sdk);
  const Panel = () => (
    <>
      <VersionPanel />
      <LabSection />
    </>
  );
  plugins.register(PLUGIN_NAME, Panel); // the hidden tab's own URL shows the panel too
  plugins.registerSlot(PLUGIN_NAME, "analytics:top", Panel);
}
