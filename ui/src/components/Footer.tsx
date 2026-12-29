import type { DashboardMeta } from "../types/dashboard";

export function Footer({ meta }: { meta: DashboardMeta }) {
  return (
    <footer
      className="mt-14 border-t py-8 text-[13px]"
      style={{
        borderColor: "var(--line)",
        backgroundColor: "var(--bg-subtle)",
        color: "var(--muted)",
      }}
    >
      <div className="mx-auto grid w-[min(1200px,calc(100%-28px))] gap-2.5 sm:w-[min(1200px,calc(100%-48px))]">
        <p className="m-0 max-w-[82ch] leading-relaxed">
          <strong style={{ color: "var(--text)" }}>
            Research only — not financial or investment advice.
          </strong>{" "}
          Backtest results are hypothetical, depend on historical data and simplified execution
          assumptions, and do not guarantee future performance. Nothing on this site is a
          recommendation to buy, sell or hold any security, and no broker or order routing is
          connected.
        </p>
        <p className="font-mono-num m-0 text-xs" style={{ color: "var(--dim)" }}>
          Built {meta.built_at} · data: {meta.data_source} · {meta.n_strategies} research
          strategies · {meta.status_counts.validated} validated · {meta.n_failed} failed records ·{" "}
          <a
            href="#overview"
            className="underline decoration-dotted underline-offset-2"
            style={{ color: "var(--accent)" }}
          >
            Back to top
          </a>
        </p>
      </div>
    </footer>
  );
}
