// Date range for the pipeline board, so it loads only recent orders instead of all.
// Days are the browser's local days; the API gets exact instants (ISO 8601, UTC).

export type RangePreset = "7d" | "30d" | "90d" | "all" | "custom";

export interface DateRange {
  preset: RangePreset;
  // "YYYY-MM-DD" from <input type="date">, used only by the custom preset.
  from: string;
  to: string;
}

export const RANGE_PRESETS: { value: RangePreset; label: string }[] = [
  { value: "7d", label: "Last 7 days" },
  { value: "30d", label: "Last 30 days" },
  { value: "90d", label: "Last 90 days" },
  { value: "all", label: "All time" },
  { value: "custom", label: "Custom range" },
];

const PRESET_DAYS: Partial<Record<RangePreset, number>> = { "7d": 7, "30d": 30, "90d": 90 };

export const DEFAULT_RANGE: DateRange = { preset: "30d", from: "", to: "" };

function startOfLocalDay(date: Date, addDays = 0): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + addDays);
}

function parseLocalDate(value: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  return new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
}

// Query string for GET /orders/: created_after is inclusive, created_before exclusive.
// "Last 7 days" includes today. A custom range includes both of its days; either end
// may be left empty.
export function rangeQuery(range: DateRange, now: Date = new Date()): string {
  const params = new URLSearchParams();
  const days = PRESET_DAYS[range.preset];
  if (days !== undefined) {
    params.set("created_after", startOfLocalDay(now, 1 - days).toISOString());
  } else if (range.preset === "custom") {
    const from = parseLocalDate(range.from);
    const to = parseLocalDate(range.to);
    if (from) params.set("created_after", from.toISOString());
    if (to) params.set("created_before", startOfLocalDay(to, 1).toISOString());
  }
  return params.toString();
}

// A custom range whose start is after its end would match nothing.
export function isValidRange(range: DateRange): boolean {
  return range.preset !== "custom" || !range.from || !range.to || range.from <= range.to;
}
