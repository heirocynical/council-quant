import type { ProjectionScenario, Projections } from "../types/dashboard";

export function formatUSD(v: number): string {
  const n = Math.round(v);
  return (n < 0 ? "−" : "") + "$" + Math.abs(n).toLocaleString("en-US");
}

export function formatSignedUSD(v: number): string {
  const n = Math.sign(v) * Math.floor(Math.abs(v) + 0.5);
  return (n > 0 ? "+" : "") + formatUSD(n);
}

export function projectionChartRows(
  projections: Projections,
  scenario: "lump_sum" | "contributions",
): Record<string, string | number>[] {
  const first = projections.strategies[0]?.[scenario].monthly ?? [];
  return first.map((point, i) => {
    const row: Record<string, string | number> = { month: point.month };
    for (const s of projections.strategies) {
      const sc: ProjectionScenario = s[scenario];
      row[s.key] = sc.monthly[i]?.profit ?? 0;
    }
    return row;
  });
}
