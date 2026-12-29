import { useEffect, useState } from "react";

export type Theme = "dark" | "light";

const STORAGE_KEY = "cq-theme";

export function readInitialTheme(): Theme {
  if (typeof document !== "undefined") {
    const attr = document.documentElement.dataset.theme;
    if (attr === "light" || attr === "dark") return attr;
  }
  if (typeof window !== "undefined") {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved === "light" || saved === "dark") return saved;
    } catch {
      // ignore storage errors
    }
    if (window.matchMedia?.("(prefers-color-scheme: light)").matches) {
      return "light";
    }
  }
  return "dark";
}

export function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(readInitialTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  useEffect(() => {
    const mq = window.matchMedia?.("(prefers-color-scheme: light)");
    if (!mq) return;
    const onChange = (e: MediaQueryListEvent) => {
      try {
        if (!window.localStorage.getItem(STORAGE_KEY)) {
          setTheme(e.matches ? "light" : "dark");
        }
      } catch {
        setTheme(e.matches ? "light" : "dark");
      }
    };
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const toggle = () => setTheme((t) => (t === "dark" ? "light" : "dark"));
  return [theme, toggle];
}

const LIGHT_SERIES_COLORS: Record<string, string> = {
  "#5eead4": "#0d9488",
  "#a78bfa": "#7c3aed",
  "#fbbf24": "#d97706",
  "#60a5fa": "#2563eb",
  "#f472b6": "#db2777",
  "#34d399": "#059669",
  "#94a3b8": "#475569",
};

export function seriesColorForTheme(darkColor: string, theme: Theme): string {
  if (theme === "dark") return darkColor;
  return LIGHT_SERIES_COLORS[darkColor.toLowerCase()] ?? darkColor;
}
