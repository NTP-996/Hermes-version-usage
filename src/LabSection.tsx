/** The "Version lab" card: run the same test prompts on each installed Hermes version, compare tokens. */

import React from "react";

import { errorText, formatPct, formatTokens, trend } from "./format";
import { jobLabel, parseLab, runningVersion } from "./lab";
import type { LabPromptStats, LabState } from "./lab";
import type { HermesPluginSdk } from "./sdk";

const LAB_URL = "/api/plugins/version-usage/lab";
const POLL_MS = 5000;
// The same threshold as the server's FLAG_THRESHOLD_PCT (aggregate.py), which the /lab answer does not carry.
const FLAG_THRESHOLD_PCT = 10;
const PROMPT_LABELS: Record<string, string> = {
  plain: "Plain question",
  read: "Read a file",
  search: "Search a folder",
};

function Cell({ stats }: { readonly stats: LabPromptStats | undefined }): React.ReactElement {
  if (!stats || stats.runs === 0) return <span className="vu-none">–</span>;
  const tone = trend(stats.change_pct, FLAG_THRESHOLD_PCT) ?? "none";
  return (
    <span title={`${stats.runs} runs · ${formatTokens(stats.tokens_per_call)} tokens per API call`}>
      {formatTokens(stats.tokens_per_session)}
      {stats.change_pct !== null ? <span className={`vu-delta vu-${tone}`}> {formatPct(stats.change_pct)}</span> : null}
    </span>
  );
}

interface LabTablesProps {
  readonly lab: LabState;
  readonly busy: boolean;
  readonly onRun: (version: string) => void;
}

/** Each version, its test status and runs, and a button that starts its tests. */
function StatusTable({ lab, busy, onRun }: LabTablesProps): React.ReactElement {
  return (
    <div className="vu-table-wrap">
      <table className="vu-table">
        <thead>
          <tr>
            <th scope="col">Version</th>
            <th scope="col">Status</th>
            <th scope="col">Runs</th>
            <th scope="col">
              <span className="vu-sr">Action</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {lab.versions.map((row) => (
            <tr key={row.version}>
              <th scope="row">{row.version}</th>
              <td>{jobLabel(row)}</td>
              <td>{row.runs}</td>
              <td>
                <button
                  type="button"
                  className="vu-button"
                  disabled={!row.installed || busy}
                  onClick={() => {
                    onRun(row.version);
                  }}
                >
                  {row.runs ? "Run again" : "Run tests"}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Each test prompt's tokens per session on each version. */
function ComparisonTable({ lab }: { readonly lab: LabState }): React.ReactElement {
  const promptText = (id: string) => lab.prompts.find((prompt) => prompt.id === id)?.text;
  return (
    <div className="vu-table-wrap">
      <table className="vu-table">
        <thead>
          <tr>
            <th scope="col">Test prompt (tokens / session)</th>
            {lab.versions.map((column) => (
              <th scope="col" key={column.version}>
                {column.version}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lab.comparisons.map((comparison) => (
            <tr key={comparison.prompt_id}>
              <th scope="row" title={promptText(comparison.prompt_id)}>
                {PROMPT_LABELS[comparison.prompt_id] ?? comparison.prompt_id}
              </th>
              {lab.versions.map((column) => (
                <td key={column.version}>
                  <Cell stats={comparison.versions[column.version]} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function LabTables(props: LabTablesProps): React.ReactElement {
  return (
    <>
      <StatusTable {...props} />
      <ComparisonTable lab={props.lab} />
      <p className="vu-caption">
        Average over {props.lab.runs_per_prompt} runs per prompt on the local qwen2.5-3b model; the change is against
        the previous version that has runs. A run takes about a minute here, so a version takes ten or so.
      </p>
    </>
  );
}

/** Load the lab's state: its data and no message, or the message of what failed, with the data kept. */
export function loadLab(
  sdk: Pick<HermesPluginSdk, "fetchJSON">,
  setLab: (lab: LabState) => void,
  setError: (error: string | null) => void,
): void {
  sdk
    .fetchJSON(LAB_URL)
    .then((raw) => {
      const parsed = parseLab(raw);
      if (parsed.ok) {
        setLab(parsed.value);
        setError(null);
      } else {
        setError(parsed.error);
      }
    })
    .catch((error: unknown) => {
      setError(errorText(error));
    });
}

/** Poll the lab every few seconds while a test runs; the function it returns stops, as the effect's cleanup. */
export function startPolling(running: string | null, load: () => void): (() => void) | undefined {
  if (running === null) return undefined;
  const timer = globalThis.setInterval(load, POLL_MS);
  return () => {
    globalThis.clearInterval(timer);
  };
}

interface RunHandlers {
  readonly load: () => void;
  readonly setStarting: (starting: boolean) => void;
  readonly setError: (error: string | null) => void;
}

/** Start the tests of a version, then load the lab again; the buttons wait while the request is under way. */
export function startRun(
  sdk: Pick<HermesPluginSdk, "fetchJSON">,
  version: string,
  { load, setStarting, setError }: RunHandlers,
): void {
  setStarting(true);
  sdk
    .fetchJSON(`${LAB_URL}/run?version=${encodeURIComponent(version)}`, { method: "POST" })
    .then(load)
    .catch((error: unknown) => {
      setError(errorText(error));
    })
    .finally(() => {
      setStarting(false);
    });
}

interface LabView {
  readonly lab: LabState | null;
  readonly error: string | null;
  readonly running: string | null;
  readonly busy: boolean;
  readonly run: (version: string) => void;
}

/** The lab's state from the server, polled while a test runs, and a way to start the tests of a version. */
function useLab(sdk: HermesPluginSdk): LabView {
  const [lab, setLab] = React.useState<LabState | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [starting, setStarting] = React.useState(false);
  const load = React.useCallback(() => {
    loadLab(sdk, setLab, setError);
  }, [sdk]);
  React.useEffect(load, [load]);
  const running = lab ? runningVersion(lab) : null;
  React.useEffect(() => startPolling(running, load), [running, load]);
  const run = (version: string) => {
    startRun(sdk, version, { load, setStarting, setError });
  };
  return { lab, error, running, busy: running !== null || starting, run };
}

/** The card as a component, built once the dashboard has handed over its SDK. */
export function makeLabSection(sdk: HermesPluginSdk): React.ComponentType {
  const { Card, CardContent } = sdk.components;

  function LabSection(): React.ReactElement {
    const { lab, error, running, busy, run } = useLab(sdk);
    return (
      <Card className="vu-panel">
        <CardContent className="vu-content">
          <header className="vu-header">
            <h3 className="vu-title">Version lab</h3>
            <p className="vu-subtitle">
              The same test prompts on separate installs of each Hermes version. Your live Hermes is never touched.
            </p>
            {running ? <span className="vu-muted">Testing {running}…</span> : null}
          </header>
          {error ? (
            <p className="vu-error" role="alert">
              {error}
            </p>
          ) : null}
          {lab ? <LabTables lab={lab} busy={busy} onRun={run} /> : null}
        </CardContent>
      </Card>
    );
  }

  return LabSection;
}
