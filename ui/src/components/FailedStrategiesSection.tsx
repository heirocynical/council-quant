import { parseBoldSegments } from "../lib/format";
import type { FailedEntry, FailedRecord } from "../types/dashboard";
import { Badge, SectionHeader, type BadgeTone } from "./ui/Primitives";

function verdictBadge(entry: FailedEntry): { tone: BadgeTone; label: string } {
  const verdict = entry.researcher_verdict ?? "";
  const v = verdict.toUpperCase();
  if (entry.status === "research" || v.includes("REPRODUCED")) {
    return { tone: "research", label: verdict || "Research" };
  }
  if (v.includes("REJECT") || v.includes("DROP") || v.includes("FAIL") || entry.status === "failed") {
    return { tone: "failed", label: verdict || "Failed" };
  }
  return { tone: "warn", label: verdict || "Not validated" };
}

function BoldText({ text }: { text: string }) {
  return (
    <>
      {parseBoldSegments(text).map((seg, idx) =>
        seg.bold ? (
          <strong key={idx} style={{ color: "var(--text)" }}>
            {seg.text}
          </strong>
        ) : (
          <span key={idx}>{seg.text}</span>
        )
      )}
    </>
  );
}

export function FailedStrategiesSection({
  failed,
  totalCount,
}: {
  failed: FailedRecord;
  totalCount: number;
}) {
  return (
    <section
      id="failed"
      aria-labelledby="failed-title"
      style={{ paddingTop: "var(--space-section)" }}
      className="pb-2"
    >
      <div className="mx-auto w-[min(1200px,calc(100%-28px))] sm:w-[min(1200px,calc(100%-48px))]">
        <SectionHeader
          eyebrow="Survivorship-bias defense"
          titleId="failed-title"
          title="Failed and unvalidated strategies"
          subtitle={`${totalCount} strategies logged across ${failed.sections.length} research groups. Most ideas do not beat SPY once next-open fills, transaction costs and multiple testing are applied.`}
        />

        <div className="grid gap-4">
          {failed.sections.map((sec, secIdx) => {
            const metricKeys = Array.from(
              new Set(sec.entries.flatMap((e) => Object.keys(e.metrics ?? {})))
            );
            return (
              <article key={`${sec.title}-${secIdx}`} className="cq-card min-w-0 overflow-hidden p-5">
                <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="m-0 text-[17px] font-semibold" style={{ color: "var(--text)" }}>
                    {sec.title}
                  </h3>
                  <span className="font-mono-num text-xs" style={{ color: "var(--dim)" }}>
                    {sec.entries.length} {sec.entries.length === 1 ? "record" : "records"}
                  </span>
                </div>

                {sec.entries.length > 0 && (
                  <div
                    className="overflow-x-auto"
                    tabIndex={0}
                    role="region"
                    aria-label={`${sec.title} table, scrollable`}
                  >
                    <table className="cq-tbl w-full border-collapse text-[13.5px]">
                      <caption className="sr-only">{sec.title}</caption>
                      <thead>
                        <tr>
                          <th
                            scope="col"
                            className="px-2.5 py-2 text-left text-[11.5px] uppercase whitespace-nowrap"
                          >
                            Strategy
                          </th>
                          {metricKeys.map((k) => (
                            <th
                              key={k}
                              scope="col"
                              className="px-2.5 py-2 text-left text-[11.5px] uppercase whitespace-nowrap"
                            >
                              {k.replace(/_/g, " ")}
                            </th>
                          ))}
                          <th
                            scope="col"
                            className="px-2.5 py-2 text-left text-[11.5px] uppercase whitespace-nowrap"
                          >
                            Verdict
                          </th>
                          <th
                            scope="col"
                            className="px-2.5 py-2 text-left text-[11.5px] uppercase"
                          >
                            Why it failed / status
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {sec.entries.map((entry, idx) => {
                          const badge = verdictBadge(entry);
                          return (
                            <tr key={`${entry.key}-${idx}`}>
                              <th
                                scope="row"
                                className="px-2.5 py-2.5 text-left font-medium"
                                style={{ color: "var(--text)" }}
                              >
                                <span className="block">{entry.name}</span>
                                {entry.id && (
                                  <span
                                    className="font-mono text-xs font-normal"
                                    style={{ color: "var(--dim)" }}
                                  >
                                    {entry.id}
                                  </span>
                                )}
                              </th>
                              {metricKeys.map((k) => (
                                <td
                                  key={k}
                                  className="font-mono-num px-2.5 py-2.5 whitespace-nowrap"
                                  style={{ color: "var(--text-soft)" }}
                                >
                                  {entry.metrics?.[k] ?? "–"}
                                </td>
                              ))}
                              <td className="px-2.5 py-2.5 whitespace-nowrap">
                                <Badge tone={badge.tone}>{badge.label}</Badge>
                              </td>
                              <td
                                className="min-w-[220px] px-2.5 py-2.5 leading-snug"
                                style={{ color: "var(--muted)" }}
                              >
                                {entry.reason}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}

                {sec.notes.length > 0 && (
                  <ul
                    className="mt-3 mb-0 grid list-disc gap-1.5 pl-5 text-[13px] leading-relaxed"
                    style={{ color: "var(--muted)" }}
                  >
                    {sec.notes.map((n, idx) => (
                      <li key={idx}>
                        <BoldText text={n} />
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
