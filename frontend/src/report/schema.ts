// A small validator for the JSON Schema subset that contracts/report.schema.json uses:
// type, required, properties, additionalProperties (false or a schema), propertyNames.pattern, items, pattern,
// enum, const, anyOf, minimum, maximum. It reads the committed contract so the contract has one source of truth.

import { encodeCanonical } from "./canonical.ts";
import { ReportError } from "./types.ts";

export interface Schema {
  type?: string;
  required?: string[];
  properties?: Record<string, Schema>;
  additionalProperties?: false | Schema;
  propertyNames?: { pattern?: string };
  items?: Schema;
  pattern?: string;
  enum?: unknown[];
  const?: unknown;
  anyOf?: Schema[];
  minimum?: number;
  maximum?: number;
}

function ptr(parent: string, key: string | number): string {
  return parent + "/" + String(key).replace(/~/g, "~0").replace(/\//g, "~1");
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

export function validateSchema(v: unknown, s: Schema, path: string): void {
  if (s.anyOf) {
    let last: ReportError | null = null;
    for (const option of s.anyOf) {
      try {
        validateSchema(v, option, path);
        return;
      } catch (e) {
        if (!(e instanceof ReportError)) throw e;
        last = e;
      }
    }
    throw new ReportError(last ? last.path : path, last ? last.reason : "no alternative matched");
  }
  if ("const" in s) {
    if (encodeCanonical(v) !== encodeCanonical(s.const)) throw new ReportError(path, "does not equal the fixed value");
    return;
  }
  if (s.enum) {
    if (!s.enum.includes(v)) throw new ReportError(path, `must be one of ${s.enum.join(", ")}`);
    return;
  }
  switch (s.type) {
    case "object": {
      if (!isObject(v)) throw new ReportError(path, "expected an object");
      for (const k of s.required ?? []) {
        if (!Object.prototype.hasOwnProperty.call(v, k)) throw new ReportError(ptr(path, k), "missing required field");
      }
      for (const k of Object.keys(v)) {
        const prop = s.properties?.[k];
        if (prop) validateSchema(v[k], prop, ptr(path, k));
        else if (s.additionalProperties === false) throw new ReportError(ptr(path, k), "unknown field");
        else {
          if (s.propertyNames?.pattern && !new RegExp(s.propertyNames.pattern).test(k)) {
            throw new ReportError(ptr(path, k), "key does not match the required pattern");
          }
          if (s.additionalProperties) validateSchema(v[k], s.additionalProperties, ptr(path, k));
        }
      }
      return;
    }
    case "array": {
      if (!Array.isArray(v)) throw new ReportError(path, "expected a list");
      if (s.items) v.forEach((item, i) => validateSchema(item, s.items!, ptr(path, i)));
      return;
    }
    case "string": {
      if (typeof v !== "string") throw new ReportError(path, "expected a string");
      if (s.pattern && !new RegExp(s.pattern).test(v)) throw new ReportError(path, "does not match the required pattern");
      return;
    }
    case "integer": {
      if (typeof v !== "number" || !Number.isInteger(v)) throw new ReportError(path, "expected an integer");
      if ((s.minimum !== undefined && v < s.minimum) || (s.maximum !== undefined && v > s.maximum)) throw new ReportError(path, "integer out of range");
      return;
    }
    case "boolean":
      if (typeof v !== "boolean") throw new ReportError(path, "expected a boolean");
      return;
    case "null":
      if (v !== null) throw new ReportError(path, "expected null");
      return;
    case undefined:
      return; // {} accepts any value
    default:
      throw new ReportError(path, `unsupported schema type ${s.type}`);
  }
}
