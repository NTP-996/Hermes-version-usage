/** Presentational parts of the version panel: pickers, comparison tiles, the per-version table. */

import React from "react";

import { formatCost, formatPct, formatSince, formatTokens, pctChange, trend } from "./format";
import type { Trend } from "./format";
import type { Selection, Summary, VersionRow } from "./summary";

export type SourceFilter = "all" | "interactive" | "automated";

const SOURCE_LABELS: Record<SourceFilter, string> = {
  all: "All",
  interactive: "Typed by you",
  automated: "Automated runs",
};

function isSource(value: string): value is SourceFilter {
  return value in SOURCE_LABELS;
}

interface ControlsProps {
  readonly summary: Summary;
  readonly selection: Selection;
  readonly model: string;
  readonly source: SourceFilter;
  readonly onSelect: (selection: Selection) => void;
  readonly onModel: (model: string) => void;
  readonly onSource: (source: SourceFilter) => void;
}

interface PickerProps {
  readonly label: string;
  readonly value: string;
  readonly onChange: (value: string) => void;
  readonly children: React.ReactNode;
}

/** A labelled picker: the label's text, then its options in a select. */
function Picker({ label, value, onChange, children }: PickerProps): React.ReactElement {
  return (
    <label className="vu-field">
      {label}
      <select
        value={value}
        onChange={(e) => {
          onChange(e.target.value);
        }}
      >
        {children}
      </select>
    </label>
  );
}

function optionsOf(values: readonly string[]): React.ReactElement[] {
  return values.map((v) => (
    <option key={v} value={v}>
      {v}
    </option>
  ));
}

/** The four pickers: the version, what to compare it with, the model, and who started the sessions. */
export function Controls(props: ControlsProps): React.ReactElement {
  const { summary, selection } = props;
  const versions = summary.versions.map((row) => row.version);
  return (
    <div className="vu-controls">
      <Picker
        label="Version"
        value={selection.version}
        onChange={(version) => {
          props.onSelect({ version, compareWith: selection.compareWith === version ? null : selection.compareWith });
        }}
      >
        {optionsOf(versions)}
      </Picker>
      <Picker
        label="Compare with"
        value={selection.compareWith ?? ""}
        onChange={(version) => {
          props.onSelect({ ...selection, compareWith: version || null });
        }}
      >
        <option value="">Nothing</option>
        {optionsOf(versions.filter((v) => v !== selection.version))}
      </Picker>
      <Picker label="Model" value={props.model} onChange={props.onModel}>
        <option value="">All models</option>
        {optionsOf(summary.models)}
      </Picker>
      <SourcePicker source={props.source} onSource={props.onSource} />
    </div>
  );
}

function SourcePicker({ source, onSource }: Pick<ControlsProps, "source" | "onSource">): React.ReactElement {
  return (
    <Picker
      label="Sessions"
      value={source}
      onChange={(value) => {
        if (isSource(value)) onSource(value);
      }}
    >
      {(Object.keys(SOURCE_LABELS) as SourceFilter[]).map((key) => (
        <option key={key} value={key}>
          {SOURCE_LABELS[key]}
        </option>
      ))}
    </Picker>
  );
}

function Delta(props: {
  readonly pct: number | null;
  readonly flag: Trend | null;
  readonly few: boolean;
  readonly minSessions: number;
}): React.ReactElement {
  const tone = props.few ? "few" : (props.flag ?? "none");
  const hint = `Fewer than ${props.minSessions} sessions on one side`;
  return (
    <span className={`vu-delta vu-${tone}`} title={props.few ? hint : undefined}>
      {formatPct(props.pct)}
      {props.few && props.pct !== null ? " · few sessions" : ""}
    </span>
  );
}

interface TilesProps {
  readonly summary: Summary;
  readonly row: VersionRow;
  readonly compare: VersionRow | null;
}

type TileKey = "tokens_per_session" | "tokens_per_call" | "cost_per_session" | "cache_read_per_session";

interface TileSpec {
  readonly label: string;
  readonly key: TileKey;
  readonly show: (value: number | null) => string;
}

const TILES: readonly TileSpec[] = [
  { label: "Tokens / session", key: "tokens_per_session", show: formatTokens },
  { label: "Tokens / API call", key: "tokens_per_call", show: formatTokens },
  { label: "Cost / session", key: "cost_per_session", show: formatCost },
  { label: "Cache reads / session", key: "cache_read_per_session", show: formatTokens },
];

interface TileProps {
  readonly label: string;
  readonly value: string;
  readonly delta: React.ComponentProps<typeof Delta> | null;
}

function Tile({ label, value, delta }: TileProps): React.ReactElement {
  return (
    <div className="vu-tile">
      <span className="vu-tile-label">{label}</span>
      <span className="vu-tile-value">{value}</span>
      {delta ? <Delta {...delta} /> : null}
    </div>
  );
}

function caption(row: VersionRow, compare: VersionRow | null, few: boolean): string {
  if (compare === null) return "Pick a version to compare with.";
  return `${row.version} compared with ${compare.version}${few ? " (few sessions, treat as a hint)" : ""}.`;
}

/** The figures of the picked version, each with its change from the version compared with. */
export function Tiles({ summary, row, compare }: TilesProps): React.ReactElement {
  const minSessions = summary.min_sessions_for_trend;
  const few = compare !== null && Math.min(row.sessions, compare.sessions) < minSessions;
  const delta = (key: TileKey): TileProps["delta"] => {
    if (compare === null) return null;
    const pct = pctChange(row[key], compare[key]);
    return { pct, flag: trend(pct, summary.flag_threshold_pct), few, minSessions };
  };
  return (
    <div className="vu-tiles-block">
      <div className="vu-tiles">
        <div className="vu-tile">
          <span className="vu-tile-label">Sessions</span>
          <span className="vu-tile-value">{row.sessions}</span>
          {compare ? <span className="vu-delta vu-none">vs {compare.sessions}</span> : null}
        </div>
        {TILES.map(({ label, key, show }) => (
          <Tile key={label} label={label} value={show(row[key])} delta={delta(key)} />
        ))}
      </div>
      <p className="vu-caption">{caption(row, compare, few)}</p>
    </div>
  );
}

interface VersionTableProps {
  readonly summary: Summary;
  readonly selected: string;
}

/** The figures of every version, in the order of the summary; the running and the picked version are marked. */
export function VersionTable({ summary, selected }: VersionTableProps): React.ReactElement {
  return (
    <div className="vu-table-wrap">
      <table className="vu-table">
        <thead>
          <tr>
            <th scope="col">Version</th>
            <th scope="col">Since</th>
            <th scope="col">Sessions</th>
            <th scope="col">Tokens / session</th>
            <th scope="col">Tokens / call</th>
            <th scope="col">Cost / session</th>
            <th scope="col">Cache reads / session</th>
            <th scope="col">vs previous</th>
          </tr>
        </thead>
        <tbody>
          {summary.versions.map((v) => (
            <tr key={v.version} className={v.version === selected ? "vu-selected" : undefined}>
              <th scope="row">
                {v.version}
                {v.version === summary.current_version ? <span className="vu-badge">running</span> : null}
              </th>
              <td>{formatSince(v.since)}</td>
              <td>{v.sessions}</td>
              <td>{formatTokens(v.tokens_per_session)}</td>
              <td>{formatTokens(v.tokens_per_call)}</td>
              <td>{formatCost(v.cost_per_session)}</td>
              <td>{formatTokens(v.cache_read_per_session)}</td>
              <td>
                <Delta
                  pct={v.change_pct.tokens_per_session}
                  flag={v.flags.tokens_per_session}
                  few={v.low_sample}
                  minSessions={summary.min_sessions_for_trend}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="vu-caption vu-footnote">
        Local estimates from session records, the same numbers the Analytics page hides by default: they count
        main-agent responses only; auxiliary calls (compression, titles, vision, search), retries and cache writes are
        not included, so check your provider's billing for real spend.
      </p>
    </div>
  );
}
