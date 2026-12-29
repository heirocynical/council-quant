import { useCallback, useEffect, useRef, useState } from "react";
import rawPayload from "./generated/dashboard.json";
import { CalculatorSection } from "./components/CalculatorSection";
import { FailedStrategiesSection } from "./components/FailedStrategiesSection";
import { Footer } from "./components/Footer";
import { HeroSection } from "./components/HeroSection";
import { LeaderboardSection } from "./components/LeaderboardSection";
import { ProjectionsSection } from "./components/ProjectionsSection";
import { PerformanceCharts } from "./components/PerformanceCharts";
import { SignalsSection } from "./components/SignalsSection";
import { Topbar } from "./components/Topbar";
import { useTheme } from "./lib/theme";
import type { DashboardPayload } from "./types/dashboard";

const payload = rawPayload as unknown as DashboardPayload;

export function App() {
  const [theme, toggleTheme] = useTheme();
  const [liveMessage, setLiveMessage] = useState("");
  const liveTimer = useRef<number | null>(null);

  const announce = useCallback((msg: string) => {
    setLiveMessage("");
    if (liveTimer.current !== null) window.clearTimeout(liveTimer.current);
    liveTimer.current = window.setTimeout(() => setLiveMessage(msg), 20);
  }, []);

  useEffect(() => {
    (window as unknown as { __dashboardReady?: boolean }).__dashboardReady = true;
    return () => {
      if (liveTimer.current !== null) window.clearTimeout(liveTimer.current);
    };
  }, []);

  return (
    <div className="min-h-screen">
      <a className="skip-link" href="#main">
        Skip to content
      </a>

      <Topbar theme={theme} onToggleTheme={toggleTheme} onAnnounce={announce} />

      <main id="main" tabIndex={-1}>
        <HeroSection
          meta={payload.meta}
          strategies={payload.strategies}
          benchmark={payload.benchmark}
          theme={theme}
        />

        <LeaderboardSection
          meta={payload.meta}
          periods={payload.periods}
          strategies={payload.strategies}
          benchmark={payload.benchmark}
          theme={theme}
          onAnnounce={announce}
        />

        <PerformanceCharts
          meta={payload.meta}
          strategies={payload.strategies}
          benchmark={payload.benchmark}
          series={payload.series}
          theme={theme}
          onAnnounce={announce}
        />

        <ProjectionsSection
          projections={payload.projections}
          strategies={[...payload.strategies, payload.benchmark]}
          theme={theme}
          onAnnounce={announce}
        />

        <CalculatorSection data={payload.calculator} theme={theme} onAnnounce={announce} />

        <FailedStrategiesSection
          failed={payload.failed}
          totalCount={payload.meta.n_failed}
        />

        <SignalsSection
          meta={payload.meta}
          signals={payload.signals}
          strategies={payload.strategies}
          theme={theme}
        />
      </main>

      <Footer meta={payload.meta} />

      <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {liveMessage}
      </div>
    </div>
  );
}
