import { describe, expect, it } from "vitest";
import {
  buildAlignedChartData,
  formatInt,
  formatMultiple,
  formatNum,
  formatPct,
  getRangeStartDate,
  getSecondaryDsr,
  parseBoldSegments,
} from "./format";
import type { SeriesData, StrategyRecord } from "../types/dashboard";

describe("formatting helpers", () => {
  it("formats percentages, numbers, integers and multiples", () => {
    expect(formatPct(0.1234)).toBe("12.34%");
    expect(formatPct(0.1234, 1)).toBe("12.3%");
    expect(formatPct(-0.246, 2)).toBe("-24.60%");
    expect(formatPct(null)).toBe("–");
    expect(formatPct(Number.NaN)).toBe("–");

    expect(formatNum(1.234)).toBe("1.23");
    expect(formatNum(undefined)).toBe("–");

    expect(formatInt(1234.4)).toBe("1234");
    expect(formatInt(null)).toBe("–");

    expect(formatMultiple(2.345)).toBe("2.35×");
    expect(formatMultiple(12.34)).toBe("12.34×");
    expect(formatMultiple(null)).toBe("–");
  });

  it("extracts secondary DSR (trial variance or realistic trials)", () => {
    expect(getSecondaryDsr({ dsr_trial_variance: 0.42 })).toBe(0.42);
    expect(getSecondaryDsr({ dsr_realistic_trials: 0.31 })).toBe(0.31);
    expect(getSecondaryDsr({})).toBeUndefined();
  });

  it("parses markdown bold segments safely", () => {
    expect(parseBoldSegments("Plain **bold** text")).toEqual([
      { text: "Plain ", bold: false },
      { text: "bold", bold: true },
      { text: " text", bold: false },
    ]);
  });
});

describe("chart alignment and rebasing", () => {
  const s1: StrategyRecord = {
    key: "s1",
    name: "Strat 1",
    status: "research",
    researcher: "Zeus",
    summary: "",
    color: "#5b9cff",
    series_key: "s1",
    metrics: {},
  };
  const spy: StrategyRecord = {
    key: "spy",
    name: "SPY",
    status: "research",
    researcher: "Benchmark",
    summary: "",
    color: "#e2e8f0",
    series_key: "spy",
    metrics: {},
  };
  const series: Record<string, SeriesData> = {
    s1: {
      dates: ["2015-01-02", "2020-01-03", "2020-03-20"],
      equity: [2.0, 4.0, 3.0],
      drawdown: [0, 0, -0.25],
      drawdown_min: [0, -0.02, -0.28],
    },
    spy: {
      dates: ["2006-01-06", "2015-01-02", "2020-01-03", "2020-03-20"],
      equity: [1.0, 2.0, 3.0, 2.1],
      drawdown: [0, 0, 0, -0.3],
      drawdown_min: [0, 0, 0, -0.33],
    },
  };

  it("computes common, oos, and full start dates", () => {
    expect(getRangeStartDate(series, "common", "2020-01-01")).toBe("2015-01-02");
    expect(getRangeStartDate(series, "oos", "2020-01-01")).toBe("2020-01-01");
    expect(getRangeStartDate(series, "full", "2020-01-01")).toBeNull();
  });

  it("rebases equity in common and oos views and preserves nulls in full view", () => {
    const common = buildAlignedChartData([s1, spy], series, "common", "2020-01-01", "equity");
    expect(common.rows[0]).toMatchObject({ date: "2015-01-02", s1: 1, spy: 1 });
    expect(common.rows[2]).toMatchObject({ date: "2020-03-20", s1: 1.5, spy: 1.05 });

    const full = buildAlignedChartData([s1, spy], series, "full", "2020-01-01", "equity");
    expect(full.rows[0]).toMatchObject({ date: "2006-01-06", s1: null, spy: 1 });

    const dd = buildAlignedChartData([s1, spy], series, "oos", "2020-01-01", "drawdown");
    expect(dd.rows[1].s1).toBeCloseTo(-28, 5);
    expect(dd.stats.find((x) => x.key === "spy")?.troughDate).toBe("2020-03-20");
  });
});
