/** The "Tokens by Hermes version" card shown at the top of the Analytics page. */

import React from "react";

import type { HermesPluginSdk } from "./sdk";
import { hasOneRecordedVersion, parseSummary, reconcileSelection } from "./summary";
import type { Selection, Summary } from "./summary";
import { Controls, Tiles, VersionTable } from "./views";
import type { SourceFilter } from "./views";

const SUMMARY_URL = "/api/plugins/version-usage/summary";

export type LoadState =
  | { readonly status: "loading"; readonly previous: Summary | null }
  | { readonly status: "error"; readonly message: string }
  | { readonly status: "ready"; readonly summary: Summary };

/** What the panel shows once a response arrives: its data, or the message that names its first fault. */
export function loaded(raw: unknown): LoadState {
  const parsed = parseSummary(raw);
  return parsed.ok ? { status: "ready", summary: parsed.value } : { status: "error", message: parsed.error };
}

export function makeVersionPanel(sdk: HermesPluginSdk): React.ComponentType {
  const { Card, CardContent } = sdk.components;

  function VersionPanel(): React.ReactElement {
    const [model, setModel] = React.useState("");
    const [source, setSource] = React.useState<SourceFilter>("all");
    const [load, setLoad] = React.useState<LoadState>({ status: "loading", previous: null });
    const [selection, setSelection] = React.useState<Selection | null>(null);

    React.useEffect(() => {
      const effect = new AbortController(); // aborted when the filters change or the panel goes
      setLoad((prev) => ({ status: "loading", previous: prev.status === "ready" ? prev.summary : null }));
      const query = new URLSearchParams({ model, source }).toString();
      sdk
        .fetchJSON(`${SUMMARY_URL}?${query}`)
        .then((raw) => {
          if (effect.signal.aborted) return;
          const shown = loaded(raw);
          setLoad(shown);
          if (shown.status === "ready") setSelection((prev) => reconcileSelection(prev, shown.summary));
        })
        .catch((error: unknown) => {
          if (!effect.signal.aborted)
            setLoad({ status: "error", message: error instanceof Error ? error.message : String(error) });
        });
      return () => {
        effect.abort();
      };
    }, [model, source]);

    const summary = load.status === "ready" ? load.summary : load.status === "loading" ? load.previous : null;
    const row = summary?.versions.find((v) => v.version === selection?.version) ?? null;
    const compare = summary?.versions.find((v) => v.version === selection?.compareWith) ?? null;

    return (
      <Card className="vu-panel">
        <CardContent className="vu-content">
          <header className="vu-header">
            <h3 className="vu-title">Tokens by Hermes version</h3>
            <p className="vu-subtitle">Spot when a Hermes update makes sessions cost more.</p>
            {load.status === "loading" ? <span className="vu-muted">Loading…</span> : null}
          </header>
          {load.status === "error" ? (
            <p className="vu-error" role="alert">
              Could not load per-version usage: {load.message}
            </p>
          ) : null}
          {summary && selection ? (
            <>
              <Controls
                summary={summary}
                selection={selection}
                model={model}
                source={source}
                onSelect={setSelection}
                onModel={setModel}
                onSource={setSource}
              />
              {hasOneRecordedVersion(summary) ? (
                <p className="vu-note">
                  Only one recorded Hermes version so far ({summary.current_version}). “{summary.earlier_install_label}”
                  covers sessions from before this checkout existed, version unknown. Real comparisons start after your
                  next <code>hermes update</code>.
                </p>
              ) : null}
              {row ? <Tiles summary={summary} row={row} compare={compare} /> : null}
              <VersionTable summary={summary} selected={selection.version} />
            </>
          ) : null}
        </CardContent>
      </Card>
    );
  }

  return VersionPanel;
}
