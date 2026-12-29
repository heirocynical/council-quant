import type { CalculatorData } from "../lib/calculator";

export type PeriodKey = "IS" | "OOS" | "REC";
export type StrategyStatus = "validated" | "research" | "failed";

export interface PeriodInfo {
  key: PeriodKey;
  label: string;
}

export interface PeriodMetrics {
  start?: string;
  end?: string;
  n_days?: number;
  total_return?: number;
  cagr?: number;
  ann_vol?: number;
  sharpe?: number;
  sortino?: number;
  max_drawdown?: number;
  psr?: number;
  dsr?: number;
  dsr_trial_variance?: number;
  dsr_realistic_trials?: number;
  n_trials?: number;
  n_trials_realistic?: number;
  trades?: number;
  win_rate?: number;
  profit_factor?: number;
  turnover_one_way_annual?: number;
  expectancy?: number;
}

export interface StrategyRecord {
  key: string;
  name: string;
  status: StrategyStatus;
  researcher: string;
  summary: string;
  color: string;
  series_key: string | null;
  metrics: Partial<Record<PeriodKey, PeriodMetrics>>;
}

export interface SeriesData {
  dates: string[];
  equity: number[];
  drawdown: number[];
  drawdown_min: number[];
}

export interface SignalRecord {
  strategy: string;
  display_name?: string;
  name: string;
  color: string;
  signal_date?: string;
  regime?: string;
  weights?: Record<string, number>;
  ranking?: [string, number][];
  last_scheduled_rebalance?: string;
  held_since_last_rebalance?: Record<string, number>;
  next_scheduled_rebalance?: string;
  is_scheduled_rebalance_signal?: boolean;
  schedule_note?: string;
}

export interface FailedEntry {
  key: string;
  id: string | null;
  name: string;
  status: StrategyStatus;
  reason: string;
  metrics: Record<string, string>;
  researcher_verdict?: string | null;
}

export interface FailedSection {
  title: string;
  entries: FailedEntry[];
  notes: string[];
}

export interface FailedRecord {
  source: string;
  sections: FailedSection[];
}

export interface DashboardMeta {
  data_source: string;
  frequency: string;
  series_notes: string;
  built_at: string;
  signals_as_of: string | null;
  n_strategies: number;
  n_failed: number;
  status_counts: Record<StrategyStatus, number>;
  oos_start: string | null;
  oos_end: string | null;
}

export interface ProjectionScenario {
  initial: number;
  total_deposited: number;
  final_value: number;
  profit: number;
  monthly: { month: string; value: number; deposited: number; profit: number }[];
}

export interface ProjectionRecord {
  key: string;
  label: string;
  benchmark: boolean;
  oos_cagr: number;
  oos_max_drawdown: number;
  worst_drawdown: number;
  lump_sum: ProjectionScenario;
  contributions: ProjectionScenario;
}

export interface Projections {
  year: number;
  assumptions: {
    months: number;
    lump_sum: number;
    initial: number;
    weekly_contribution: number;
    weeks: number;
    annual_contributions: number;
    monthly_contribution: number;
  };
  disclaimer: string;
  strategies: ProjectionRecord[];
}

export interface DashboardPayload {
  meta: DashboardMeta;
  periods: PeriodInfo[];
  strategies: StrategyRecord[];
  benchmark: StrategyRecord;
  series: Record<string, SeriesData>;
  signals: SignalRecord[];
  failed: FailedRecord;
  projections: Projections;
  calculator: CalculatorData;
}
