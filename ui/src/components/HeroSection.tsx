import { ShieldCheck, Scale, FileWarning, RefreshCw } from "lucide-react";
import { formatNum, formatPct, isFiniteNum } from "../lib/format";
import { seriesColorForTheme, type Theme } from "../lib/theme";
import type { DashboardMeta, StrategyRecord } from "../types/dashboard";
import { Badge, type BadgeTone } from "./ui/Primitives";

const PILLARS = [
  {
    icon: Scale,
    title: "Cost-aware by default",
    body: "Turnover costs and next-open execution, so paper edges that vanish after friction are exposed.",
  },
  {
    icon: ShieldCheck,
    title: "Guards against overfitting",
    body: "Purged splits, out-of-sample and recent checks, and deflated Sharpe ratios across tested variants.",
  },
  {
    icon: FileWarning,
    title: "Honest reporting",
    body: "Every strategy is benchmarked against SPY, with failed and rejected ideas kept on the record.",
  },
  {
    icon: RefreshCw,
    title: "Reproducible and open",
    body: "Cached data, fixed seeds, pytest suite and CI; results and this dashboard rebuild from source.",
  },
];

const METHODOLOGY = [
  {
    step: "01",
    title: "Next-open execution",
    body: "Signals use the close of day t−1 and trade at the open of day t. No same-bar fills.",
  },
  {
    step: "02",
    title: "Transaction costs",
    body: "Costs are charged on one-way turnover: 10 bps per side for stocks, 5 bps per side for ETFs.",
  },
  {
    step: "03",
    title: "Purged splits",
    body: "In-sample, out-of-sample (2020–2026) and recent (2024–2026) windows separated by purge gaps.",
  },
  {
    step: "04",
    title: "Deflated Sharpe",
    body: "Bailey & López de Prado (2014), reported alongside cross-trial and realistic-trial deflation.",
  },
];

function statusBadge(s: StrategyRecord, isBench: boolean): { tone: BadgeTone; label: string } {
  if (isBench) return { tone: "benchmark", label: "Benchmark" };
  if (s.status === "validated") return { tone: "validated", label: "Validated" };
  if (s.status === "research") return { tone: "research", label: "Research" };
  return { tone: "failed", label: "Failed" };
}

export function HeroSection({
  meta,
  strategies,
  benchmark,
  theme,
}: {
  meta: DashboardMeta;
  strategies: StrategyRecord[];
  benchmark: StrategyRecord;
  theme: Theme;
}) {
  const all = [...strategies, benchmark];
  const spySharpe = benchmark.metrics.OOS?.sharpe;
  const bestSharpe = Math.max(
    ...strategies.map((s) => s.metrics.OOS?.sharpe).filter(isFiniteNum),
    -Infinity
  );

  return (
    <section
      id="overview"
      aria-labelledby="hero-title"
      className="pt-10 pb-6 sm:pt-14"
    >
      <div className="mx-auto grid w-[min(1200px,calc(100%-28px))] grid-cols-1 items-start gap-8 sm:w-[min(1200px,calc(100%-48px))] lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] lg:gap-10">
        <div className="min-w-0">
          <p
            className="mb-2.5 text-xs font-bold tracking-[0.12em] uppercase"
            style={{ color: "var(--accent)" }}
          >
            Open-source quantitative research toolkit
          </p>
          <h1
            id="hero-title"
            style={{ fontSize: "var(--text-hero)", color: "var(--text)" }}
            className="mb-4 leading-[1.06] font-extrabold tracking-[-0.03em]"
          >
            Honest backtests for people who trade on evidence.
          </h1>
          <p
            className="mb-3.5 max-w-[66ch] leading-relaxed"
            style={{ fontSize: "var(--text-lede)", color: "var(--text-soft)" }}
          >
            council-quant tests trading ideas the way they would actually have traded: signals
            computed on the close, executed at the{" "}
            <strong style={{ color: "var(--text)" }}>next open</strong>, and charged realistic{" "}
            <strong style={{ color: "var(--text)" }}>transaction costs</strong>. Strategies are
            judged on{" "}
            <strong style={{ color: "var(--text)" }}>purged out-of-sample splits</strong> and a{" "}
            <strong style={{ color: "var(--text)" }}>deflated Sharpe ratio</strong> that accounts
            for multiple testing, and every result sits beside simply holding SPY.
          </p>
          <p
            className="mb-6 max-w-[66ch] leading-relaxed"
            style={{ fontSize: "var(--text-lede)", color: "var(--text-soft)" }}
          >
            Built for quant researchers, systematic traders and students who want to test whether
            an edge survives scrutiny before risking capital. The full record is published,
            including the{" "}
            <strong style={{ color: "var(--text)" }}>{meta.n_failed} strategies that failed</strong>,
            and every table and chart regenerates from open source code.
          </p>

          <ul
            aria-label="How the project helps"
            className="m-0 grid list-none grid-cols-1 gap-3 p-0 sm:grid-cols-2"
          >
            {PILLARS.map((p) => {
              const Icon = p.icon;
              return (
                <li
                  key={p.title}
                  className="cq-card flex gap-3 p-3.5"
                  style={{ borderRadius: "var(--radius-md)" }}
                >
                  <span
                    aria-hidden="true"
                    className="grid h-8 w-8 shrink-0 place-items-center rounded-lg"
                    style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
                  >
                    <Icon className="h-4 w-4" />
                  </span>
                  <div className="min-w-0">
                    <strong className="block text-[14.5px] font-semibold" style={{ color: "var(--text)" }}>
                      {p.title}
                    </strong>
                    <span className="mt-0.5 block text-[13.5px] leading-snug" style={{ color: "var(--muted)" }}>
                      {p.body}
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>

        <div className="cq-card cq-container min-w-0 p-5">
          <div className="mb-3.5 flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="m-0 text-base font-semibold" style={{ color: "var(--text)" }}>
              Out-of-sample snapshot
            </h2>
            {meta.oos_start && meta.oos_end && (
              <span className="font-mono-num text-xs font-medium" style={{ color: "var(--muted)" }}>
                {meta.oos_start} → {meta.oos_end}
              </span>
            )}
          </div>

          <div className="grid gap-2.5">
            {all.map((s) => {
              const isBench = s.key === benchmark.key;
              const oos = s.metrics.OOS ?? {};
              const badge = statusBadge(s, isBench);
              const dotColor = seriesColorForTheme(s.color, theme);
              return (
                <div key={s.key} className="cq-inset cq-container min-w-0 overflow-hidden px-3.5 py-2.5">
                  <div className="cq-stat-head mb-1.5 flex items-center justify-between gap-2">
                    <span className="flex max-w-full min-w-0 items-center gap-2 text-sm font-semibold" style={{ color: "var(--text)" }}>
                      <span
                        className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: dotColor }}
                        aria-hidden="true"
                      />
                      <span className="truncate">{s.name}</span>
                    </span>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {!isBench && s.researcher && (
                        <span className="text-xs font-medium" style={{ color: "var(--dim)" }}>
                          {s.researcher}
                        </span>
                      )}
                      <Badge tone={badge.tone}>{badge.label}</Badge>
                    </div>
                  </div>
                  <div className="cq-stat-metrics font-mono-num text-[13px]" style={{ color: "var(--muted)" }}>
                    <span>
                      CAGR <b style={{ color: "var(--text)" }}>{formatPct(oos.cagr)}</b>
                    </span>
                    <span>
                      Sharpe <b style={{ color: "var(--text)" }}>{formatNum(oos.sharpe)}</b>
                    </span>
                    <span>
                      Max DD <b style={{ color: "var(--bad)" }}>{formatPct(oos.max_drawdown)}</b>
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          <p className="mt-3.5 mb-0 text-[13px] leading-relaxed" style={{ color: "var(--muted)" }}>
            {meta.n_strategies} reproduced research strategies · {meta.status_counts.validated} validated ·{" "}
            {meta.n_failed} failed records on file.
            {isFiniteNum(spySharpe) && bestSharpe < spySharpe
              ? ` None beats SPY on out-of-sample Sharpe (${formatNum(spySharpe)}).`
              : ""}
          </p>
        </div>
      </div>

      <div className="mx-auto mt-10 w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
        <ol
          aria-label="Methodology"
          className="m-0 grid list-none grid-cols-1 gap-3.5 p-0 sm:grid-cols-2 lg:grid-cols-4"
        >
          {METHODOLOGY.map((m) => (
            <li
              key={m.step}
              className="cq-card p-4"
              style={{ borderRadius: "var(--radius-md)" }}
            >
              <span className="font-mono text-xs font-semibold" style={{ color: "var(--accent-2)" }}>
                {m.step}
              </span>
              <strong className="mt-1.5 mb-1 block text-[15px] font-semibold" style={{ color: "var(--text)" }}>
                {m.title}
              </strong>
              <p className="m-0 text-[13.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
                {m.body}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
