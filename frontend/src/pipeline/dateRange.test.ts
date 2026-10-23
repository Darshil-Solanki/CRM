import { describe, expect, it } from "vitest";

import { isValidRange, rangeQuery, type DateRange } from "./dateRange";

// Local time, so the expected instants follow whatever time zone the tests run in.
const now = new Date(2026, 9, 29, 15, 30);
const localMidnight = (y: number, m: number, d: number) => new Date(y, m - 1, d).toISOString();
const params = (range: DateRange) =>
  Object.fromEntries(new URLSearchParams(rangeQuery(range, now)));

describe("rangeQuery", () => {
  it("starts a preset at local midnight and includes today", () => {
    expect(params({ preset: "7d", from: "", to: "" })).toEqual({
      created_after: localMidnight(2026, 10, 23),
    });
    expect(params({ preset: "30d", from: "", to: "" })).toEqual({
      created_after: localMidnight(2026, 9, 30),
    });
  });

  it("sends no dates for all time", () => {
    expect(rangeQuery({ preset: "all", from: "", to: "" }, now)).toBe("");
  });

  it("includes both days of a custom range", () => {
    expect(params({ preset: "custom", from: "2026-02-01", to: "2026-02-28" })).toEqual({
      created_after: localMidnight(2026, 2, 1),
      created_before: localMidnight(2026, 3, 1),
    });
  });

  it("allows an open-ended custom range and ignores malformed dates", () => {
    expect(params({ preset: "custom", from: "", to: "2026-02-28" })).toEqual({
      created_before: localMidnight(2026, 3, 1),
    });
    expect(params({ preset: "custom", from: "bad", to: "" })).toEqual({});
  });
});

describe("isValidRange", () => {
  it("rejects a custom range that ends before it starts", () => {
    expect(isValidRange({ preset: "custom", from: "2026-03-01", to: "2026-02-01" })).toBe(false);
    expect(isValidRange({ preset: "custom", from: "2026-02-01", to: "2026-02-01" })).toBe(true);
    expect(isValidRange({ preset: "30d", from: "2026-03-01", to: "2026-02-01" })).toBe(true);
  });
});
