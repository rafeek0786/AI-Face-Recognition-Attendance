let csrf = "";
export function setToken(value: string) {
  csrf = value;
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.method && options.method !== "GET")
    headers.set("X-CSRF-Token", csrf);
  if (options.body && !(options.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  const response = await fetch("/api" + path, {
    ...options,
    headers,
    credentials: "same-origin",
    cache: "no-store",
  });
  if (!response.ok) {
    let message = "Request failed (" + response.status + ").";
    try {
      const body = await response.json();
      message =
        typeof body.detail === "string"
          ? body.detail
          : Array.isArray(body.detail)
            ? body.detail
                .map((item: { msg?: string }) => item.msg || "Invalid input")
                .join("; ")
            : body.error || body.message || message;
    } catch {
      /* retain status */
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}
export function historyQuery(
  filters: { start: string; end: string; source: string; search: string },
  page = 1,
) {
  return new URLSearchParams({
    ...filters,
    page: String(page),
    page_size: "8",
  }).toString();
}
export function monthCells(month: string) {
  const [y, m] = month.split("-").map(Number);
  const offset = (new Date(Date.UTC(y, m - 1, 1)).getUTCDay() + 6) % 7;
  const count = new Date(Date.UTC(y, m, 0)).getUTCDate();
  return Array.from({ length: Math.ceil((offset + count) / 7) * 7 }, (_, i) =>
    i < offset || i >= offset + count
      ? null
      : month + "-" + String(i - offset + 1).padStart(2, "0"),
  );
}
export function shiftMonth(month: string, delta: number) {
  const [y, m] = month.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1 + delta, 1)).toISOString().slice(0, 7);
}

export function cameraBusy(job: import('./types').Job|null): boolean {
 return !!job && (job.running===true || ['running','starting','queued'].includes(job.status||'') || (job.status==='cancelled' && job.camera_released!==true));
}
