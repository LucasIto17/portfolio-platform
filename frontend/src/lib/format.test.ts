import { describe, expect, it } from "vitest";
import { formatCurrency, formatPercent, qualityLabel } from "./format";

describe("formatPercent", () => {
  it("formats a fraction as a percentage string", () => {
    expect(formatPercent(0.1234)).toBe("12.34%");
  });

  it("returns an em dash for null/undefined", () => {
    expect(formatPercent(null)).toBe("—");
    expect(formatPercent(undefined)).toBe("—");
  });

  it("handles negative values", () => {
    expect(formatPercent(-0.05)).toBe("-5.00%");
  });
});

describe("formatCurrency", () => {
  it("formats a numeric string with the given currency", () => {
    expect(formatCurrency("1234.5", "USD")).toContain("1,234.50");
  });

  it("returns an em dash for null", () => {
    expect(formatCurrency(null)).toBe("—");
  });

  it("returns an em dash for a non-numeric string", () => {
    expect(formatCurrency("not-a-number")).toBe("—");
  });
});

describe("qualityLabel", () => {
  it("maps known statuses to display labels", () => {
    expect(qualityLabel("valid")).toBe("Valid");
    expect(qualityLabel("stale")).toBe("Stale");
  });

  it("falls back to the raw value for unknown statuses", () => {
    expect(qualityLabel("mystery")).toBe("mystery");
  });
});
