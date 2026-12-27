/**
 * Runtime checks for API responses: never trust a payload's shape. Each check returns a result, a value or a message
 * that names the offending path; the first fault, in the order the checks run, is the one reported.
 */

export type Obj = Readonly<Record<string, unknown>>;

export type Result<T> = { readonly ok: true; readonly value: T } | { readonly ok: false; readonly error: string };

type Results<T> = { readonly [K in keyof T]: Result<T[K]> };

type Failure = Extract<Result<never>, { readonly ok: false }>;

const failed = (result: Result<unknown>): result is Failure => !result.ok;

/** A check that passed, with its value. */
export function ok<T>(value: T): Result<T> {
  return { ok: true, value };
}

/** A check that failed: `path` is not what was expected, such as "a number". */
export function fault(path: string, expected: string): Result<never> {
  return { ok: false, error: `unexpected response: ${path} is not ${expected}` };
}

/** The values of a record of results, or the first error in the record's order. */
export function record<T extends object>(results: Results<T>): Result<T> {
  const entries = Object.entries(results) as readonly (readonly [string, Result<unknown>])[];
  const failure = entries.map(([, result]) => result).find(failed);
  if (failure !== undefined) return failure;
  return ok(Object.fromEntries(entries.flatMap(([key, result]) => (result.ok ? [[key, result.value]] : []))) as T);
}

/** The next check on a value that passed, or the error of the one that did not. */
export function andThen<T, U>(result: Result<T>, next: (value: T) => Result<U>): Result<U> {
  return result.ok ? next(result.value) : result;
}

/** Each item parsed, or the first error in the items' order. */
export function each<I, T>(items: readonly I[], parse: (item: I, index: number) => Result<T>): Result<T[]> {
  const results = items.map(parse);
  const failure = results.find(failed);
  if (failure !== undefined) return failure;
  return ok(results.flatMap((result) => (result.ok ? [result.value] : [])));
}

/** The value as an object: neither null nor a list. */
export function obj(value: unknown, path: string): Result<Obj> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return fault(path, "an object");
  return ok(value as Obj);
}

/** The finite number under `key` of `object`; a fault's message names `path.key`, here and in the checks below. */
export function num(object: Obj, key: string, path: string): Result<number> {
  const value = object[key];
  if (typeof value !== "number" || !Number.isFinite(value)) return fault(`${path}.${key}`, "a number");
  return ok(value);
}

/** Like `num`, but null passes; a missing key does not. */
export function numOrNull(object: Obj, key: string, path: string): Result<number | null> {
  return object[key] === null ? ok(null) : num(object, key, path);
}

/** The string under `key`. */
export function str(object: Obj, key: string, path: string): Result<string> {
  const value = object[key];
  return typeof value === "string" ? ok(value) : fault(`${path}.${key}`, "a string");
}

/** Like `str`, but null passes; a missing key does not. */
export function strOrNull(object: Obj, key: string, path: string): Result<string | null> {
  return object[key] === null ? ok(null) : str(object, key, path);
}

/** The boolean under `key`. */
export function bool(object: Obj, key: string, path: string): Result<boolean> {
  const value = object[key];
  return typeof value === "boolean" ? ok(value) : fault(`${path}.${key}`, "a boolean");
}

/** The list under `key`; its items are still unchecked. */
export function list(object: Obj, key: string, path: string): Result<readonly unknown[]> {
  const value = object[key];
  return Array.isArray(value) ? ok(value) : fault(`${path}.${key}`, "a list");
}

/** The items of one of the response's lists, each parsed under its own path, such as `versions[0]`. */
export function items<T>(
  response: Obj,
  key: string,
  parse: (raw: unknown, path: string) => Result<T>,
): Result<readonly T[]> {
  return andThen(list(response, key, "response"), (rows) => each(rows, (row, index) => parse(row, `${key}[${index}]`)));
}
