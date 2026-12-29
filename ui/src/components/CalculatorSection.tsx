import { useDeferredValue, useMemo, useState, type KeyboardEvent, type ReactNode } from "react";
import {
  Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  compoundPlan, contributionCount, DEFAULT_FORM, drawdownHit, horizonLabel, money, moneyColor,
  parseForm, signedMoney, simulatePlan, type CalculatorData, type CalculatorForm,
} from "../lib/calculator";
import { formatPct } from "../lib/format";
import { seriesColorForTheme, type Theme } from "../lib/theme";
import { SectionHeader } from "./ui/Primitives";

type FieldKey = keyof CalculatorForm;

function compactUSD(v: number): string {
  return "$" + v.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });
}

function Profit({ value }: { value: number }) {
  return <span className="font-mono-num font-semibold" style={{ color: moneyColor(value) }}>{signedMoney(value)}</span>;
}

export function CalculatorSection({
  data,
  theme,
  onAnnounce,
}: {
  data: CalculatorData;
  theme: Theme;
  onAnnounce: (msg: string) => void;
}) {
  const [form, setForm] = useState<CalculatorForm>(DEFAULT_FORM);
  const [touched, setTouched] = useState<Partial<Record<FieldKey, boolean>>>({});
  const [submitted, setSubmitted] = useState(false);
  const [scrub, setScrub] = useState<number | null>(null);
  const deferred = useDeferredValue(form);

  const parsed = useMemo(() => parseForm(form, data), [form, data]);
  const calculation = useMemo(() => {
    const input = parseForm(deferred, data).result;
    if (!input) return { result: null, error: null };
    try {
      const expected = compoundPlan(input.plan, input.asset.cagr);
      const simulation = simulatePlan(input.plan, input.asset.cagr, input.asset.ann_vol, undefined, undefined, expected);
      return { result: { ...input, expected: expected[expected.length - 1], simulation }, error: null };
    } catch (e) {
      return { result: null, error: e instanceof Error ? e.message : "Could not calculate this projection." };
    }
  }, [deferred, data]);

  const result = parsed.result ? calculation.result : null;
  const light = theme === "light";
  const axisTick = light ? "#475569" : "#9fb0c8";
  const grid = light ? "#d4dce8" : "#1f2c44";
  const medianColor = light ? "#0f766e" : "#5eead4";
  const bandColor = seriesColorForTheme("#a78bfa", theme);
  const expectedColor = light ? "#1d4ed8" : "#60a5fa";
  const depositColor = light ? "#475569" : "#c5d1e3";

  const rows = useMemo(
    () => (result?.simulation.points ?? []).map((p) => ({
      ...p,
      outer: [p.p10, p.p90] as [number, number],
      inner: [p.p25, p.p75] as [number, number],
    })),
    [result],
  );

  const set = (key: FieldKey, value: string) => {
    setForm((f) => ({ ...f, [key]: value }));
    setScrub(null);
  };

  const errorFor = (key: FieldKey): string | undefined => {
    const error = parsed.errors[key];
    if (!error) return undefined;
    if (submitted || touched[key]) return error;
    return undefined;
  };

  const a11y = (key: FieldKey, hint?: string) => {
    const error = errorFor(key);
    const described = [hint ? "calc-" + key + "-hint" : "", error ? "calc-" + key + "-error" : ""].filter(Boolean).join(" ");
    return {
      id: "calc-" + key,
      name: key,
      value: form[key],
      "aria-invalid": error ? true : undefined,
      "aria-describedby": described || undefined,
      className: "cq-input",
      onChange: (e: { target: { value: string } }) => set(key, e.target.value),
      onBlur: () => setTouched((t) => ({ ...t, [key]: true })),
    };
  };

  function field(key: FieldKey, label: string, control: ReactNode, hint?: string, className = "") {
    const error = errorFor(key);
    return (
      <div className={"min-w-0 " + className}>
        <label htmlFor={"calc-" + key} className="mb-1.5 block text-[13px] font-medium" style={{ color: "var(--text)" }}>
          {label}
        </label>
        {control}
        {hint && <p id={"calc-" + key + "-hint"} className="mt-1 mb-0 text-xs" style={{ color: "var(--muted)" }}>{hint}</p>}
        {error && <p id={"calc-" + key + "-error"} className="mt-1 mb-0 text-xs font-medium" style={{ color: "var(--bad)" }}>{error}</p>}
      </div>
    );
  }

  const numeric = (key: FieldKey, label: string, opts: { min?: number; max?: number; hint?: string } = {}) =>
    field(key, label, (
      <input
        {...a11y(key, opts.hint)}
        type="number"
        inputMode={key === "customReturn" ? "text" : "decimal"}
        step="any"
        min={opts.min}
        max={opts.max}
        required
      />
    ), opts.hint);

  const selectedAsset = form.asset === "custom"
    ? parsed.result?.asset
    : [...data.strategies, ...data.assets].find((a) => a.id === form.asset);

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (!rows.length) return;
    const last = rows.length - 1;
    let next: number | null;
    switch (e.key) {
      case "ArrowRight":
        next = scrub === null ? 0 : Math.min(last, scrub + 1);
        break;
      case "ArrowLeft":
        next = scrub === null ? last : Math.max(0, Math.min(last, scrub - 1));
        break;
      case "Home":
        next = 0;
        break;
      case "End":
        next = last;
        break;
      case "Escape":
        next = null;
        break;
      default:
        return;
    }
    e.preventDefault();
    setScrub(next);
  };

  const selected = scrub !== null ? rows[scrub] : undefined;
  const end = result ? result.simulation.points[result.simulation.points.length - 1] : null;
  const months = result?.plan.months ?? 12;
  const tickStep = months <= 6 ? 1 : months <= 12 ? 2 : months <= 24 ? 6 : months <= 60 ? 12 : 24;
  const ticks: number[] = [];
  for (let m = 0; m <= months; m += tickStep) ticks.push(m);

  const cases = result && end ? [
    { key: "expected", label: "Expected (compounded CAGR)", value: result.expected.value },
    { key: "p10", label: "Bad case (10th percentile)", value: end.p10 },
    { key: "p50", label: "Median (50th percentile)", value: end.p50 },
    { key: "p90", label: "Good case (90th percentile)", value: end.p90 },
  ] : [];

  return (
    <section id="calculator" aria-labelledby="calculator-title" style={{ paddingTop: "var(--space-section)" }} className="pb-2">
      <div className="mx-auto w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
        <SectionHeader
          eyebrow="Interactive projection"
          titleId="calculator-title"
          title="Project your own earnings"
          subtitle="Choose an amount, contribution schedule and asset or strategy to compare hypothetical profit and loss. All calculations run in your browser."
        />

        <aside
          aria-label="Calculator disclaimer"
          className="mb-4 rounded-xl border p-4 text-[14px] leading-relaxed"
          style={{ backgroundColor: "var(--warn-bg)", borderColor: "var(--warn-border)", color: "var(--text)" }}
        >
          <p className="m-0">
            <strong style={{ color: "var(--warn)" }}>Hypothetical projection based on past data, not a promise.</strong>{" "}
            You can lose money, and future losses can be larger than any shown here. Preset assets were chosen
            from well-known assets and are mostly survivorship-biased winners; their past returns are unlikely
            to repeat. <strong>Research only, not financial advice.</strong>
          </p>
        </aside>

        <div className="grid gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <article className="cq-card min-w-0 p-4 sm:p-5">
            <h3 className="m-0 mb-4 text-[17px] font-semibold" style={{ color: "var(--text)" }}>Your inputs</h3>
            <form
              noValidate
              aria-label="Earnings calculator"
              onSubmit={(e) => {
                e.preventDefault();
                setSubmitted(true);
                if (parsed.result && result) {
                  onAnnounce("Calculated projection for " + result.asset.label + ": final value " + money(result.expected.value) + ".");
                } else {
                  const first = Object.keys(parsed.errors)[0];
                  if (first) document.getElementById("calc-" + first)?.focus();
                  onAnnounce("Check the highlighted calculator inputs.");
                }
              }}
            >
              <div className="grid grid-cols-1 gap-4 min-[360px]:grid-cols-2">
                {field("asset", "Asset or strategy", (
                  <select {...a11y("asset")}>
                    <optgroup label="Council strategies and SPY (out of sample)">
                      {data.strategies.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}
                    </optgroup>
                    <optgroup label="Popular assets (historical)">
                      {data.assets.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}
                    </optgroup>
                    <optgroup label="Your own assumptions">
                      <option value="custom">Custom asset</option>
                    </optgroup>
                  </select>
                ), undefined, "min-[360px]:col-span-2")}

                {form.asset === "custom" && (
                  <fieldset className="cq-inset m-0 min-w-0 border p-3 min-[360px]:col-span-2">
                    <legend className="px-1 text-[13px] font-semibold" style={{ color: "var(--text)" }}>Custom asset assumptions</legend>
                    <div className="grid grid-cols-1 gap-3 min-[360px]:grid-cols-2">
                      {field("customName", "Asset name", (
                        <input {...a11y("customName")} type="text" maxLength={60} required autoComplete="off" placeholder="e.g. Diversified fund" />
                      ), undefined, "min-[360px]:col-span-2")}
                      {numeric("customReturn", "Expected annual return (%)", { max: 500 })}
                      {numeric("customVolatility", "Expected volatility (%)", { min: 0, max: 300 })}
                      {numeric("customDrawdown", "Worst drawdown (%)", {
                        min: 0, max: 100, hint: "Enter a positive percentage, such as 30 for a 30% drop.",
                      })}
                    </div>
                  </fieldset>
                )}

                {numeric("initial", "Starting amount ($)", { min: 0, max: 100_000_000 })}
                {field("frequency", "Contribution frequency", (
                  <select {...a11y("frequency")}>
                    <option value="none">None</option>
                    <option value="weekly">Weekly</option>
                    <option value="monthly">Monthly</option>
                  </select>
                ))}
                {form.frequency !== "none" && numeric("contribution", "Recurring contribution ($)", { min: 0.01, max: 1_000_000 })}
                {numeric("horizon", "Investment horizon", {
                  min: form.horizonUnit === "years" ? 0.0834 : 1,
                  max: form.horizonUnit === "years" ? 10 : 120,
                })}
                {field("horizonUnit", "Horizon unit", (
                  <select
                    {...a11y("horizonUnit")}
                    onChange={(e) => {
                      const unit = e.target.value as CalculatorForm["horizonUnit"];
                      setForm((f) => {
                        let horizon = f.horizon;
                        const n = Number(f.horizon);
                        if (f.horizon.trim() !== "" && Number.isFinite(n) && unit !== f.horizonUnit) {
                          const currentMonths = f.horizonUnit === "years" ? n * 12 : n;
                          if (unit === "months") horizon = String(Number(currentMonths.toFixed(6)));
                          else if (currentMonths % 12 === 0) horizon = String(currentMonths / 12);
                          else horizon = String(Number((currentMonths / 12).toPrecision(12)));
                        }
                        return { ...f, horizonUnit: unit, horizon };
                      });
                      setScrub(null);
                    }}
                  >
                    <option value="months">Months</option>
                    <option value="years">Years</option>
                  </select>
                ))}
              </div>
              <p className="mt-3 mb-0 text-xs leading-relaxed" style={{ color: "var(--muted)" }}>
                Horizon: 1 month to 10 years. Results update as you type. Fractional years are allowed when
                they equal whole months, such as 1.5 years.
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                <button type="submit" className="cq-calc-button cq-calc-primary">Calculate</button>
                <button
                  type="button"
                  className="cq-calc-button"
                  onClick={() => {
                    setForm(DEFAULT_FORM);
                    setTouched({});
                    setSubmitted(false);
                    setScrub(null);
                    onAnnounce("Earnings calculator reset.");
                  }}
                >
                  Reset
                </button>
              </div>
            </form>

            {selectedAsset && selectedAsset.id !== "custom" && (
              <div className="mt-5 border-t pt-4" style={{ borderColor: "var(--line)" }}>
                <h4 className="m-0 text-[14px] font-semibold [overflow-wrap:anywhere]" style={{ color: "var(--text)" }}>{selectedAsset.label}</h4>
                <dl className="mt-3 mb-0 grid grid-cols-3 gap-2 text-[13px]">
                  {[
                    [selectedAsset.id.startsWith("strategy:") ? "OOS CAGR" : "Historical CAGR", formatPct(selectedAsset.cagr)],
                    ["Annual volatility", formatPct(selectedAsset.ann_vol)],
                    ["Max drawdown", formatPct(selectedAsset.max_drawdown)],
                  ].map(([label, value]) => (
                    <div key={label} className="min-w-0">
                      <dt className="text-xs" style={{ color: "var(--muted)" }}>{label}</dt>
                      <dd className="font-mono-num m-0 mt-1 font-semibold" style={{ color: "var(--text)" }}>{value}</dd>
                    </div>
                  ))}
                </dl>
                <p className="mt-3 mb-0 text-xs leading-relaxed" style={{ color: "var(--muted)" }}>
                  {selectedAsset.id.startsWith("strategy:") ? "Out-of-sample data" : "Adjusted daily closing prices"}:{" "}
                  {selectedAsset.start} to {selectedAsset.end}.
                  {selectedAsset.id === "asset:EURUSD=X" && " Assumes holding euros from a US dollar perspective, without leverage or interest."}
                  {selectedAsset.id === "asset:ETH-USD" && selectedAsset.start !== data.requested_start &&
                    " Available data starts later than for the other presets."}
                </p>
              </div>
            )}
          </article>

          <article className="cq-card min-w-0 p-4 sm:p-5" aria-label="Projection results" aria-busy={parsed.result !== null && deferred !== form}>
            {result && end ? (
              <>
                <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="m-0 min-w-0 text-[17px] font-semibold [overflow-wrap:anywhere]" style={{ color: "var(--text)" }}>
                    {result.asset.label}
                  </h3>
                  <span className="text-[13px]" style={{ color: "var(--muted)" }}>After {horizonLabel(result.plan.months)}</span>
                </div>

                <dl className="m-0 grid grid-cols-1 gap-3 min-[400px]:grid-cols-3">
                  <div className="cq-inset min-w-0 p-3">
                    <dt className="text-xs" style={{ color: "var(--muted)" }}>Expected final value</dt>
                    <dd data-testid="calc-final" className="font-mono-num m-0 mt-1 text-[21px] font-bold [overflow-wrap:anywhere]" style={{ color: "var(--text)" }}>
                      {money(result.expected.value)}
                    </dd>
                  </div>
                  <div className="cq-inset min-w-0 p-3">
                    <dt className="text-xs" style={{ color: "var(--muted)" }}>Total deposits</dt>
                    <dd data-testid="calc-deposited" className="font-mono-num m-0 mt-1 text-[21px] font-bold [overflow-wrap:anywhere]" style={{ color: "var(--text)" }}>
                      {money(result.expected.deposited)}
                    </dd>
                  </div>
                  <div className="cq-inset min-w-0 p-3">
                    <dt className="text-xs" style={{ color: "var(--muted)" }}>Expected profit or loss</dt>
                    <dd data-testid="calc-profit" className="font-mono-num m-0 mt-1 text-[21px] font-bold [overflow-wrap:anywhere]" style={{ color: moneyColor(result.expected.profit) }}>
                      {signedMoney(result.expected.profit)}
                    </dd>
                  </div>
                </dl>
                <p className="mt-2 mb-0 text-xs" style={{ color: "var(--muted)" }}>
                  {money(result.plan.initial)} starting amount
                  {result.plan.frequency !== "none" &&
                    " + " + contributionCount(result.plan.months, result.plan.frequency) + " " + result.plan.frequency +
                    " contributions of " + money(result.plan.contribution)}
                  . Profit or loss excludes all deposits.
                </p>

                <h4 className="mt-5 mb-2 text-[15px] font-semibold" style={{ color: "var(--text)" }}>Range of outcomes</h4>
                <div className="overflow-x-auto" role="region" aria-label="Projected outcomes table" tabIndex={0}>
                  <table className="cq-tbl w-full border-collapse text-[12px] sm:text-[13px]">
                    <caption className="sr-only">Final value and profit or loss for each scenario</caption>
                    <thead>
                      <tr>
                        <th scope="col" className="px-2 py-2 text-left text-xs">Scenario</th>
                        <th scope="col" className="px-2 py-2 text-right text-xs">Final value</th>
                        <th scope="col" className="px-2 py-2 text-right text-xs">Profit or loss</th>
                      </tr>
                    </thead>
                    <tbody>
                      {cases.map((c) => (
                        <tr key={c.key} data-testid={"calc-case-" + c.key}>
                          <th scope="row" className="px-2 py-2.5 text-left font-medium" style={{ color: "var(--text)" }}>{c.label}</th>
                          <td className="font-mono-num px-1.5 py-2.5 text-right whitespace-nowrap sm:px-2" style={{ color: "var(--text)" }}>{money(c.value)}</td>
                          <td className="px-1.5 py-2.5 text-right whitespace-nowrap sm:px-2"><Profit value={c.value - result.expected.deposited} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <dl className="mt-4 mb-0 grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="cq-inset min-w-0 p-3">
                    <dt className="text-xs" style={{ color: "var(--muted)" }}>Probability of losing money</dt>
                    <dd className="m-0 mt-1">
                      <span data-testid="calc-loss-probability" className="font-mono-num text-[21px] font-bold" style={{ color: "var(--text)" }}>
                        {(result.simulation.lossProbability * 100).toFixed(1)}%
                      </span>
                      <span className="mt-1 block text-xs leading-relaxed" style={{ color: "var(--muted)" }}>
                        Share of {result.simulation.paths.toLocaleString("en-US")} simulations ending below total deposits.
                      </span>
                    </dd>
                  </div>
                  <div className="cq-inset min-w-0 p-3">
                    <dt className="text-xs" style={{ color: "var(--muted)" }}>Worst-drawdown hit on your starting balance</dt>
                    <dd className="m-0 mt-1">
                      <span data-testid="calc-drawdown" className="font-mono-num text-[21px] font-bold [overflow-wrap:anywhere]"
                        style={{ color: moneyColor(drawdownHit(result.plan.initial, result.asset.max_drawdown)) }}>
                        {signedMoney(drawdownHit(result.plan.initial, result.asset.max_drawdown))}
                      </span>
                      <span className="mt-1 block text-xs leading-relaxed" style={{ color: "var(--muted)" }}>
                        A {formatPct(Math.abs(result.asset.max_drawdown))} drop would leave{" "}
                        {money(result.plan.initial + drawdownHit(result.plan.initial, result.asset.max_drawdown))}.
                        {" "}The same drop on the expected final value:{" "}
                        <Profit value={drawdownHit(result.expected.value, result.asset.max_drawdown)} />.
                      </span>
                    </dd>
                  </div>
                </dl>
              </>
            ) : (
              <div role="status" className="flex min-h-48 items-center justify-center text-center text-sm" style={{ color: "var(--text-soft)" }}>
                {Object.keys(parsed.errors).length > 0
                  ? (form.asset === "custom" && !submitted && !Object.keys(touched).length
                    ? "Enter your custom asset assumptions to see a projection."
                    : "Complete or correct the inputs to see a projection.")
                  : calculation.error ?? "Calculating projection…"}
              </div>
            )}
          </article>
        </div>

        {result && (
          <article className="cq-card mt-4 min-w-0 p-4 sm:p-5">
            <h3 id="calculator-chart-title" className="m-0 mb-3 text-[17px] font-semibold" style={{ color: "var(--text)" }}>
              Simulated portfolio value over time
            </h3>
            <ul className="m-0 mb-3 flex list-none flex-wrap gap-x-4 gap-y-2 p-0 text-[13px]" aria-label="Calculator chart legend">
              <Legend color={expectedColor} label="Expected (compounded CAGR)" dashed />
              <Legend color={medianColor} label="Median (50th percentile)" />
              <Legend color={depositColor} label="Total deposits" dashed />
              <li className="inline-flex items-center gap-2" style={{ color: "var(--text-soft)" }}>
                <span aria-hidden="true" className="inline-block h-3 w-5 rounded-sm" style={{ backgroundColor: bandColor, opacity: 0.25 }} />
                10th–90th percentile
              </li>
              <li className="inline-flex items-center gap-2" style={{ color: "var(--text-soft)" }}>
                <span aria-hidden="true" className="inline-block h-3 w-5 rounded-sm" style={{ backgroundColor: bandColor, opacity: 0.6 }} />
                25th–75th percentile
              </li>
            </ul>
            <div
              className="h-[280px] w-full rounded-lg sm:h-[340px]"
              tabIndex={0}
              role="group"
              aria-labelledby="calculator-chart-title"
              aria-describedby="calculator-chart-help"
              onKeyDown={onKeyDown}
            >
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={rows} margin={{ top: 12, right: 12, left: 0, bottom: 8 }} accessibilityLayer={false}>
                  <CartesianGrid stroke={grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="month"
                    type="number"
                    domain={[0, months]}
                    ticks={ticks}
                    tick={{ fill: axisTick, fontSize: 12 }}
                    stroke={grid}
                    minTickGap={12}
                    tickFormatter={(v: number) => v === 0 ? "Start" : months <= 12 ? v + " mo" : v / 12 + " yr"}
                  />
                  <YAxis
                    tick={{ fill: axisTick, fontSize: 12 }}
                    stroke={grid}
                    tickFormatter={compactUSD}
                    width={64}
                    domain={[0, "auto"]}
                  />
                  <Tooltip
                    labelFormatter={(v) => horizonLabel(Number(v))}
                    formatter={(v, name) => [
                      Array.isArray(v) ? money(Number(v[0])) + " – " + money(Number(v[1])) : money(Number(v)),
                      name,
                    ]}
                    contentStyle={{
                      backgroundColor: "var(--card)", borderColor: "var(--line-strong)",
                      borderRadius: 12, color: "var(--text)", fontSize: 12,
                    }}
                    labelStyle={{ color: "var(--muted)" }}
                    itemStyle={{ color: "var(--text)" }}
                    isAnimationActive={false}
                  />
                  <Area type="linear" dataKey="outer" name="10th–90th percentile" stroke="none" fill={bandColor} fillOpacity={0.22}
                    activeDot={false} isAnimationActive={false} />
                  <Area type="linear" dataKey="inner" name="25th–75th percentile" stroke="none" fill={bandColor} fillOpacity={0.3}
                    activeDot={false} isAnimationActive={false} />
                  <Line type="linear" dataKey="deposited" name="Total deposits" stroke={depositColor} strokeWidth={1.8}
                    strokeDasharray="2 4" dot={false} isAnimationActive={false} />
                  <Line type="linear" dataKey="p50" name="Median" stroke={medianColor} strokeWidth={2.4}
                    dot={false} isAnimationActive={false} />
                  <Line type="linear" dataKey="expected" name="Expected (CAGR)" stroke={expectedColor} strokeWidth={2}
                    strokeDasharray="6 4" dot={false} isAnimationActive={false} />
                  {selected && <ReferenceLine x={selected.month} stroke={axisTick} strokeWidth={1.5} />}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <p id="calculator-chart-help" className="mt-2 mb-0 text-xs" style={{ color: "var(--muted)" }}>
              Focus the chart and use the left and right arrow keys, Home or End to inspect a month. Press Escape to clear.
            </p>
            <p className="mt-1 mb-0 min-h-5 text-xs" style={{ color: "var(--text-soft)" }} aria-live="polite" aria-atomic="true">
              {selected
                ? horizonLabel(selected.month) + ": expected " + money(selected.expected) + "; 10th percentile " +
                  money(selected.p10) + "; median " + money(selected.p50) + "; 90th percentile " + money(selected.p90) +
                  "; deposits " + money(selected.deposited) + "."
                : ""}
            </p>

            <details className="mt-3 text-[13px]">
              <summary className="cursor-pointer font-medium" style={{ color: "var(--accent)" }}>Show monthly calculator data</summary>
              <div className="mt-3 max-h-[420px] overflow-auto" tabIndex={0} role="region" aria-label="Monthly calculator data table, scrollable">
                <table className="cq-tbl w-full min-w-[720px] border-collapse text-[13px]">
                  <caption className="sr-only">Monthly hypothetical portfolio values and deposits</caption>
                  <thead>
                    <tr>
                      {["Time", "Deposits", "Expected", "10th percentile", "Median", "90th percentile", "Expected profit or loss"].map((h, i) => (
                        <th key={h} scope="col" className={"px-2 py-2 text-xs " + (i === 0 ? "text-left" : "text-right")}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.month}>
                        <th scope="row" className="px-2 py-2 text-left font-medium whitespace-nowrap">{horizonLabel(r.month)}</th>
                        {[r.deposited, r.expected, r.p10, r.p50, r.p90].map((v, i) => (
                          <td key={i} className="font-mono-num px-2 py-2 text-right whitespace-nowrap" style={{ color: "var(--text-soft)" }}>{money(v)}</td>
                        ))}
                        <td className="px-2 py-2 text-right whitespace-nowrap"><Profit value={r.expected - r.deposited} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </article>
        )}

        <details className="cq-card mt-4 min-w-0 p-4 text-[13px] sm:p-5">
          <summary className="cursor-pointer font-medium" style={{ color: "var(--accent)" }}>
            Compare all preset assets and read the methodology
          </summary>
          <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Preset asset statistics table, scrollable">
            <table className="cq-tbl w-full min-w-[680px] border-collapse text-[13px]">
              <caption className="mb-2 text-left" style={{ color: "var(--muted)" }}>
                Historical statistics from Yahoo Finance adjusted closing prices, requested from {data.requested_start} to {data.requested_end}.
              </caption>
              <thead>
                <tr>
                  {["Asset", "CAGR", "Annual volatility", "Max drawdown", "Data period"].map((h, i) => (
                    <th key={h} scope="col" className={"px-2 py-2 text-xs " + (i === 0 || i === 4 ? "text-left" : "text-right")}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.assets.map((a) => (
                  <tr key={a.id}>
                    <th scope="row" className="px-2 py-2 text-left font-medium">{a.label}</th>
                    <td className="font-mono-num px-2 py-2 text-right">{formatPct(a.cagr)}</td>
                    <td className="font-mono-num px-2 py-2 text-right">{formatPct(a.ann_vol)}</td>
                    <td className="font-mono-num px-2 py-2 text-right">{formatPct(a.max_drawdown)}</td>
                    <td className="font-mono-num px-2 py-2 text-left whitespace-nowrap">{a.start} to {a.end}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 grid gap-2 leading-relaxed" style={{ color: "var(--muted)" }}>
            <p className="m-0">
              Contributions are added at the end of each week or month. Weekly contributions use 52 weeks per
              year; only complete weeks within the horizon count. The expected case compounds at a constant annual rate.
            </p>
            <p className="m-0">
              The simulation runs 1,000 reproducible lognormal paths. The annual return sets the median growth of
              the asset price, and volatility controls the spread. The 10th and 90th percentiles are not minimum or
              maximum outcomes. This model assumes constant volatility, ignores sudden market jumps, and excludes
              taxes, inflation and any additional fees. Presets are survivorship-biased: assets that failed or lost
              popularity are largely absent.
            </p>
          </div>
        </details>
      </div>
    </section>
  );
}

function Legend({ color, label, dashed = false }: { color: string; label: string; dashed?: boolean }) {
  return (
    <li className="inline-flex items-center gap-2" style={{ color: "var(--text-soft)" }}>
      <svg width="22" height="8" aria-hidden="true" className="shrink-0">
        <line x1="0" x2="22" y1="4" y2="4" stroke={color} strokeWidth="2.5" strokeDasharray={dashed ? "5 3" : undefined} />
      </svg>
      {label}
    </li>
  );
}
