export type PeriodKey = "IS" | "OOS" | "REC";
export type WeightConvention = "fixed" | "drift";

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
  n_trials?: number;
  trades?: number;
  win_rate?: number;
  profit_factor?: number;
  turnover_one_way_annual?: number;
  expectancy?: number;
}

export interface StrategyRecord {
  key: string;
  name: string;
  short: string;
  color: string;
  passed: boolean | null;
  failed_criteria: string[];
  metrics: Record<WeightConvention, Partial<Record<PeriodKey, PeriodMetrics>>>;
}

export interface BenchmarkRecord {
  key: "spy";
  name: string;
  short: string;
  color: string;
  metrics: Partial<Record<PeriodKey, PeriodMetrics>>;
}

export interface CompactCurves {
  dates: string[];
  equity: number[][];
  series: Record<WeightConvention, Record<string, number>>;
}

export interface ExpandedCurve {
  key: string;
  name: string;
  color: string;
  bench: boolean;
  dates: string[];
  equity: number[];
  drawdown: number[];
}

export interface SignalRecord {
  strategy: string;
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
}

export interface FailedTable {
  header: string[];
  align: ("num" | "text")[];
  rows: string[][];
}

export interface FailedNote {
  text: string;
  bullet: boolean;
}

export interface FailedSection {
  title: string;
  tables: FailedTable[];
  notes: FailedNote[];
}

export interface FailedRecord {
  intro: string;
  sections: FailedSection[];
}

export interface DashboardMeta {
  label: string;
  data_source: string;
  built_at: string;
  signal_source: string;
  series_found: boolean;
  n_strategies: number;
  n_failed: number;
  oos_start: string | null;
  oos_end: string | null;
}

export interface DashboardPayload {
  meta: DashboardMeta;
  periods: PeriodInfo[];
  strategies: StrategyRecord[];
  benchmark: BenchmarkRecord;
  curves: CompactCurves;
  signals: SignalRecord[];
  failed: FailedRecord;
}
