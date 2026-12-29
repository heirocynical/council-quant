import { describe, expect, it } from "vitest";
import raw from "../generated/dashboard.json";
import type { DashboardPayload } from "../types/dashboard";
import { formatSignedUSD, formatUSD, projectionChartRows } from "./projections";

const projections = (raw as unknown as DashboardPayload).projections;

describe("2027 projections", () => {
  it("formats dollar amounts with signs", () => {
    expect(formatUSD(3940)).toBe("$3,940");
    expect(formatSignedUSD(113.86)).toBe("+$114");
    expect(formatSignedUSD(-253.41)).toBe("−$253");
    expect(formatSignedUSD(0)).toBe("$0");
  });

  it("loads all strategies and SPY with profit above deposits", () => {
    expect(projections.strategies.map((s) => s.key)).toEqual(["poseidon_s3", "s4", "s8", "hades_lowvol", "spy"]);
    for (const s of projections.strategies) {
      expect(s.contributions.total_deposited).toBe(3940);
      expect(s.contributions.final_value - s.contributions.total_deposited).toBeCloseTo(s.contributions.profit, 1);
    }
    const rows = projectionChartRows(projections, "contributions");
    expect(rows).toHaveLength(13);
    expect(rows[12].spy).toBe(projections.strategies[4].contributions.profit);
  });
});
