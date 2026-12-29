export type Frequency = "none" | "weekly" | "monthly";

export interface CalculatorAsset {
  id: string;
  label: string;
  start: string | null;
  end: string | null;
  source: string;
  cagr: number;
  ann_vol: number;
  max_drawdown: number;
}

export interface CalculatorData {
  requested_start: string;
  requested_end: string;
  strategies: CalculatorAsset[];
  assets: CalculatorAsset[];
}

export interface CalculatorPlan {
  initial: number;
  contribution: number;
  frequency: Frequency;
  months: number;
}

export interface CalculatorPoint {
  month: number;
  value: number;
  deposited: number;
  profit: number;
}

export interface FanPoint {
  month: number;
  expected: number;
  deposited: number;
  p10: number;
  p25: number;
  p50: number;
  p75: number;
  p90: number;
}

export interface Simulation {
  points: FanPoint[];
  lossProbability: number;
  paths: number;
  seed: number;
}

export const DEFAULT_PATHS = 1000;
export const DEFAULT_SEED = 2027;

export function contributionCount(month: number, frequency: Frequency): number {
  if (frequency === "none") return 0;
  const count = frequency === "weekly" ? (month * 52) / 12 : month;
  return Math.floor(count + 1e-9);
}

export function validatePlan(plan: CalculatorPlan, cagr: number, volatility = 0): void {
  for (const [name, value] of [["initial", plan.initial], ["contribution", plan.contribution]] as const) {
    if (!Number.isFinite(value) || value < 0) throw new Error(name + " must be a non-negative finite number");
  }
  if (!["none", "weekly", "monthly"].includes(plan.frequency)) throw new Error("invalid contribution frequency");
  if (!Number.isInteger(plan.months) || plan.months < 1 || plan.months > 120) {
    throw new Error("horizon must be a whole number of months from 1 to 120");
  }
  if (!Number.isFinite(cagr) || cagr < -1) throw new Error("annual return must be finite and at least -100%");
  if (!Number.isFinite(volatility) || volatility < 0) throw new Error("volatility must be non-negative and finite");
}

interface Step {
  month: number;
  dt: number;
  deposit: number;
  checkpoint: boolean;
}

function timeline(plan: CalculatorPlan): Step[] {
  const times: number[] = [];
  for (let m = 1; m <= plan.months; m++) times.push(m);
  if (plan.frequency === "weekly") {
    const weeks = contributionCount(plan.months, "weekly");
    for (let w = 1; w <= weeks; w++) times.push((w * 12) / 52);
  }
  times.sort((a, b) => a - b);
  const steps: Step[] = [];
  let previous = 0;
  let previousCount = 0;
  for (const month of times) {
    if (month - previous < 1e-9) continue;
    const count = contributionCount(month, plan.frequency);
    steps.push({
      month,
      dt: (month - previous) / 12,
      deposit: (count - previousCount) * plan.contribution,
      checkpoint: Math.abs(month - Math.round(month)) < 1e-9,
    });
    previous = month;
    previousCount = count;
  }
  return steps;
}

/** Grow the balance continuously at the CAGR and add contributions at the end of each period. */
export function compoundPlan(plan: CalculatorPlan, cagr: number): CalculatorPoint[] {
  validatePlan(plan, cagr);
  let value = plan.initial;
  let deposited = plan.initial;
  const points: CalculatorPoint[] = [{ month: 0, value, deposited, profit: 0 }];
  for (const step of timeline(plan)) {
    value = value * Math.pow(1 + cagr, step.dt) + step.deposit;
    deposited += step.deposit;
    if (step.checkpoint) {
      points.push({ month: Math.round(step.month), value, deposited, profit: value - deposited });
    }
  }
  return points;
}

/** Mulberry32 pseudo-random generator. */
export function seededRandom(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Linearly interpolated percentile; does not mutate the input. */
export function percentile(values: ArrayLike<number>, p: number): number {
  if (values.length === 0) throw new Error("percentile needs at least one value");
  if (!Number.isFinite(p) || p < 0 || p > 1) throw new Error("percentile must be between 0 and 1");
  return sortedPercentile(Float64Array.from(values).sort(), p);
}

function sortedPercentile(sorted: Float64Array, p: number): number {
  const index = (sorted.length - 1) * p;
  const lo = Math.floor(index);
  const hi = Math.ceil(index);
  if (lo === hi) return sorted[lo];
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (index - lo);
}

/**
 * Lognormal simulation in which the CAGR sets median price growth:
 * log growth = log(1 + CAGR) * dt + volatility * sqrt(dt) * z.
 */
export function simulatePlan(
  plan: CalculatorPlan,
  cagr: number,
  volatility: number,
  paths = DEFAULT_PATHS,
  seed = DEFAULT_SEED,
  expected: CalculatorPoint[] = compoundPlan(plan, cagr),
): Simulation {
  validatePlan(plan, cagr, volatility);
  if (!Number.isInteger(paths) || paths < 1) throw new Error("paths must be a positive integer");
  const steps = timeline(plan);
  const checkpoints = steps.map((s) => (s.checkpoint ? new Float64Array(paths) : null));
  const logMean = steps.map((s) => (cagr === -1 ? -Infinity : Math.log1p(cagr) * s.dt));
  const logSd = steps.map((s) => volatility * Math.sqrt(s.dt));
  const random = seededRandom(seed);
  let spare: number | null = null;

  const normal = (): number => {
    if (spare !== null) {
      const z = spare;
      spare = null;
      return z;
    }
    const u = 1 - random();
    const v = random();
    const radius = Math.sqrt(-2 * Math.log(u));
    const angle = 2 * Math.PI * v;
    spare = radius * Math.sin(angle);
    return radius * Math.cos(angle);
  };

  for (let path = 0; path < paths; path++) {
    let value = plan.initial;
    for (let i = 0; i < steps.length; i++) {
      const growth = Math.exp(logMean[i] + logSd[i] * normal());
      value = value * growth + steps[i].deposit;
      const checkpoint = checkpoints[i];
      if (checkpoint) {
        if (!Number.isFinite(value)) throw new Error("The projection is too large to calculate. Use smaller assumptions.");
        checkpoint[path] = value;
      }
    }
  }

  const points: FanPoint[] = [{
    month: 0, expected: plan.initial, deposited: plan.initial,
    p10: plan.initial, p25: plan.initial, p50: plan.initial, p75: plan.initial, p90: plan.initial,
  }];
  const total = expected[expected.length - 1].deposited;
  let losses = 0;
  let month = 0;
  checkpoints.forEach((values, i) => {
    if (!values) return;
    month++;
    if (i === steps.length - 1) {
      const tolerance = 1e-8 * Math.max(1, total);
      for (const v of values) if (v < total - tolerance) losses++;
    }
    values.sort();
    const base = expected[month];
    if (!Number.isFinite(base.value)) throw new Error("The projection is too large to calculate. Use smaller assumptions.");
    points.push({
      month,
      expected: base.value,
      deposited: base.deposited,
      p10: sortedPercentile(values, 0.1),
      p25: sortedPercentile(values, 0.25),
      p50: sortedPercentile(values, 0.5),
      p75: sortedPercentile(values, 0.75),
      p90: sortedPercentile(values, 0.9),
    });
  });
  return { points, lossProbability: losses / paths, paths, seed };
}

export function drawdownHit(balance: number, maxDrawdown: number): number {
  if (!Number.isFinite(balance) || balance < 0) throw new Error("invalid balance");
  if (!Number.isFinite(maxDrawdown) || maxDrawdown < -1 || maxDrawdown > 0) throw new Error("invalid drawdown");
  const hit = balance * maxDrawdown;
  return hit === 0 ? 0 : hit;
}

export interface CalculatorForm {
  initial: string;
  contribution: string;
  frequency: string;
  horizon: string;
  horizonUnit: "months" | "years";
  asset: string;
  customName: string;
  customReturn: string;
  customVolatility: string;
  customDrawdown: string;
}

export type FormErrors = Partial<Record<keyof CalculatorForm, string>>;

export const DEFAULT_FORM: CalculatorForm = {
  initial: "1000",
  contribution: "50",
  frequency: "weekly",
  horizon: "5",
  horizonUnit: "years",
  asset: "strategy:spy",
  customName: "",
  customReturn: "",
  customVolatility: "",
  customDrawdown: "",
};

export interface ValidatedForm {
  errors: FormErrors;
  result: { plan: CalculatorPlan; asset: CalculatorAsset } | null;
}

export function parseForm(form: CalculatorForm, data: CalculatorData): ValidatedForm {
  const errors: FormErrors = {};

  const number = (
    key: keyof CalculatorForm,
    min: number,
    max: number,
    message: string,
    exclusiveMin = false,
  ): number => {
    const raw = form[key].trim();
    const validSyntax = raw !== "" && /^(?:[+]|[-])?[0-9]*[.]?[0-9]+(?:[eE](?:[+]|[-])?[0-9]+)?$/.test(raw);
    const value = validSyntax ? Number(raw) : NaN;
    if (!Number.isFinite(value) || value < min || value > max || (exclusiveMin && value === min)) {
      errors[key] = message;
      return NaN;
    }
    return value;
  };

  const initial = number("initial", 0, 100_000_000, "Enter a starting amount from $0 to $100,000,000.");
  let contribution = 0;
  if (!["none", "weekly", "monthly"].includes(form.frequency)) {
    errors.frequency = "Choose none, weekly or monthly.";
  } else if (form.frequency !== "none") {
    contribution = number(
      "contribution", 0, 1_000_000, "Enter a contribution greater than $0 and no more than $1,000,000.", true,
    );
  }
  const years = form.horizonUnit === "years";
  const horizon = number(
    "horizon", years ? 1 / 12 - 1e-12 : 1, years ? 10 : 120,
    years ? "Enter a horizon from 1/12 of a year to 10 years, in whole months." :
      "Enter a whole number of months from 1 to 120.",
  );
  const scaled = years ? horizon * 12 : horizon;
  const months = Math.round(scaled);
  if (!errors.horizon && Math.abs(scaled - months) > 1e-7) {
    errors.horizon = "The horizon must equal a whole number of months, such as 1.5 years.";
  }
  if (!errors.initial && !errors.contribution && initial === 0 && contribution === 0) {
    errors.initial = "Enter a starting amount greater than $0 or add recurring contributions.";
  }

  let asset: CalculatorAsset | undefined;
  if (form.asset === "custom") {
    const name = form.customName.trim();
    if (!name || name.length > 60) errors.customName = "Enter an asset name of 1 to 60 characters.";
    const ret = number("customReturn", -100, 500, "Enter an annual return greater than -100% and up to 500%.", true);
    const vol = number("customVolatility", 0, 300, "Enter an annual volatility from 0% to 300%.");
    const dd = number("customDrawdown", 0, 100, "Enter a worst drawdown from 0% to 100%, as a positive number.");
    asset = {
      id: "custom", label: name, start: null, end: null, source: "Your assumptions",
      cagr: ret / 100, ann_vol: vol / 100, max_drawdown: dd === 0 ? 0 : -dd / 100,
    };
  } else {
    asset = [...data.strategies, ...data.assets].find((a) => a.id === form.asset);
    if (!asset) errors.asset = "Choose an asset or strategy.";
  }

  if (Object.keys(errors).length || !asset) return { errors, result: null };
  return {
    errors,
    result: {
      plan: { initial, contribution, frequency: form.frequency as Frequency, months },
      asset,
    },
  };
}

export function money(value: number): string {
  const rounded = Math.round(Math.abs(value) * 100) / 100;
  const sign = value < 0 && rounded !== 0 ? "−" : "";
  const abs = Math.abs(rounded);
  if (abs >= 1e15) {
    return sign + "$" + abs.toLocaleString("en-US", { notation: "scientific", maximumFractionDigits: 2 });
  }
  if (abs >= 1e9) {
    return sign + "$" + abs.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 2 });
  }
  return sign + "$" + abs.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function signedMoney(value: number): string {
  return (Math.round(value * 100) / 100 > 0 ? "+" : "") + money(value);
}

export function moneyColor(value: number): string {
  const rounded = Math.round(value * 100) / 100;
  return rounded > 0 ? "var(--good)" : rounded < 0 ? "var(--bad)" : "var(--text)";
}

export function horizonLabel(months: number): string {
  if (months === 0) return "Start";
  const y = Math.floor(months / 12);
  const m = months % 12;
  const parts: string[] = [];
  if (y) parts.push(y + (y === 1 ? " year" : " years"));
  if (m) parts.push(m + (m === 1 ? " month" : " months"));
  return parts.join(" ");
}
