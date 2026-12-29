import type { CSSProperties, ReactNode } from "react";

export type BadgeTone = "validated" | "research" | "failed" | "benchmark" | "warn" | "neutral";

const TONE_STYLES: Record<BadgeTone, CSSProperties> = {
  validated: {
    color: "var(--good)",
    backgroundColor: "var(--good-bg)",
    borderColor: "var(--good-border)",
  },
  research: {
    color: "var(--research)",
    backgroundColor: "var(--research-bg)",
    borderColor: "var(--research-border)",
  },
  failed: {
    color: "var(--bad)",
    backgroundColor: "var(--bad-bg)",
    borderColor: "var(--bad-border)",
  },
  benchmark: {
    color: "var(--muted)",
    backgroundColor: "var(--bg-subtle)",
    borderColor: "var(--line-strong)",
  },
  warn: {
    color: "var(--warn)",
    backgroundColor: "var(--warn-bg)",
    borderColor: "var(--warn-border)",
  },
  neutral: {
    color: "var(--muted)",
    backgroundColor: "var(--bg-subtle)",
    borderColor: "var(--line-strong)",
  },
};

export function Badge({
  tone = "neutral",
  title,
  children,
}: {
  tone?: BadgeTone;
  title?: string;
  children: ReactNode;
}) {
  return (
    <span
      title={title}
      style={TONE_STYLES[tone]}
      className="cq-pill inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap"
    >
      {children}
    </span>
  );
}

export interface SegmentOption<T extends string> {
  value: T;
  label: string;
}

export function SegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
  onAnnounce,
}: {
  label: string;
  options: SegmentOption<T>[];
  value: T;
  onChange: (next: T) => void;
  onAnnounce?: (msg: string) => void;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="cq-seg inline-flex flex-wrap p-[3px]"
    >
      {options.map((opt) => {
        const active = opt.value === value;
        return (
          <button
            key={opt.value}
            type="button"
            aria-pressed={active}
            onClick={() => {
              onChange(opt.value);
              onAnnounce?.(`${label}: ${opt.label}.`);
            }}
            style={
              active
                ? {
                    backgroundColor: "var(--card-elevated)",
                    color: "var(--text)",
                    boxShadow: "inset 0 0 0 1px var(--accent)",
                  }
                : { color: "var(--muted)" }
            }
            className="min-h-7 cursor-pointer rounded-lg px-3 py-1 text-[13.5px] font-medium transition-colors hover:text-[var(--text)]"
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

export function SectionHeader({
  eyebrow,
  titleId,
  title,
  subtitle,
  controls,
}: {
  eyebrow: string;
  titleId: string;
  title: string;
  subtitle: string;
  controls?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
      <div>
        <p
          className="mb-1.5 text-xs font-bold tracking-[0.12em] uppercase"
          style={{ color: "var(--accent)" }}
        >
          {eyebrow}
        </p>
        <h2
          id={titleId}
          style={{ fontSize: "var(--text-section)", color: "var(--text)" }}
          className="leading-tight font-bold tracking-[-0.02em]"
        >
          {title}
        </h2>
        <p
          className="mt-1.5 max-w-[76ch] text-[15px]"
          style={{ color: "var(--muted)" }}
        >
          {subtitle}
        </p>
      </div>
      {controls && <div className="flex flex-wrap gap-2.5">{controls}</div>}
    </div>
  );
}
