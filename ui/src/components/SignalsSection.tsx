import { CalendarClock } from "lucide-react";
import { formatPct, isFiniteNum } from "../lib/format";
import { seriesColorForTheme, type Theme } from "../lib/theme";
import type { DashboardMeta, SignalRecord, StrategyRecord } from "../types/dashboard";
import { Badge, SectionHeader, type BadgeTone } from "./ui/Primitives";

function regimeTone(regime?: string): BadgeTone {
  const r = (regime ?? "").toLowerCase();
  if (r.includes("risk_on") || r.includes("bull") || r.includes("invested") || r.includes("active")) {
    return "validated";
  }
  if (r.includes("defensive") || r.includes("risk_off") || r.includes("cash") || r.includes("bear")) {
    return "warn";
  }
  return "neutral";
}

function diffWeights(
  target: Record<string, number>,
  held?: Record<string, number>
): { added: string[]; removed: string[] } | null {
  if (!held) return null;
  const targetSet = new Set(Object.keys(target).filter((k) => (target[k] ?? 0) > 0));
  const heldSet = new Set(Object.keys(held).filter((k) => (held[k] ?? 0) > 0));
  const added = [...targetSet].filter((k) => !heldSet.has(k));
  const removed = [...heldSet].filter((k) => !targetSet.has(k));
  return added.length || removed.length ? { added, removed } : null;
}

export function SignalsSection({
  meta,
  signals,
  strategies,
  theme,
}: {
  meta: DashboardMeta;
  signals: SignalRecord[];
  strategies: StrategyRecord[];
  theme: Theme;
}) {
  const stratByKey = new Map(strategies.map((s) => [s.key, s]));
  const nextRebal = signals.find((s) => s.next_scheduled_rebalance)?.next_scheduled_rebalance;
  const sharedScheduleNote = signals.find((s) => s.schedule_note)?.schedule_note;

  return (
    <section
      id="signals"
      aria-labelledby="sig-title"
      style={{ paddingTop: "var(--space-section)" }}
      className="pb-4"
    >
      <div className="mx-auto w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
        <SectionHeader
          eyebrow="Paper-trade readout"
          titleId="sig-title"
          title="Today's signals"
          subtitle="What each reproduced research strategy would hold on the next open from the latest close. Displayed for study, not as trade advice."
          controls={
            <div className="flex flex-wrap items-center gap-2">
              {meta.signals_as_of && (
                <span className="font-mono-num text-[13px]" style={{ color: "var(--muted)" }}>
                  As of {meta.signals_as_of}
                </span>
              )}
              {nextRebal && (
                <span
                  className="font-mono-num inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium"
                  style={{
                    borderColor: "var(--line-strong)",
                    backgroundColor: "var(--card)",
                    color: "var(--text-soft)",
                  }}
                >
                  <CalendarClock
                    className="h-3.5 w-3.5"
                    style={{ color: "var(--accent)" }}
                    aria-hidden="true"
                  />
                  Next rebalance {nextRebal}
                </span>
              )}
            </div>
          }
        />

        {sharedScheduleNote && (
          <p className="mb-4 max-w-[78ch] text-xs leading-relaxed" style={{ color: "var(--muted)" }}>
            {sharedScheduleNote}
          </p>
        )}

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {signals.map((sig) => {
            const strat = stratByKey.get(sig.strategy);
            const dotColor = seriesColorForTheme(sig.color || strat?.color || "#5b9cff", theme);
            const weights = Object.entries(sig.weights ?? {}).sort((a, b) => b[1] - a[1]);
            const top = sig.ranking ?? [];
            const diff = diffWeights(sig.weights ?? {}, sig.held_since_last_rebalance);
            const status = strat?.status ?? "research";

            return (
              <article key={sig.strategy} className="cq-card cq-container min-w-0 overflow-hidden p-5">
                <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2">
                  <h3
                    className="m-0 flex items-center gap-2 text-[17px] font-semibold"
                    style={{ color: "var(--text)" }}
                  >
                    <span
                      className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ backgroundColor: dotColor }}
                      aria-hidden="true"
                    />
                    <span>{sig.name}</span>
                  </h3>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone={status === "validated" ? "validated" : "research"}>
                      {status === "validated" ? "Validated" : "Research"}
                    </Badge>
                    {sig.regime && <Badge tone={regimeTone(sig.regime)}>{sig.regime}</Badge>}
                  </div>
                </div>

                <p className="mt-0 mb-3 text-xs" style={{ color: "var(--dim)" }}>
                  {strat?.researcher ? `${strat.researcher} · ` : ""}
                  {sig.signal_date ? `signal ${sig.signal_date}` : ""}
                  {sig.last_scheduled_rebalance
                    ? ` · last rebalance ${sig.last_scheduled_rebalance}`
                    : ""}
                </p>

                <p
                  className="mb-2 text-xs font-semibold tracking-wider uppercase"
                  style={{ color: "var(--dim)" }}
                >
                  Target weights
                </p>
                {weights.length > 0 ? (
                  <ul className="m-0 grid list-none gap-2 p-0">
                    {weights.map(([ticker, w]) => {
                      const pct = Math.max(0, Math.min(100, (w || 0) * 100));
                      return (
                        <li
                          key={ticker}
                          className="grid grid-cols-[64px_1fr_54px] items-center gap-2.5 text-[13.5px]"
                        >
                          <span className="font-mono font-semibold" style={{ color: "var(--text)" }}>
                            {ticker}
                          </span>
                          <span
                            className="h-2 overflow-hidden rounded-full"
                            style={{ backgroundColor: "var(--bg-subtle)" }}
                            aria-hidden="true"
                          >
                            <span
                              className="block h-full rounded-full"
                              style={{
                                width: `${pct.toFixed(1)}%`,
                                background: `linear-gradient(90deg, ${dotColor}, var(--accent-2))`,
                              }}
                            />
                          </span>
                          <span
                            className="font-mono-num text-right text-xs"
                            style={{ color: "var(--muted)" }}
                          >
                            {formatPct(w, 1)}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="m-0 text-sm" style={{ color: "var(--muted)" }}>
                    100% cash
                  </p>
                )}

                {diff && (
                  <div
                    className="mt-3 rounded-lg border px-3 py-2 text-xs"
                    style={{
                      borderColor: "var(--line)",
                      backgroundColor: "var(--bg-subtle)",
                      color: "var(--muted)",
                    }}
                  >
                    <strong style={{ color: "var(--text)" }}>
                      vs. held since {sig.last_scheduled_rebalance ?? "last rebalance"}:{" "}
                    </strong>
                    {diff.added.length > 0 && (
                      <span style={{ color: "var(--good)" }}>+{diff.added.join(", ")} </span>
                    )}
                    {diff.removed.length > 0 && (
                      <span style={{ color: "var(--bad)" }}>−{diff.removed.join(", ")}</span>
                    )}
                  </div>
                )}

                {top.length > 0 && (
                  <div className="mt-3.5 border-t pt-3" style={{ borderColor: "var(--line)" }}>
                    <p
                      className="mt-0 mb-2 text-xs font-semibold tracking-wider uppercase"
                      style={{ color: "var(--dim)" }}
                    >
                      Top ranked
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {top.slice(0, 6).map(([ticker, score]) => (
                        <span
                          key={ticker}
                          className="font-mono-num rounded-md border px-2 py-0.5 text-xs"
                          style={{
                            borderColor: "var(--line)",
                            backgroundColor: "var(--bg-subtle)",
                            color: "var(--muted)",
                          }}
                        >
                          <b style={{ color: "var(--text)" }}>{ticker}</b>{" "}
                          {isFiniteNum(score) ? score.toFixed(2) : "–"}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
