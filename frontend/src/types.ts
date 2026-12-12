export type Profile = {
  code: string;
  name: string;
  sample_count: number;
  consented_at: string;
};
export type Row = {
  student_code: string;
  name: string;
  utc_day: string;
  recorded_at_utc: string;
  source: string;
  distance: number | null;
};
export type Job = {
  status?: string;
  running?: boolean;
  error?: string;
  detail?: string;
  camera_released?: boolean;
  frames?: number;
  elapsed_seconds?: number;
  observations?: { code: string | null; distance: number | null }[];
  [key: string]: unknown;
};
export type State = {
  csrf_token: string;
  mode: "demo" | "private";
  profiles: Profile[];
  summary: { profiles: number; today: number; total: number };
  calendar: { utc_day: string; count: number }[];
  job: Job | null;
  limits?: Record<string, unknown>;
  limitations?: string[];
};
export type History = {
  items: Row[];
  total: number;
  page: number;
  page_size: number;
};
