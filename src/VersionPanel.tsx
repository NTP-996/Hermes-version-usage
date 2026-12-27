/** The "Tokens by Hermes version" card shown at the top of the Analytics page. */

import React from "react";

import { errorText } from "./format";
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

/** The data to show: the loaded summary, or while loading again, the last one. */
function shownSummary(load: LoadState): Summary | null {
  if (load.status === "ready") return load.summary;
  return load.status === "loading" ? load.previous : null;
}

/** Which sessions the summary counts. */
interface Filters {
  readonly model: string;
  readonly source: SourceFilter;
}

interface SummarySetters {
  readonly setLoad: React.Dispatch<React.SetStateAction<LoadState>>;
  readonly setSelection: React.Dispatch<React.SetStateAction<Selection | null>>;
}

/**
 * Load the summary for the filters, and keep the user's picks where they still fit; the function it returns cancels
 * the load, as the effect's cleanup when the filters change or the panel goes.
 */
export function startSummaryLoad(
  sdk: Pick<HermesPluginSdk, "fetchJSON">,
  filters: Filters,
  { setLoad, setSelection }: SummarySetters,
): () => void {
  const effect = new AbortController();
  setLoad((prev) => ({ status: "loading", previous: prev.status === "ready" ? prev.summary : null }));
  const query = new URLSearchParams({ model: filters.model, source: filters.source }).toString();
  sdk
    .fetchJSON(`${SUMMARY_URL}?${query}`)
    .then((raw) => {
      if (effect.signal.aborted) return;
      const shown = loaded(raw);
      setLoad(shown);
      if (shown.status === "ready") setSelection((prev) => reconcileSelection(prev, shown.summary));
    })
    .catch((error: unknown) => {
      if (!effect.signal.aborted) setLoad({ status: "error", message: errorText(error) });
    });
  return () => {
    effect.abort();
  };
}

interface SummaryView {
  readonly load: LoadState;
  readonly selection: Selection | null;
  readonly select: (selection: Selection) => void;
}

/** The summary for the filters, loaded again whenever they change, and the user's picks in it. */
function useSummary(sdk: HermesPluginSdk, { model, source }: Filters): SummaryView {
  const [load, setLoad] = React.useState<LoadState>({ status: "loading", previous: null });
  const [selection, setSelection] = React.useState<Selection | null>(null);
  React.useEffect(() => startSummaryLoad(sdk, { model, source }, { setLoad, setSelection }), [sdk, model, source]);
  return { load, selection, select: setSelection };
}

function PanelHeader({ loading }: { readonly loading: boolean }): React.ReactElement {
  return (
    <header className="vu-header">
      <h3 className="vu-title">Tokens by Hermes version</h3>
      <p className="vu-subtitle">Spot when a Hermes update makes sessions cost more.</p>
      {loading ? <span className="vu-muted">Loading…</span> : null}
    </header>
  );
}

function LoadError({ load }: { readonly load: LoadState }): React.ReactElement | null {
  if (load.status !== "error") return null;
  return (
    <p className="vu-error" role="alert">
      Could not load per-version usage: {load.message}
    </p>
  );
}

function OneVersionNote({ summary }: { readonly summary: Summary }): React.ReactElement | null {
  if (!hasOneRecordedVersion(summary)) return null;
  return (
    <p className="vu-note">
      Only one recorded Hermes version so far ({summary.current_version}). “{summary.earlier_install_label}” covers
      sessions from before this checkout existed, version unknown. Real comparisons start after your next{" "}
      <code>hermes update</code>.
    </p>
  );
}

type PanelBodyProps = React.ComponentProps<typeof Controls>;

function PanelBody(props: PanelBodyProps): React.ReactElement {
  const { summary, selection } = props;
  const row = summary.versions.find((listed) => listed.version === selection.version) ?? null;
  const compare = summary.versions.find((listed) => listed.version === selection.compareWith) ?? null;
  return (
    <>
      <Controls {...props} />
      <OneVersionNote summary={summary} />
      {row ? <Tiles summary={summary} row={row} compare={compare} /> : null}
      <VersionTable summary={summary} selected={selection.version} />
    </>
  );
}

/** The card as a component, built once the dashboard has handed over its SDK. */
export function makeVersionPanel(sdk: HermesPluginSdk): React.ComponentType {
  const { Card, CardContent } = sdk.components;

  function VersionPanel(): React.ReactElement {
    const [model, setModel] = React.useState("");
    const [source, setSource] = React.useState<SourceFilter>("all");
    const { load, selection, select } = useSummary(sdk, { model, source });
    const summary = shownSummary(load);

    return (
      <Card className="vu-panel">
        <CardContent className="vu-content">
          <PanelHeader loading={load.status === "loading"} />
          <LoadError load={load} />
          {summary && selection ? (
            <PanelBody
              summary={summary}
              selection={selection}
              model={model}
              source={source}
              onSelect={select}
              onModel={setModel}
              onSource={setSource}
            />
          ) : null}
        </CardContent>
      </Card>
    );
  }

  return VersionPanel;
}
