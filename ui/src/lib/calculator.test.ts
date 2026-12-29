import { describe, expect, it } from "vitest";
import {
  compoundPlan, contributionCount, DEFAULT_FORM, drawdownHit, moneyColor, parseForm, percentile,
  seededRandom, simulatePlan, type CalculatorData, type CalculatorPlan,
} from "./calculator";

const plan = (change: Partial<CalculatorPlan> = {}): CalculatorPlan => ({
  initial: 1000, contribution: 0, frequency: "none", months: 12, ...change,
});
const last = <T,>(rows: T[]): T => rows[rows.length - 1];

const asset = {
  id: "asset:SPY", label: "SPY", start: "2016-12-28", end: "2026-12-28", source: "yfinance",
  cagr: 0.1, ann_vol: 0.2, max_drawdown: -0.3,
};
const data: CalculatorData = { requested_start: "2016-12-28", requested_end: "2026-12-28", strategies: [], assets: [asset] };

describe("compounding", () => {
  it.each([-0.2, 0, 0.1, 0.5])("compounds a lump sum at CAGR %s", (cagr) => {
    const rows = compoundPlan(plan({ months: 120 }), cagr);
    expect(rows).toHaveLength(121);
    expect(last(rows).value).toBeCloseTo(1000 * (1 + cagr) ** 10, 6);
    expect(last(rows).profit).toBeCloseTo(last(rows).value - 1000, 6);
    expect(rows[1].value).toBeCloseTo(1000 * (1 + cagr) ** (1 / 12), 6);
  });

  it("handles a total loss at -100%", () => {
    expect(last(compoundPlan(plan(), -1)).value).toBe(0);
  });

  it("rejects invalid plans", () => {
    expect(() => compoundPlan(plan({ initial: -1 }), 0.1)).toThrow();
    expect(() => compoundPlan(plan({ months: 0 }), 0.1)).toThrow();
    expect(() => compoundPlan(plan({ months: 121 }), 0.1)).toThrow();
    expect(() => compoundPlan(plan({ months: 1.5 }), 0.1)).toThrow();
    expect(() => compoundPlan(plan(), NaN)).toThrow();
    expect(() => simulatePlan(plan(), 0.1, -0.1)).toThrow();
  });
});

describe("recurring contributions", () => {
  it("adds monthly contributions at month end and excludes them from profit", () => {
    const rows = compoundPlan(plan({ initial: 40, contribution: 100, frequency: "monthly" }), 0.12);
    const r = 1.12 ** (1 / 12) - 1;
    let expected = 40;
    for (let i = 0; i < 12; i++) expected = expected * (1 + r) + 100;
    expect(rows[1].value).toBeCloseTo(40 * (1 + r) + 100, 8);
    expect(last(rows).value).toBeCloseTo(expected, 8);
    expect(last(rows).deposited).toBe(1240);
    expect(last(rows).profit).toBeCloseTo(expected - 1240, 8);
  });

  it("adds 52 weekly contributions per year", () => {
    const p = plan({ initial: 0, contribution: 25, frequency: "weekly", months: 24 });
    const rows = compoundPlan(p, 0.08);
    let expected = 0;
    for (let i = 0; i < 104; i++) expected = expected * 1.08 ** (1 / 52) + 25;
    expect(contributionCount(1, "weekly")).toBe(4);
    expect(contributionCount(3, "weekly")).toBe(13);
    expect(contributionCount(12, "weekly")).toBe(52);
    expect(last(rows).deposited).toBe(2600);
    expect(last(rows).value).toBeCloseTo(expected, 7);
    expect(rows).toHaveLength(25);
  });

  it("ignores contributions when frequency is none and handles flat returns", () => {
    expect(last(compoundPlan(plan({ contribution: 100, frequency: "none" }), 0)).value).toBe(1000);
    for (const frequency of ["weekly", "monthly"] as const) {
      const end = last(compoundPlan(plan({ contribution: 10, frequency, months: 120 }), 0));
      expect(end.profit).toBeCloseTo(0, 8);
      expect(end.deposited).toBe(1000 + 10 * (frequency === "weekly" ? 520 : 120));
    }
  });
});

describe("seeded Monte Carlo", () => {
  it("produces a deterministic stream and differs by seed", () => {
    const a = seededRandom(42), b = seededRandom(42), c = seededRandom(43);
    const xs = Array.from({ length: 20 }, () => a());
    expect(xs).toEqual(Array.from({ length: 20 }, () => b()));
    expect(xs).not.toEqual(Array.from({ length: 20 }, () => c()));
    expect(xs.every((x) => x >= 0 && x < 1)).toBe(true);
  });

  it("repeats the same paths for the same seed", () => {
    const p = plan({ contribution: 20, frequency: "weekly", months: 6 });
    const a = simulatePlan(p, 0.1, 0.3, 200, 7);
    expect(simulatePlan(p, 0.1, 0.3, 200, 7)).toEqual(a);
    expect(last(simulatePlan(p, 0.1, 0.3, 200, 8).points).p50).not.toBe(last(a.points).p50);
    expect(simulatePlan(plan(), 0.1, 0.2).paths).toBe(1000);
  });

  it("matches compounding when volatility is zero", () => {
    for (const frequency of ["none", "weekly", "monthly"] as const) {
      const p = plan({ initial: 100, contribution: 10, frequency, months: 13 });
      const expected = compoundPlan(p, 0.07);
      const sim = simulatePlan(p, 0.07, 0);
      sim.points.forEach((point, i) => {
        expect(point.p10).toBeCloseTo(expected[i].value, 7);
        expect(point.p50).toBeCloseTo(expected[i].value, 7);
        expect(point.p90).toBeCloseTo(expected[i].value, 7);
      });
      expect(sim.lossProbability).toBe(0);
    }
  });

  it("approximates the analytical lognormal distribution", () => {
    const cagr = 0.08, vol = 0.2, years = 3;
    const sim = simulatePlan(plan({ months: years * 12 }), cagr, vol);
    const end = last(sim.points);
    const theoretical = (z: number) => 1000 * Math.exp(Math.log1p(cagr) * years + vol * Math.sqrt(years) * z);
    expect(Math.abs(end.p10 / theoretical(-1.281551566) - 1)).toBeLessThan(0.08);
    expect(Math.abs(end.p50 / theoretical(0) - 1)).toBeLessThan(0.08);
    expect(Math.abs(end.p90 / theoretical(1.281551566) - 1)).toBeLessThan(0.08);
    // P(loss) = Phi(-log(1.08) * sqrt(3) / 0.2) = Phi(-0.6663) ~= 0.2526.
    expect(Math.abs(sim.lossProbability - 0.2526)).toBeLessThan(0.05);
    for (const p of sim.points) {
      expect(p.p10).toBeLessThanOrEqual(p.p25);
      expect(p.p25).toBeLessThanOrEqual(p.p50);
      expect(p.p50).toBeLessThanOrEqual(p.p75);
      expect(p.p75).toBeLessThanOrEqual(p.p90);
    }
  });

  it("counts losses relative to all deposits", () => {
    const p = plan({ contribution: 100, frequency: "monthly" });
    expect(simulatePlan(p, -0.2, 0, 100).lossProbability).toBe(1);
    expect(simulatePlan(p, 0, 0, 100).lossProbability).toBe(0);
    expect(last(simulatePlan(p, -0.2, 0, 100).points).p50).toBeLessThan(2200);
  });

  it("interpolates percentiles and calculates drawdowns", () => {
    const values = [40, 10, 30, 20];
    expect(percentile(values, 0)).toBe(10);
    expect(percentile(values, 0.5)).toBe(25);
    expect(percentile(values, 1)).toBe(40);
    expect(percentile([5], 0.9)).toBe(5);
    expect(values).toEqual([40, 10, 30, 20]);
    expect(() => percentile([], 0.5)).toThrow();
    expect(drawdownHit(1000, -0.3)).toBe(-300);
    expect(drawdownHit(0, -0.3)).toBe(0);
    expect(moneyColor(1)).toBe("var(--good)");
    expect(moneyColor(-1)).toBe("var(--bad)");
    expect(moneyColor(0)).toBe("var(--text)");
  });
});

describe("form validation", () => {
  const base = { ...DEFAULT_FORM, asset: "asset:SPY" };

  it("accepts the minimum and maximum horizons and contribution-only plans", () => {
    expect(parseForm({ ...base, horizon: "1", horizonUnit: "months" }, data).result?.plan.months).toBe(1);
    expect(parseForm({ ...base, horizon: "10", horizonUnit: "years" }, data).result?.plan.months).toBe(120);
    expect(parseForm({ ...base, horizon: "1.5", horizonUnit: "years" }, data).result?.plan.months).toBe(18);
    expect(parseForm({ ...base, initial: "0" }, data).result?.plan.initial).toBe(0);
    expect(parseForm({ ...base, frequency: "none", contribution: "" }, data).result?.plan.contribution).toBe(0);
  });

  it.each([
    ["initial", ""], ["initial", "-1"], ["initial", "Infinity"], ["initial", "100000001"],
    ["contribution", "-5"], ["contribution", "0"], ["frequency", "daily"],
    ["horizon", "0"], ["horizon", "11"], ["horizon", "1.01"], ["asset", "unknown"],
  ] as const)("rejects %s = %s", (key, value) => {
    const parsed = parseForm({ ...base, [key]: value }, data);
    expect(parsed.result).toBeNull();
    expect(parsed.errors[key]).toBeTruthy();
  });

  it("validates and converts custom asset assumptions", () => {
    const custom = {
      ...base, asset: "custom", customName: "  My fund ", customReturn: "-5",
      customVolatility: "25", customDrawdown: "40",
    };
    expect(parseForm(custom, data).result?.asset).toMatchObject({
      label: "My fund", cagr: -0.05, ann_vol: 0.25, max_drawdown: -0.4,
    });
    const bad = parseForm({
      ...custom, customName: " ", customReturn: "-100", customVolatility: "-1", customDrawdown: "101",
    }, data);
    expect(Object.keys(bad.errors).sort()).toEqual(
      ["customDrawdown", "customName", "customReturn", "customVolatility"].sort(),
    );
    expect(parseForm({ ...base, initial: "0", frequency: "none" }, data).errors.initial).toBeTruthy();
  });
});
