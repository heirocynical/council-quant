import { Moon, Sun, TrendingUp } from "lucide-react";
import type { Theme } from "../lib/theme";
import { Badge } from "./ui/Primitives";

const NAV_LINKS = [
  { href: "#overview", label: "Overview" },
  { href: "#leaderboard", label: "Leaderboard" },
  { href: "#equity", label: "Equity vs SPY" },
  { href: "#drawdowns", label: "Drawdowns" },
  { href: "#projections", label: "2027 Projections" },
  { href: "#calculator", label: "Calculator" },
  { href: "#failed", label: "Failed strategies" },
  { href: "#signals", label: "Today's signals" },
];

export function Topbar({
  theme,
  onToggleTheme,
  onAnnounce,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  onAnnounce: (msg: string) => void;
}) {
  const isLight = theme === "light";
  return (
    <header
      className="sticky top-0 z-50 border-b backdrop-blur-md"
      style={{ backgroundColor: "var(--header-bg)", borderColor: "var(--line)" }}
    >
      <div className="mx-auto flex w-[min(1200px,calc(100%-24px))] flex-wrap items-center gap-x-2 gap-y-1.5 py-2.5 sm:w-[min(1200px,calc(100%-48px))] sm:gap-x-4 xl:h-16 xl:flex-nowrap xl:py-0">
        <a
          href="#overview"
          aria-label="council-quant home"
          className="inline-flex items-center gap-2 text-[15px] font-bold tracking-[-0.01em] no-underline hover:no-underline sm:gap-2.5 sm:text-[17px]"
          style={{ color: "var(--text)" }}
        >
          <span
            aria-hidden="true"
            className="grid h-8 w-8 place-items-center rounded-[10px] border"
            style={{
              color: "var(--accent)",
              borderColor: "var(--line-strong)",
              backgroundColor: "var(--accent-soft)",
            }}
          >
            <TrendingUp className="h-4 w-4" strokeWidth={2.4} />
          </span>
          <span>
            council
            <span className="font-medium" style={{ color: "var(--muted)" }}>
              -quant
            </span>
          </span>
        </a>

        <nav
          aria-label="Sections"
          className="order-3 w-full min-w-0 overflow-x-auto xl:order-2 xl:ml-auto xl:w-auto"
        >
          <ul className="m-0 flex list-none gap-1 p-0">
            {NAV_LINKS.map((item) => (
              <li key={item.href}>
                <a
                  href={item.href}
                  className="block rounded-lg px-2.5 py-1.5 text-sm xl:px-1 font-medium whitespace-nowrap no-underline transition-colors hover:bg-[var(--card-elevated)] hover:text-[var(--text)]"
                  style={{ color: "var(--muted)" }}
                >
                  {item.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="order-2 ml-auto flex items-center gap-2 xl:order-3 xl:ml-2">
          <button
            type="button"
            onClick={() => {
              onToggleTheme();
              onAnnounce(`Switched to ${isLight ? "dark" : "light"} theme.`);
            }}
            aria-pressed={isLight}
            aria-label={isLight ? "Switch to dark theme" : "Switch to light theme"}
            className="inline-flex min-h-8 cursor-pointer items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold transition-colors hover:text-[var(--text)]"
            style={{
              borderColor: "var(--line-strong)",
              backgroundColor: "var(--card)",
              color: "var(--muted)",
            }}
          >
            {isLight ? <Moon className="h-3.5 w-3.5" aria-hidden="true" /> : <Sun className="h-3.5 w-3.5" aria-hidden="true" />}
            <span className="hidden sm:inline">{isLight ? "Dark" : "Light"}</span>
          </button>
          <Badge tone="warn" title="Research only, not investment advice">
            Research only
          </Badge>
        </div>
      </div>
    </header>
  );
}
