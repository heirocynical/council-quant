import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useMemo, useState } from "react";
import { formatInt, formatNum, formatPct, getSecondaryDsr, isFiniteNum } from "../lib/format";
import { seriesColorForTheme, type Theme } from "../lib/theme";
import type { DashboardMeta, PeriodInfo, PeriodKey, StrategyRecord } from "../types/dashboard";
import { Badge, SectionHeader, SegmentedControl, type BadgeTone } from "./ui/Primitives";

interface LeaderboardRow {
  key: string;
  name: string;
  researcher: string;
  status: StrategyRecord["status"] | "benchmark";
  color: string;
  isBench: boolean;
  start?: string;
  end?: string;
  cagr?: number;
  sharpe?: number;
  sortino?: number;
  max_drawdown?: number;
  psr?: number;
  dsr?: number;
  dsr_alt?: number;
  trades?: number;
  win_rate?: number;
  profit_factor?: number;
}

const columnHelper = createColumnHelper<LeaderboardRow>();

function statusTone(status: LeaderboardRow["status"]): { tone: BadgeTone; label: string } {
  if (status === "benchmark") return { tone: "benchmark", label: "Benchmark" };
  if (status === "validated") return { tone: "validated", label: "Validated" };
  if (status === "research") return { tone: "research", label: "Research" };
  return { tone: "failed", label: "Failed" };
}

export function LeaderboardSection({
  meta,
  periods,
  strategies,
  benchmark,
  theme,
  onAnnounce,
}: {
  meta: DashboardMeta;
  periods: PeriodInfo[];
  strategies: StrategyRecord[];
  benchmark: StrategyRecord;
  theme: Theme;
  onAnnounce: (msg: string) => void;
}) {
  const [period, setPeriod] = useState<PeriodKey>("OOS");
  const [sorting, setSorting] = useState<SortingState>([{ id: "sharpe", desc: true }]);

  const data = useMemo<LeaderboardRow[]>(() => {
    const all = [...strategies, benchmark];
    return all.map((s) => {
      const isBench = s.key === benchmark.key;
      const m = s.metrics[period] ?? {};
      return {
        key: s.key,
        name: s.name,
        researcher: isBench ? "Benchmark" : s.researcher,
        status: isBench ? "benchmark" : s.status,
        color: seriesColorForTheme(s.color, theme),
        isBench,
        start: m.start,
        end: m.end,
        cagr: m.cagr,
        sharpe: m.sharpe,
        sortino: m.sortino,
        max_drawdown: m.max_drawdown,
        psr: m.psr,
        dsr: isBench ? undefined : m.dsr,
        dsr_alt: isBench ? undefined : getSecondaryDsr(m),
        trades: isBench ? undefined : m.trades,
        win_rate: isBench ? undefined : m.win_rate,
        profit_factor: isBench ? undefined : m.profit_factor,
      };
    });
  }, [strategies, benchmark, period, theme]);

  const columns = useMemo(
    () => [
      columnHelper.accessor("name", {
        header: "Strategy",
        meta: { numeric: false },
        cell: (info) => {
          const r = info.row.original;
          return (
            <span className="flex items-center gap-2.5 font-semibold" style={{ color: "var(--text)" }}>
              <span
                className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: r.color }}
                aria-hidden="true"
              />
              <span>{r.name}</span>
            </span>
          );
        },
      }),
      columnHelper.accessor("researcher", {
        header: "Researcher",
        meta: { numeric: false },
        cell: (info) => <span style={{ color: "var(--muted)" }}>{info.getValue()}</span>,
      }),
      columnHelper.accessor("status", {
        header: "Status",
        meta: { numeric: false },
        cell: (info) => {
          const { tone, label } = statusTone(info.getValue());
          return <Badge tone={tone}>{label}</Badge>;
        },
      }),
      columnHelper.accessor("cagr", {
        header: "CAGR",
        sortUndefined: "last",
        meta: { numeric: true },
        cell: (info) => {
          const v = info.getValue();
          return (
            <span style={isFiniteNum(v) && v < 0 ? { color: "var(--bad)" } : undefined}>
              {formatPct(v)}
            </span>
          );
        },
      }),
      columnHelper.accessor("sharpe", {
        header: "Sharpe",
        sortUndefined: "last",
        meta: { numeric: true },
        cell: (info) => formatNum(info.getValue()),
      }),
      columnHelper.accessor("sortino", {
        header: "Sortino",
        sortUndefined: "last",
        meta: { numeric: true },
        cell: (info) => formatNum(info.getValue()),
      }),
      columnHelper.accessor("max_drawdown", {
        header: "Max DD",
        sortUndefined: "last",
        meta: { numeric: true },
        cell: (info) => (
          <span style={isFiniteNum(info.getValue()) ? { color: "var(--bad)" } : undefined}>
            {formatPct(info.getValue())}
          </span>
        ),
      }),
      columnHelper.accessor("psr", {
        header: "PSR",
        sortUndefined: "last",
        meta: { numeric: true },
        cell: (info) => formatPct(info.getValue(), 1),
      }),
      columnHelper.accessor("dsr", {
        header: "DSR",
        sortUndefined: "last",
        meta: { numeric: true, title: "Deflated Sharpe ratio (reported trial count)" },
        cell: (info) => formatPct(info.getValue(), 1),
      }),
      columnHelper.accessor("dsr_alt", {
        header: "DSR*",
        sortUndefined: "last",
        meta: {
          numeric: true,
          title: "Conservative DSR: cross-trial variance (Zeus) or realistic trial count (Poseidon/Hades)",
        },
        cell: (info) => formatPct(info.getValue(), 1),
      }),
      columnHelper.accessor("trades", {
        header: "Trades",
        sortUndefined: "last",
        meta: { numeric: true },
        cell: (info) => formatInt(info.getValue()),
      }),
      columnHelper.accessor("win_rate", {
        header: "Win rate",
        sortUndefined: "last",
        meta: { numeric: true },
        cell: (info) => formatPct(info.getValue(), 1),
      }),
      columnHelper.accessor("profit_factor", {
        header: "PF",
        sortUndefined: "last",
        meta: { numeric: true, title: "Profit factor" },
        cell: (info) => formatNum(info.getValue()),
      }),
    ],
    []
  );

  const table = useReactTable({
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    enableSortingRemoval: false,
  });

  const periodLabel = periods.find((p) => p.key === period)?.label ?? period;
  const spyPeriod = benchmark.metrics[period];

  return (
    <section
      id="leaderboard"
      aria-labelledby="lb-title"
      style={{ paddingTop: "var(--space-section)" }}
      className="pb-2"
    >
      <div className="mx-auto w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
        <SectionHeader
          eyebrow="Results"
          titleId="lb-title"
          title="Strategy leaderboard"
          subtitle="Net of transaction costs. Click any column header to sort. Sharpe and Sortino are annualised (252 trading days, risk-free rate 0)."
          controls={
            <SegmentedControl
              label="Evaluation period"
              options={periods.map((p) => ({ value: p.key, label: p.label }))}
              value={period}
              onChange={setPeriod}
              onAnnounce={onAnnounce}
            />
          }
        />

        <p className="mb-2 text-xs lg:hidden" style={{ color: "var(--dim)" }}>
          Scroll sideways to see every column.
        </p>

        <div className="cq-card overflow-hidden">
          <div
            className="overflow-x-auto"
            tabIndex={0}
            role="region"
            aria-label="Leaderboard table, scrollable"
          >
            <table className="cq-tbl w-full border-collapse text-[13.5px]">
              <caption className="sr-only">
                Strategy performance metrics compared with SPY buy-and-hold
              </caption>
              <thead>
                {table.getHeaderGroups().map((hg) => (
                  <tr key={hg.id}>
                    {hg.headers.map((header) => {
                      const metaCol = header.column.columnDef.meta as
                        | { numeric?: boolean; title?: string }
                        | undefined;
                      const isNum = Boolean(metaCol?.numeric);
                      const sorted = header.column.getIsSorted();
                      const ariaSort =
                        sorted === "asc"
                          ? "ascending"
                          : sorted === "desc"
                            ? "descending"
                            : undefined;
                      return (
                        <th
                          key={header.id}
                          scope="col"
                          aria-sort={ariaSort}
                          title={metaCol?.title}
                          className={`px-2.5 py-2.5 text-[11.5px] font-semibold tracking-[0.03em] uppercase whitespace-nowrap ${
                            isNum ? "text-right" : "text-left"
                          }`}
                        >
                          <button
                            type="button"
                            onClick={() => {
                              const nextDesc = sorted === "desc" ? false : true;
                              setSorting([{ id: header.column.id, desc: nextDesc }]);
                              onAnnounce(
                                `Leaderboard sorted by ${String(header.column.columnDef.header)}, ${
                                  nextDesc ? "descending" : "ascending"
                                }.`
                              );
                            }}
                            className={`inline-flex min-h-6 w-full cursor-pointer items-center gap-1 bg-transparent p-0 font-inherit tracking-inherit uppercase ${
                              isNum ? "justify-end" : "justify-start"
                            }`}
                            style={{ color: sorted ? "var(--text)" : "var(--muted)" }}
                          >
                            <span>
                              {flexRender(header.column.columnDef.header, header.getContext())}
                            </span>
                            <span
                              aria-hidden="true"
                              style={{ color: sorted ? "var(--accent)" : "var(--dim)" }}
                            >
                              {sorted === "asc" ? (
                                <ArrowUp className="h-3.5 w-3.5" />
                              ) : sorted === "desc" ? (
                                <ArrowDown className="h-3.5 w-3.5" />
                              ) : (
                                <ArrowUpDown className="h-3 w-3" />
                              )}
                            </span>
                          </button>
                        </th>
                      );
                    })}
                  </tr>
                ))}
              </thead>
              <tbody>
                {table.getRowModel().rows.map((row) => (
                  <tr key={row.id} className={row.original.isBench ? "cq-bench" : undefined}>
                    {row.getVisibleCells().map((cell, idx) => {
                      const metaCol = cell.column.columnDef.meta as { numeric?: boolean } | undefined;
                      const isNum = Boolean(metaCol?.numeric);
                      const content = flexRender(cell.column.columnDef.cell, cell.getContext());
                      if (idx === 0) {
                        return (
                          <th
                            key={cell.id}
                            scope="row"
                            className="px-2.5 py-3 text-left font-normal whitespace-nowrap"
                          >
                            {content}
                          </th>
                        );
                      }
                      return (
                        <td
                          key={cell.id}
                          className={`px-2.5 py-3 whitespace-nowrap ${
                            isNum ? "font-mono-num text-right" : "text-left"
                          }`}
                          style={{ color: "var(--text)" }}
                        >
                          {content}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p
            className="m-0 border-t px-4 py-3 text-xs leading-relaxed"
            style={{ borderColor: "var(--line)", color: "var(--dim)" }}
          >
            {periodLabel}
            {spyPeriod?.start && spyPeriod?.end ? ` (SPY window ${spyPeriod.start} to ${spyPeriod.end}; each researcher's split window applies to their strategy)` : ""}
            {" · "}data: {meta.data_source}. DSR = deflated Sharpe at reported trial count; DSR* =
            cross-trial variance (Zeus) or realistic trial count (Poseidon/Hades). Not defined for SPY.
          </p>
        </div>
      </div>
    </section>
  );
}
