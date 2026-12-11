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

export function Controls(props: ControlsProps): React.ReactElement {
  const { summary, selection } = props;
  const versions = summary.versions.map((row) => row.version);
  return (
    <div className="vu-controls">
      <label className="vu-field">
        Version
        <select
          value={selection.version}
          onChange={(e) => {
            const version = e.target.value;
            props.onSelect({ version, compareWith: selection.compareWith === version ? null : selection.compareWith });
          }}
        >
          {versions.map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <label className="vu-field">
        Compare with
        <select
          value={selection.compareWith ?? ""}
          onChange={(e) => {
            props.onSelect({ ...selection, compareWith: e.target.value || null });
          }}
        >
          <option value="">Nothing</option>
          {versions
            .filter((v) => v !== selection.version)
            .map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
        </select>
      </label>
      <label className="vu-field">
        Model
        <select
          value={props.model}
          onChange={(e) => {
            props.onModel(e.target.value);
          }}
        >
          <option value="">All models</option>
          {summary.models.map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </select>
      </label>
      <label className="vu-field">
        Sessions
        <select
          value={props.source}
          onChange={(e) => {
            if (isSource(e.target.value)) props.onSource(e.target.value);
          }}
        >
          {(Object.keys(SOURCE_LABELS) as SourceFilter[]).map((key) => (
            <option key={key} value={key}>
              {SOURCE_LABELS[key]}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}

function Delta(props: {
  readonly pct: number | null;
  readonly flag: Trend | null;
  readonly few: boolean;
}): React.ReactElement {
  const tone = props.few ? "few" : (props.flag ?? "none");
  return (
    <span className={`vu-delta vu-${tone}`} title={props.few ? "Fewer than 5 sessions on one side" : undefined}>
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

export function Tiles({ summary, row, compare }: TilesProps): React.ReactElement {
  const few = compare !== null && Math.min(row.sessions, compare.sessions) < summary.min_sessions_for_trend;
  const tile = (label: string, now: number | null, before: number | null, show: (v: number | null) => string) => {
    const pct = compare ? pctChange(now, before) : null;
    return (
      <div className="vu-tile" key={label}>
        <span className="vu-tile-label">{label}</span>
        <span className="vu-tile-value">{show(now)}</span>
        {compare ? <Delta pct={pct} flag={trend(pct, summary.flag_threshold_pct)} few={few} /> : null}
      </div>
    );
  };
  return (
    <div className="vu-tiles-block">
      <div className="vu-tiles">
        <div className="vu-tile">
          <span className="vu-tile-label">Sessions</span>
          <span className="vu-tile-value">{row.sessions}</span>
          {compare ? <span className="vu-delta vu-none">vs {compare.sessions}</span> : null}
        </div>
        {tile("Tokens / session", row.tokens_per_session, compare?.tokens_per_session ?? null, formatTokens)}
        {tile("Tokens / API call", row.tokens_per_call, compare?.tokens_per_call ?? null, formatTokens)}
        {tile("Cost / session", row.cost_per_session, compare?.cost_per_session ?? null, formatCost)}
        {tile(
          "Cache reads / session",
          row.cache_read_per_session,
          compare?.cache_read_per_session ?? null,
          formatTokens,
        )}
      </div>
      <p className="vu-caption">
        {compare
          ? `${row.version} compared with ${compare.version}${few ? " (few sessions, treat as a hint)" : ""}.`
          : "Pick a version to compare with."}
      </p>
    </div>
  );
}

interface VersionTableProps {
  readonly summary: Summary;
  readonly selected: string;
}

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
                <Delta pct={v.change_pct.tokens_per_session} flag={v.flags.tokens_per_session} few={v.low_sample} />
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
