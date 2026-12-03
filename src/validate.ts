/** Runtime checks for API responses: never trust a payload's shape, report the offending path. */

export type Obj = Record<string, unknown>;

export class ResponseError extends Error {
  constructor(path: string, expected: string) {
    super(`unexpected response: ${path} is not ${expected}`);
    this.name = "ResponseError";
  }
}

export function obj(value: unknown, path: string): Obj {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new ResponseError(path, "an object");
  }
  return value as Obj;
}

export function num(o: Obj, key: string, path: string): number {
  const value = o[key];
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new ResponseError(`${path}.${key}`, "a number");
  }
  return value;
}

export function numOrNull(o: Obj, key: string, path: string): number | null {
  return o[key] === null ? null : num(o, key, path);
}

export function str(o: Obj, key: string, path: string): string {
  const value = o[key];
  if (typeof value !== "string") throw new ResponseError(`${path}.${key}`, "a string");
  return value;
}

export function strOrNull(o: Obj, key: string, path: string): string | null {
  return o[key] === null ? null : str(o, key, path);
}

export function bool(o: Obj, key: string, path: string): boolean {
  const value = o[key];
  if (typeof value !== "boolean") throw new ResponseError(`${path}.${key}`, "a boolean");
  return value;
}

export function list(o: Obj, key: string, path: string): unknown[] {
  const value = o[key];
  if (!Array.isArray(value)) throw new ResponseError(`${path}.${key}`, "a list");
  return value;
}
