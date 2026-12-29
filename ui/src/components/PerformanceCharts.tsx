import { useMemo, useState, type KeyboardEvent } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  buildAlignedChartData,
  formatMultiple,
  formatPct,
  isFiniteNum,
  type AlignedPoint,
  type ChartRange,
} from "../lib/format";
import { seriesColorForTheme, type Theme } from "../lib/theme";
import type { DashboardMeta, SeriesData, StrategyRecord } from "../types/dashboard";
import { SectionHeader, SegmentedControl } from "./ui/Primitives";

const RANGE_OPTIONS: { value: ChartRange; label: string }[] = [
  { value: "common", label: "Common (2015+)" },
  { value: "oos", label: "Out-of-sample" },
  { value: "full", label: "Full history" },
];

const SCALE_OPTIONS: { value: "log" | "linear"; label: string }[] = [
  { value: "log", label: "Log" },
  { value: "linear", label: "Linear" },
];

function LegendPills({
  items,
  hidden,
  onToggle,
  theme,
  ariaLabel,
}: {
  items: StrategyRecord[];
  hidden: Set<string>;
  onToggle: (key: string, name: string) => void;
  theme: Theme;
  ariaLabel: string;
}) {
  return (
    <div role="group" aria-label={ariaLabel} className="mb-3 flex flex-wrap gap-2">
      {items.map((item) => {
        const isShown = !hidden.has(item.key);
        const isBench = item.key === "spy";
        const color = seriesColorForTheme(item.color, theme);
        return (
          <button
            key={item.key}
            type="button"
            aria-pressed={isShown}
            onClick={() => onToggle(item.key, item.name)}
            style={{
              backgroundColor: "var(--bg-subtle)",
              borderColor: isShown ? "var(--line-strong)" : "var(--line)",
              color: isShown ? "var(--text)" : "var(--muted)",
              borderStyle: isShown ? "solid" : "dashed",
            }}
            className={`inline-flex min-h-8 cursor-pointer items-center gap-2 rounded-full border px-3 py-1 text-[13px] font-medium transition-colors ${
              isShown ? "" : "line-through"
            }`}
          >
            <span
              aria-hidden="true"
              className="inline-block h-2.5 w-2.5 rounded-full"
              style={
                isBench
                  ? { backgroundColor: "transparent", border: `2px dashed ${color}` }
                  : { backgroundColor: color }
              }
            />
            <span>{item.name}</span>
          </button>
        );
      })}
    </div>
  );
}

function CustomTooltip({
  active,
  payload,
  label,
  mode,
}: {
  active?: boolean;
  payload?: Array<{ dataKey?: string; name?: string; value?: number; color?: string }>;
  label?: string;
  mode: "equity" | "drawdown";
}) {
  if (!active || !payload?.length) return null;
  return (
    <div
      className="min-w-[190px] rounded-xl border px-3 py-2 text-xs shadow-lg"
      style={{
        backgroundColor: "var(--card)",
        borderColor: "var(--line-strong)",
        color: "var(--text)",
      }}
    >
      <div className="font-mono-num mb-1.5 font-medium" style={{ color: "var(--muted)" }}>
        {label}
      </div>
      <div className="grid gap-1">
        {payload.map((entry) => (
          <div key={String(entry.dataKey)} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5">
              <span
                className="inline-block h-2 w-2 rounded-full"
                style={{ backgroundColor: entry.color }}
              />
              <span>{entry.name}</span>
            </span>
            <b className="font-mono-num">
              {isFiniteNum(entry.value)
                ? mode === "equity"
                  ? formatMultiple(entry.value)
                  : `${entry.value.toFixed(2)}%`
                : "–"}
            </b>
          </div>
        ))}
      </div>
    </div>
  );
}

function useKeyboardScrub(
  rows: AlignedPoint[],
  visible: StrategyRecord[],
  mode: "equity" | "drawdown"
) {
  const [idx, setIdx] = useState<number | null>(null);
  const [scrubStatus, setScrubStatus] = useState<string>("");

  const onKeyDown = (ev: KeyboardEvent<HTMLDivElement>) => {
    if (!rows.length) return;
    if (ev.key === "Escape") {
      setIdx(null);
      setScrubStatus("");
      return;
    }
    const step = ev.shiftKey ? 4 : 1;
    const cur = idx ?? rows.length - 1;
    const map: Record<string, number> = {
      ArrowLeft: cur - step,
      ArrowRight: cur + step,
      Home: 0,
      End: rows.length - 1,
      PageDown: cur - 13,
      PageUp: cur + 13,
    };
    if (!(ev.key in map)) return;
    ev.preventDefault();
    const next = Math.max(0, Math.min(rows.length - 1, map[ev.key]));
    setIdx(next);
    const pt = rows[next];
    setScrubStatus(
      `${pt.date}: ` +
      visible
        .map((s) => {
          const val = pt[s.key];
          const txt = isFiniteNum(val)
            ? mode === "equity"
              ? formatMultiple(val)
              : `${val.toFixed(2)}%`
            : "–";
          return `${s.name} ${txt}`;
        })
        .join(", "));
  };

  return {
    scrubIndex: idx,
    scrubDate: idx !== null && rows[idx] ? rows[idx].date : null,
    scrubStatus,
    onKeyDown,
    onBlur: () => { setIdx(null); setScrubStatus(""); },
  };
}

export function PerformanceCharts({
  meta,
  strategies,
  benchmark,
  series,
  theme,
  onAnnounce,
}: {
  meta: DashboardMeta;
  strategies: StrategyRecord[];
  benchmark: StrategyRecord;
  series: Record<string, SeriesData>;
  theme: Theme;
  onAnnounce: (msg: string) => void;
}) {
  const allItems = useMemo(() => [...strategies, benchmark], [strategies, benchmark]);

  const [eqRange, setEqRange] = useState<ChartRange>("common");
  const [eqScale, setEqScale] = useState<"log" | "linear">("log");
  const [eqHidden, setEqHidden] = useState<Set<string>>(() => new Set());

  const [ddRange, setDdRange] = useState<ChartRange>("common");
  const [ddHidden, setDdHidden] = useState<Set<string>>(() => new Set());

  const eqVisible = useMemo(
    () => allItems.filter((s) => !eqHidden.has(s.key)),
    [allItems, eqHidden]
  );
  const ddVisible = useMemo(
    () => allItems.filter((s) => !ddHidden.has(s.key)),
    [allItems, ddHidden]
  );

  const eqData = useMemo(
    () => buildAlignedChartData(eqVisible, series, eqRange, meta.oos_start, "equity"),
    [eqVisible, series, eqRange, meta.oos_start]
  );
  const ddData = useMemo(
    () => buildAlignedChartData(ddVisible, series, ddRange, meta.oos_start, "drawdown"),
    [ddVisible, series, ddRange, meta.oos_start]
  );

  const eqScrub = useKeyboardScrub(eqData.rows, eqVisible, "equity");
  const ddScrub = useKeyboardScrub(ddData.rows, ddVisible, "drawdown");

  const eqOosStart = useMemo(() => {
    if (!meta.oos_start || !eqData.rows.length) return null;
    const hit = eqData.rows.find((r) => r.date >= meta.oos_start!);
    return hit ? hit.date : null;
  }, [eqData.rows, meta.oos_start]);

  const ddOosStart = useMemo(() => {
    if (!meta.oos_start || !ddData.rows.length) return null;
    const hit = ddData.rows.find((r) => r.date >= meta.oos_start!);
    return hit ? hit.date : null;
  }, [ddData.rows, meta.oos_start]);

  const toggleSeries = (
    setter: React.Dispatch<React.SetStateAction<Set<string>>>,
    key: string,
    name: string
  ) => {
    setter((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
        onAnnounce(`${name} shown.`);
      } else {
        next.add(key);
        onAnnounce(`${name} hidden.`);
      }
      return next;
    });
  };

  const gridStroke = theme === "light" ? "#dce4ef" : "#1f2c44";
  const axisTick = theme === "light" ? "#475569" : "#9fb0c8";
  const oosColor = theme === "light" ? "#6d28d9" : "#a78bfa";

  const spyDdStat = ddData.stats.find((s) => s.bench);

  return (
    <>
      <p className="sr-only" id="chart-kb-help">
        Use Left and Right arrow keys to inspect weeks, Shift with an arrow key to move 4 weeks,
        Home and End to jump to the start or end, and Escape to clear the selection.
      </p>

      {/* Equity curves vs SPY */}
      <section
        id="equity"
        aria-labelledby="eq-title"
        style={{ paddingTop: "var(--space-section)" }}
        className="pb-2"
      >
        <div className="mx-auto w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
          <SectionHeader
            eyebrow="Growth of 1 unit, net of costs"
            titleId="eq-title"
            title="Equity curves vs SPY"
            subtitle="Weekly cumulative growth of each reproduced strategy against SPY buy-and-hold. Common and Out-of-sample views rebase every series to 1.00× at the start of the window."
            controls={
              <>
                <SegmentedControl
                  label="Equity chart range"
                  options={RANGE_OPTIONS}
                  value={eqRange}
                  onChange={setEqRange}
                  onAnnounce={onAnnounce}
                />
                <SegmentedControl
                  label="Equity scale"
                  options={SCALE_OPTIONS}
                  value={eqScale}
                  onChange={setEqScale}
                  onAnnounce={onAnnounce}
                />
              </>
            }
          />

          <div className="cq-card cq-container p-4">
            <LegendPills
              items={allItems}
              hidden={eqHidden}
              onToggle={(k, n) => toggleSeries(setEqHidden, k, n)}
              theme={theme}
              ariaLabel="Equity chart series"
            />

            {eqData.rows.length === 0 ? (
              <div className="py-16 text-center text-sm" style={{ color: "var(--muted)" }}>
                No series selected. Use the buttons above to show a series.
              </div>
            ) : (
              <div
                tabIndex={0}
                role="img"
                aria-label="Equity curves of selected strategies and SPY"
                aria-describedby="eq-summary chart-kb-help"
                onKeyDown={eqScrub.onKeyDown}
                onBlur={eqScrub.onBlur}
                className="cq-chart-frame w-full rounded-lg"
              >
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={eqData.rows} margin={{ top: 16, right: 16, left: 4, bottom: 8 }}>
                    <CartesianGrid stroke={gridStroke} strokeDasharray="3 3" vertical={false} />
                    {eqOosStart && (
                      <ReferenceArea
                        x1={eqOosStart}
                        x2={eqData.rows[eqData.rows.length - 1].date}
                        fill={oosColor}
                        fillOpacity={theme === "light" ? 0.06 : 0.07}
                      />
                    )}
                    {eqOosStart && (
                      <ReferenceLine
                        x={eqOosStart}
                        stroke={oosColor}
                        strokeDasharray="4 4"
                        strokeOpacity={0.55}
                        label={{
                          value: "OOS →",
                          position: "insideTopRight",
                          fill: oosColor,
                          fontSize: 12,
                        }}
                      />
                    )}
                    {eqScrub.scrubDate && (
                      <ReferenceLine x={eqScrub.scrubDate} stroke={axisTick} strokeWidth={1.5} />
                    )}
                    <XAxis
                      dataKey="date"
                      tick={{ fill: axisTick, fontSize: 12 }}
                      tickFormatter={(d: string) => d.slice(0, 4)}
                      minTickGap={42}
                      stroke={gridStroke}
                    />
                    <YAxis
                      scale={eqScale}
                      domain={eqScale === "log" ? ["auto", "auto"] : ["auto", "auto"]}
                      tick={{ fill: axisTick, fontSize: 12 }}
                      tickFormatter={(v: number) => `${v >= 10 ? v.toFixed(0) : v.toFixed(1)}×`}
                      stroke={gridStroke}
                      width={52}
                    />
                    <Tooltip content={<CustomTooltip mode="equity" />} />
                    {eqVisible.map((s) => {
                      const isBench = s.key === "spy";
                      return (
                        <Line
                          key={s.key}
                          type="monotone"
                          dataKey={s.key}
                          name={s.name}
                          stroke={seriesColorForTheme(s.color, theme)}
                          strokeWidth={isBench ? 2 : 2.2}
                          strokeDasharray={isBench ? "6 4" : undefined}
                          dot={false}
                          isAnimationActive={false}
                          connectNulls={false}
                        />
                      );
                    })}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            <p className="sr-only" id="eq-chart-status" aria-live="polite" aria-atomic="true">
              {eqScrub.scrubStatus}
            </p>

            {eqData.stats.length > 0 && (
              <p
                id="eq-summary"
                className="mt-2.5 mb-0 text-[13px] leading-relaxed"
                style={{ color: "var(--muted)" }}
              >
                {eqData.rows[0]?.date} to {eqData.rows[eqData.rows.length - 1]?.date}:{" "}
                {eqData.stats
                  .map((s) => `${s.name} ends at ${formatMultiple(s.endMultiple)}`)
                  .join("; ")}
                .
              </p>
            )}

            {eqScrub.scrubStatus && (
              <p className="font-mono-num mt-1 mb-0 text-xs" style={{ color: "var(--accent)" }}>
                Selected week · {eqScrub.scrubStatus}
              </p>
            )}

            <details className="mt-2 text-[13px]" style={{ color: "var(--muted)" }}>
              <summary className="min-h-6 cursor-pointer py-1 font-medium">
                View selected range as a table
              </summary>
              <div
                className="mt-2 overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Equity values table, scrollable"
              >
                <table className="cq-tbl w-full border-collapse text-[13.5px]">
                  <caption className="sr-only">Equity multiples for the selected range</caption>
                  <thead>
                    <tr>
                      <th scope="col" className="px-3 py-2 text-left text-xs uppercase">Series</th>
                      <th scope="col" className="px-3 py-2 text-right text-xs uppercase">Start</th>
                      <th scope="col" className="px-3 py-2 text-right text-xs uppercase">End</th>
                      <th scope="col" className="px-3 py-2 text-right text-xs uppercase">
                        Growth of 1
                      </th>
                      <th scope="col" className="px-3 py-2 text-right text-xs uppercase">
                        Max drawdown
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {eqData.stats.map((s) => (
                      <tr key={s.key}>
                        <th scope="row" className="px-3 py-2 text-left font-medium" style={{ color: "var(--text)" }}>
                          {s.name}
                        </th>
                        <td className="font-mono-num px-3 py-2 text-right">{s.startDate}</td>
                        <td className="font-mono-num px-3 py-2 text-right">{s.endDate}</td>
                        <td className="font-mono-num px-3 py-2 text-right" style={{ color: "var(--text)" }}>
                          {formatMultiple(s.endMultiple)}
                        </td>
                        <td className="font-mono-num px-3 py-2 text-right" style={{ color: "var(--bad)" }}>
                          {formatPct(s.maxDrawdown)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </div>
        </div>
      </section>

      {/* Drawdowns */}
      <section
        id="drawdowns"
        aria-labelledby="dd-title"
        style={{ paddingTop: "var(--space-section)" }}
        className="pb-2"
      >
        <div className="mx-auto w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
          <SectionHeader
            eyebrow="Risk"
            titleId="dd-title"
            title="Drawdowns"
            subtitle="Worst daily decline from each strategy's running peak within each week. Shallower drawdowns are easier to hold through in practice."
            controls={
              <SegmentedControl
                label="Drawdown chart range"
                options={RANGE_OPTIONS}
                value={ddRange}
                onChange={setDdRange}
                onAnnounce={onAnnounce}
              />
            }
          />

          <div className="cq-card cq-container p-4">
            <LegendPills
              items={allItems}
              hidden={ddHidden}
              onToggle={(k, n) => toggleSeries(setDdHidden, k, n)}
              theme={theme}
              ariaLabel="Drawdown chart series"
            />

            {ddData.rows.length === 0 ? (
              <div className="py-16 text-center text-sm" style={{ color: "var(--muted)" }}>
                No series selected. Use the buttons above to show a series.
              </div>
            ) : (
              <div
                tabIndex={0}
                role="img"
                aria-label="Drawdown curves of selected strategies and SPY"
                aria-describedby="dd-summary chart-kb-help"
                onKeyDown={ddScrub.onKeyDown}
                onBlur={ddScrub.onBlur}
                className="cq-chart-frame w-full rounded-lg"
              >
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={ddData.rows} margin={{ top: 16, right: 16, left: 4, bottom: 8 }}>
                    <CartesianGrid stroke={gridStroke} strokeDasharray="3 3" vertical={false} />
                    {ddOosStart && (
                      <ReferenceArea
                        x1={ddOosStart}
                        x2={ddData.rows[ddData.rows.length - 1].date}
                        fill={oosColor}
                        fillOpacity={theme === "light" ? 0.06 : 0.07}
                      />
                    )}
                    {ddOosStart && (
                      <ReferenceLine
                        x={ddOosStart}
                        stroke={oosColor}
                        strokeDasharray="4 4"
                        strokeOpacity={0.55}
                      />
                    )}
                    {ddScrub.scrubDate && (
                      <ReferenceLine x={ddScrub.scrubDate} stroke={axisTick} strokeWidth={1.5} />
                    )}
                    <XAxis
                      dataKey="date"
                      tick={{ fill: axisTick, fontSize: 12 }}
                      tickFormatter={(d: string) => d.slice(0, 4)}
                      minTickGap={42}
                      stroke={gridStroke}
                    />
                    <YAxis
                      domain={["auto", 0]}
                      tick={{ fill: axisTick, fontSize: 12 }}
                      tickFormatter={(v: number) => `${v.toFixed(0)}%`}
                      stroke={gridStroke}
                      width={52}
                    />
                    <Tooltip content={<CustomTooltip mode="drawdown" />} />
                    {ddVisible.map((s) => {
                      const isBench = s.key === "spy";
                      const c = seriesColorForTheme(s.color, theme);
                      return (
                        <Area
                          key={s.key}
                          type="monotone"
                          dataKey={s.key}
                          name={s.name}
                          stroke={c}
                          fill={isBench ? "none" : c}
                          fillOpacity={isBench ? 0 : theme === "light" ? 0.08 : 0.07}
                          strokeWidth={isBench ? 2 : 2}
                          strokeDasharray={isBench ? "6 4" : undefined}
                          dot={false}
                          isAnimationActive={false}
                          connectNulls={false}
                        />
                      );
                    })}
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}

            <p className="sr-only" id="dd-chart-status" aria-live="polite" aria-atomic="true">
              {ddScrub.scrubStatus}
            </p>

            {ddData.stats.length > 0 && (
              <p
                id="dd-summary"
                className="mt-2.5 mb-3 text-[13px] leading-relaxed"
                style={{ color: "var(--muted)" }}
              >
                {ddData.rows[0]?.date} to {ddData.rows[ddData.rows.length - 1]?.date}:{" "}
                {ddData.stats
                  .map(
                    (s) =>
                      `${s.name} max drawdown ${formatPct(s.maxDrawdown)} (${s.troughDate ?? "–"})`
                  )
                  .join("; ")}
                .
              </p>
            )}

            {ddScrub.scrubStatus && (
              <p className="font-mono-num mb-2 text-xs" style={{ color: "var(--accent)" }}>
                Selected week · {ddScrub.scrubStatus}
              </p>
            )}

            <div className="cq-dd-grid">
              {ddData.stats.map((s) => {
                const diffPp =
                  !s.bench && isFiniteNum(s.maxDrawdown) && isFiniteNum(spyDdStat?.maxDrawdown)
                    ? (s.maxDrawdown - spyDdStat!.maxDrawdown!) * 100
                    : null;
                return (
                  <div key={s.key} className="cq-inset min-w-0 px-3.5 py-3">
                    <div className="flex items-center gap-2 text-[13px]" style={{ color: "var(--muted)" }}>
                      <span
                        className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: seriesColorForTheme(s.color, theme) }}
                        aria-hidden="true"
                      />
                      <span className="truncate">{s.name}</span>
                    </div>
                    <div className="font-mono-num mt-1 text-xl font-bold" style={{ color: "var(--text)" }}>
                      {formatPct(s.maxDrawdown)}
                    </div>
                    <div className="mt-0.5 text-xs" style={{ color: "var(--dim)" }}>
                      trough {s.troughDate ?? "–"}
                      {diffPp !== null
                        ? ` · ${Math.abs(diffPp).toFixed(1)} pp ${diffPp >= 0 ? "shallower" : "deeper"} than SPY`
                        : ""}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
