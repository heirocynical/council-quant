import { useMemo, useState, type KeyboardEvent } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatPct } from "../lib/format";
import { formatSignedUSD, formatUSD, projectionChartRows } from "../lib/projections";
import { seriesColorForTheme, type Theme } from "../lib/theme";
import type { Projections, StrategyRecord } from "../types/dashboard";
import { SectionHeader, SegmentedControl } from "./ui/Primitives";

type Scenario = "lump_sum" | "contributions";

function Money({ value }: { value: number }) {
  const color = value > 0 ? "var(--good)" : value < 0 ? "var(--bad)" : "var(--text)";
  return (
    <td className="font-mono-num px-3 py-3 text-right font-medium whitespace-nowrap" style={{ color }}>
      {formatSignedUSD(value)}
    </td>
  );
}

export function ProjectionsSection({
  projections,
  strategies,
  onAnnounce,
  theme,
}: {
  projections: Projections;
  strategies: StrategyRecord[];
  onAnnounce: (msg: string) => void;
  theme: Theme;
}) {
  const [scenario, setScenario] = useState<Scenario>("lump_sum");
  const [scrub, setScrub] = useState<number | null>(null);
  const a = projections.assumptions;
  const rows = useMemo(() => projectionChartRows(projections, scenario), [projections, scenario]);
  const light = theme === "light";
  const axisTick = light ? "#475569" : "#9fb0c8";
  const grid = light ? "#d4dce8" : "#1f2c44";

  const colors = new Map(strategies.map((s) => [s.key, seriesColorForTheme(s.color, theme)]));
  const colorFor = (key: string) =>
    key === "spy" ? seriesColorForTheme("#94a3b8", theme) : colors.get(key) ?? axisTick;
  const lumpLabel = formatUSD(a.lump_sum);
  const contribLabel = formatUSD(a.initial) + " start + " + formatUSD(a.weekly_contribution) + "/week";
  const totalDeposited = a.initial + a.annual_contributions;
  const headings = [
    "Strategy",
    lumpLabel + " invested",
    contribLabel,
    "Worst drop on " + lumpLabel,
  ];

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (!rows.length) return;
    const last = rows.length - 1;
    let next: number | null;
    switch (e.key) {
      case "ArrowRight":
        next = scrub === null ? 0 : Math.min(last, scrub + 1);
        break;
      case "ArrowLeft":
        next = scrub === null ? last : Math.max(0, scrub - 1);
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

  return (
    <section
      id="projections"
      aria-labelledby="projections-title"
      style={{ paddingTop: "var(--space-section)" }}
      className="pb-2"
    >
      <div className="mx-auto w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
        <SectionHeader
          eyebrow="Hypothetical scenarios"
          titleId="projections-title"
          title={String(projections.year) + " Projections"}
          subtitle="Projected profit if each strategy and SPY repeated its historical out-of-sample compound annual growth rate for 12 months."
        />

        <div className="grid gap-4">
          <article className="cq-card min-w-0 p-5">
            <h3 className="m-0 mb-3 text-[17px] font-semibold" style={{ color: "var(--text)" }}>
              Projected profit and historical risk
            </h3>
            <div
              className="overflow-x-auto"
              tabIndex={0}
              role="region"
              aria-label="2027 Projections table, scrollable"
            >
              <table className="cq-tbl w-full min-w-[620px] border-collapse text-[13.5px]">
                <caption className="sr-only">
                  Hypothetical 2027 profit, excluding deposits, and historical worst drawdown
                </caption>
                <thead>
                  <tr>
                    {headings.map((h, i) => (
                      <th
                        key={h}
                        scope="col"
                        className={"px-3 py-2 text-[11.5px] uppercase " + (i === 0 ? "text-left" : "text-right")}
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {projections.strategies.map((s) => (
                    <tr key={s.key} className={s.benchmark ? "cq-bench" : undefined}>
                      <th scope="row" className="px-3 py-3 text-left font-medium" style={{ color: "var(--text)" }}>
                        <span className="block">{s.label}</span>
                        <span className="font-mono-num block text-xs font-normal" style={{ color: "var(--muted)" }}>
                          OOS CAGR {formatPct(s.oos_cagr)}
                        </span>
                      </th>
                      <Money value={s.lump_sum.profit} />
                      <Money value={s.contributions.profit} />
                      <Money value={s.worst_drawdown} />
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="mt-4 grid gap-2 text-[13px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <p className="m-0">
                The contribution scenario starts with {formatUSD(a.initial)} and adds{" "}
                {formatUSD(a.annual_contributions)} over {a.weeks} weeks, for {formatUSD(totalDeposited)} in total.
                Weekly contributions are grouped into {formatUSD(a.monthly_contribution)} added at the end of each
                month. Profit excludes all deposits. Taxes and any additional costs are not included.
              </p>
              <p className="m-0" style={{ color: "var(--text-soft)" }}>
                <strong>These figures are hypothetical averages from past out-of-sample results, not promises.</strong>{" "}
                A bad year can lose money: the worst-drop column applies each historical out-of-sample maximum
                drawdown to {formatUSD(a.lump_sum)}, and future losses could be larger. None of the strategies beat
                holding SPY out of sample. <strong>Research only, not financial advice.</strong>
              </p>
            </div>
          </article>

          <article className="cq-card cq-container min-w-0 p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h3 id="projections-chart-title" className="m-0 text-[17px] font-semibold" style={{ color: "var(--text)" }}>
                Cumulative projected profit by month
              </h3>
              <SegmentedControl
                label="Projection scenario"
                value={scenario}
                options={[
                  { value: "lump_sum", label: lumpLabel + " invested" },
                  { value: "contributions", label: contribLabel },
                ]}
                onChange={setScenario}
                onAnnounce={onAnnounce}
              />
            </div>

            <ul className="m-0 mb-3 flex list-none flex-wrap gap-x-4 gap-y-2 p-0 text-[13px]" aria-label="Chart legend">
              {projections.strategies.map((s) => (
                <li key={s.key} className="inline-flex items-center gap-2" style={{ color: "var(--text-soft)" }}>
                  <svg width="22" height="8" aria-hidden="true" className="shrink-0">
                    <line
                      x1="0"
                      x2="22"
                      y1="4"
                      y2="4"
                      stroke={colorFor(s.key)}
                      strokeWidth="2.5"
                      strokeDasharray={s.benchmark ? "5 3" : undefined}
                    />
                  </svg>
                  {s.label}
                </li>
              ))}
            </ul>

            <div
              className="h-[280px] w-full rounded-lg sm:h-[320px]"
              tabIndex={0}
              role="group"
              aria-labelledby="projections-chart-title"
              aria-describedby="projections-chart-help"
              onKeyDown={onKeyDown}
            >
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={rows} margin={{ top: 12, right: 16, left: 4, bottom: 8 }}>
                  <CartesianGrid stroke={grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="month" tick={{ fill: axisTick, fontSize: 12 }} stroke={grid} minTickGap={16} />
                  <YAxis
                    tick={{ fill: axisTick, fontSize: 12 }}
                    stroke={grid}
                    tickFormatter={(v: number) => formatUSD(v)}
                    width={60}
                  />
                  <ReferenceLine y={0} stroke={axisTick} />
                  {selected && <ReferenceLine x={String(selected.month)} stroke={axisTick} strokeWidth={1.5} />}
                  <Tooltip
                    formatter={(v, name) => [formatSignedUSD(Number(v)), name]}
                    contentStyle={{
                      backgroundColor: "var(--card)",
                      borderColor: "var(--line-strong)",
                      borderRadius: 12,
                      color: "var(--text)",
                      fontSize: 12,
                    }}
                    labelStyle={{ color: "var(--muted)" }}
                    itemStyle={{ color: "var(--text)" }}
                  />
                  {projections.strategies.map((s) => (
                    <Line
                      key={s.key}
                      type="linear"
                      dataKey={s.key}
                      name={s.label}
                      stroke={colorFor(s.key)}
                      strokeWidth={s.benchmark ? 2 : 2.2}
                      strokeDasharray={s.benchmark ? "6 4" : undefined}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
            <p id="projections-chart-help" className="mt-2 mb-0 text-xs" style={{ color: "var(--muted)" }}>
              Focus the chart and use the left and right arrow keys, Home or End to inspect a month.
            </p>
            <p className="mt-1 mb-0 min-h-5 text-xs" style={{ color: "var(--text-soft)" }} aria-live="polite" aria-atomic="true">
              {selected
                ? String(selected.month) +
                  ": " +
                  projections.strategies
                    .map((s) => s.label + " " + formatSignedUSD(Number(selected[s.key])))
                    .join("; ")
                : ""}
            </p>

            <details className="mt-3 text-[13px]">
              <summary className="cursor-pointer font-medium" style={{ color: "var(--accent)" }}>
                Show monthly projection data
              </summary>
              <div
                className="mt-3 overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Monthly projection data table, scrollable"
              >
                <table className="cq-tbl w-full min-w-[620px] border-collapse text-[13px]">
                  <caption className="sr-only">
                    Monthly hypothetical profit: {scenario === "lump_sum" ? lumpLabel + " invested" : contribLabel}
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col" className="px-2 py-2 text-left text-xs">Month</th>
                      {projections.strategies.map((s) => (
                        <th key={s.key} scope="col" className="px-2 py-2 text-right text-xs">{s.label}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr key={String(row.month)}>
                        <th scope="row" className="px-2 py-2 text-left font-medium">{row.month}</th>
                        {projections.strategies.map((s) => (
                          <td key={s.key} className="font-mono-num px-2 py-2 text-right" style={{ color: "var(--text-soft)" }}>
                            {formatSignedUSD(Number(row[s.key]))}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </article>
        </div>
      </div>
    </section>
  );
}
