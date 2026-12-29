import type { PeriodMetrics, SeriesData, StrategyRecord } from "../types/dashboard";

export type ChartRange = "common" | "oos" | "full";

export function isFiniteNum(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

export function formatPct(v: number | null | undefined, digits = 2): string {
  return isFiniteNum(v) ? `${(v * 100).toFixed(digits)}%` : "–";
}

export function formatNum(v: number | null | undefined, digits = 2): string {
  return isFiniteNum(v) ? v.toFixed(digits) : "–";
}

export function formatInt(v: number | null | undefined): string {
  return isFiniteNum(v) ? String(Math.round(v)) : "–";
}

export function formatMultiple(v: number | null | undefined, digits = 2): string {
  return isFiniteNum(v) ? `${v.toFixed(digits)}×` : "–";
}

/**
 * Secondary deflated Sharpe metric:
 * Zeus strategies report dsr_trial_variance; Poseidon/Hades report dsr_realistic_trials.
 */
export function getSecondaryDsr(m: PeriodMetrics | undefined): number | undefined {
  if (!m) return undefined;
  if (isFiniteNum(m.dsr_trial_variance)) return m.dsr_trial_variance;
  if (isFiniteNum(m.dsr_realistic_trials)) return m.dsr_realistic_trials;
  return undefined;
}

export interface AlignedPoint {
  date: string;
  [seriesKey: string]: string | number | null;
}

export interface RangeSeriesStat {
  key: string;
  name: string;
  color: string;
  bench: boolean;
  startDate: string;
  endDate: string;
  endMultiple: number | null;
  maxDrawdown: number | null;
  troughDate: string | null;
}

/**
 * Determine the start date cutoff for a chart range.
 * - "oos": out-of-sample start (default 2020-01-01)
 * - "common": latest start date across all available series (2015-01-02 so all 4 strategies + SPY align)
 * - "full": earliest date across all series
 */
export function getRangeStartDate(
  series: Record<string, SeriesData>,
  range: ChartRange,
  oosStart: string | null
): string | null {
  if (range === "oos") return oosStart ?? "2020-01-01";
  const starts = Object.values(series)
    .map((s) => s.dates[0])
    .filter((d): d is string => Boolean(d))
    .sort();
  if (!starts.length) return null;
  if (range === "common") return starts[starts.length - 1];
  return null;
}

/**
 * Align multiple weekly series onto the sorted union of dates within the selected range.
 * When a range cutoff is active ("common" or "oos"), equity is rebased to 1.0 at each
 * series's first visible point, and drawdowns are recomputed from the visible peak
 * (while preserving intra-week worst drawdown_min on full history).
 */
export function buildAlignedChartData(
  items: StrategyRecord[],
  seriesMap: Record<string, SeriesData>,
  range: ChartRange,
  oosStart: string | null,
  mode: "equity" | "drawdown"
): { rows: AlignedPoint[]; stats: RangeSeriesStat[] } {
  const cutoff = getRangeStartDate(seriesMap, range, oosStart);
  const dateSet = new Set<string>();
  const perSeries = new Map<
    string,
    {
      map: Map<string, number>;
      startDate: string;
      endDate: string;
      endMultiple: number | null;
      maxDrawdown: number | null;
      troughDate: string | null;
    }
  >();

  for (const item of items) {
    const sk = item.series_key;
    if (!sk || !seriesMap[sk]) continue;
    const raw = seriesMap[sk];
    let firstIdx = 0;
    if (cutoff) {
      const idx = raw.dates.findIndex((d) => d >= cutoff);
      if (idx === -1) continue;
      firstIdx = idx;
    }
    const baseEq = cutoff ? raw.equity[firstIdx] || 1 : 1;
    let peak = 1;
    let maxDd = 0;
    let troughDate: string | null = raw.dates[firstIdx] ?? null;
    const map = new Map<string, number>();

    for (let i = firstIdx; i < raw.dates.length; i++) {
      const d = raw.dates[i];
      dateSet.add(d);
      const eq = cutoff ? raw.equity[i] / baseEq : raw.equity[i];
      let dd: number;
      if (cutoff) {
        if (eq > peak) peak = eq;
        // Scale intra-week trough relative to the visible peak without exceeding daily dd
        const weekRatio = raw.equity[i] > 0 ? (1 + raw.drawdown_min[i]) / (1 + raw.drawdown[i] || 1) : 1;
        const eqMin = eq * Math.min(1, weekRatio);
        dd = Math.min(eq / peak - 1, eqMin / peak - 1);
      } else {
        dd = raw.drawdown_min[i];
      }
      if (dd < maxDd) {
        maxDd = dd;
        troughDate = d;
      }
      map.set(d, mode === "equity" ? Number(eq.toFixed(4)) : Number((dd * 100).toFixed(2)));
    }

    const lastIdx = raw.dates.length - 1;
    const endMultiple = cutoff ? raw.equity[lastIdx] / baseEq : raw.equity[lastIdx];
    perSeries.set(item.key, {
      map,
      startDate: raw.dates[firstIdx],
      endDate: raw.dates[lastIdx],
      endMultiple: Number(endMultiple.toFixed(4)),
      maxDrawdown: Number(maxDd.toFixed(4)),
      troughDate,
    });
  }

  const allDates = [...dateSet].sort();
  const rows: AlignedPoint[] = allDates.map((date) => {
    const row: AlignedPoint = { date };
    for (const item of items) {
      const entry = perSeries.get(item.key);
      row[item.key] = entry?.map.get(date) ?? null;
    }
    return row;
  });

  const stats: RangeSeriesStat[] = items
    .filter((item) => perSeries.has(item.key))
    .map((item) => {
      const info = perSeries.get(item.key)!;
      return {
        key: item.key,
        name: item.name,
        color: item.color,
        bench: item.key === "spy",
        startDate: info.startDate,
        endDate: info.endDate,
        endMultiple: info.endMultiple,
        maxDrawdown: info.maxDrawdown,
        troughDate: info.troughDate,
      };
    });

  return { rows, stats };
}

/**
 * Strip markdown bold markers into plain segments for safe React rendering.
 */
export function parseBoldSegments(text: string): { text: string; bold: boolean }[] {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts
    .filter((p) => p.length > 0)
    .map((p) =>
      p.startsWith("**") && p.endsWith("**")
        ? { text: p.slice(2, -2), bold: true }
        : { text: p, bold: false }
    );
}
