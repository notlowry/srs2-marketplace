import type { Session } from "./types";
export const API_BASE = import.meta.env.VITE_API_BASE_URL || "/v1";
const SESSION = "ryadom.session";
let session: Session | null = null;
try {
  session = JSON.parse(sessionStorage.getItem(SESSION) || "null");
} catch {
  sessionStorage.removeItem(SESSION);
}
const listeners = new Set<() => void>();
export const auth = {
  get: () => session,
  subscribe: (fn: () => void) => {
    listeners.add(fn);
    return () => {
      listeners.delete(fn);
    };
  },
  set: (next: Session | null) => {
    session = next;
    if (next) sessionStorage.setItem(SESSION, JSON.stringify(next));
    else {
      sessionStorage.removeItem(SESSION);
      for (const k of Object.keys(sessionStorage))
        if (k.startsWith("ryadom.idem.")) sessionStorage.removeItem(k);
    }
    listeners.forEach((fn) => fn());
  },
};
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public trace: string | null = null,
  ) {
    super(message);
  }
}
let refreshing: Promise<void> | null = null;
async function refresh() {
  if (!session) throw new ApiError("Войдите в аккаунт", 401);
  if (!refreshing) {
    const previous = session;
    refreshing = (async () => {
      try {
        const response = await fetch(API_BASE + "/auth/refresh", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: previous.refresh_token }),
        });
        const data = await response.json();
        if (!response.ok)
          throw new ApiError(
            response.status >= 500
              ? "Сервис авторизации временно недоступен. Повторите действие."
              : "Сессия завершена. Войдите снова.",
            response.status,
          );
        if (session === previous) auth.set(data);
      } catch (e) {
        if (
          session === previous &&
          e instanceof ApiError &&
          [401, 403].includes(e.status)
        )
          auth.set(null);
        throw e;
      } finally {
        refreshing = null;
      }
    })();
  }
  return refreshing;
}
export async function request<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    key?: string;
    public?: boolean;
    blob?: boolean;
    signal?: AbortSignal;
  } = {},
  retry = true,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (session && !options.public)
    headers.Authorization = "Bearer " + session.access_token;
  const form = options.body instanceof FormData;
  if (options.body !== undefined && !form)
    headers["Content-Type"] = "application/json";
  if (options.key) headers["Idempotency-Key"] = options.key;
  let response: Response;
  try {
    response = await fetch(API_BASE + path, {
      method: options.method || "GET",
      headers,
      body:
        options.body === undefined
          ? undefined
          : form
            ? (options.body as FormData)
            : JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError(
      "Нет связи с сервером. Проверьте подключение и повторите действие.",
      0,
    );
  }
  if (response.status === 401 && session && !options.public && retry) {
    await refresh();
    return request<T>(path, options, false);
  }
  if (!response.ok) {
    let data;
    try {
      data = await response.json();
    } catch {
      data = { detail: "Сервис временно недоступен" };
    }
    const detail =
      typeof data.detail === "string"
        ? data.detail
        : Array.isArray(data.detail)
          ? data.detail
              .map(
                (v: { loc: unknown[]; msg: string }) =>
                  `${v.loc.filter((x) => x !== "body").join(".")}: ${v.msg}`,
              )
              .join("; ")
          : "Не удалось выполнить запрос";
    if (response.status === 403 && /заблокирован|неактивна/.test(detail))
      auth.set(null);
    throw new ApiError(
      detail,
      response.status,
      data.trace_id || response.headers.get("Trace-ID"),
    );
  }
  return options.blob
    ? ((await response.blob()) as T)
    : ((await response.json()) as T);
}
export const post = <T>(path: string, body?: unknown, key?: string) =>
  request<T>(path, { method: "POST", body, key });
// Ключ переживает сетевой сбой/перезагрузку и привязан к пользователю и телу.
export function idempotency(scope: string, body: unknown) {
  const name = `ryadom.idem.${session?.user.id}.${scope}.${JSON.stringify(body)}`;
  let key = sessionStorage.getItem(name);
  if (!key) {
    key = crypto.randomUUID();
    sessionStorage.setItem(name, key);
  }
  return key;
}
export function clearIdempotency(scope: string, body: unknown) {
  sessionStorage.removeItem(
    `ryadom.idem.${session?.user.id}.${scope}.${JSON.stringify(body)}`,
  );
}
export async function download(path: string, filename: string) {
  const blob = await request<Blob>(path, { blob: true });
  if (filename.startsWith("document-")) {
    const magic = new Uint8Array(await blob.slice(0, 8).arrayBuffer());
    filename += magic[0] === 37 ? ".pdf" : ".png";
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
// Деньги: только целые тиыны BigInt, без двоичных дробей и округления float.
export const minor = (value: string) => {
  const negative = value.startsWith("-");
  const [a, b = ""] = value.replace("-", "").split(".");
  const n = BigInt(a || "0") * 100n + BigInt(b.padEnd(2, "0").slice(0, 2));
  return negative ? -n : n;
};
export const decimal = (value: bigint) =>
  `${value < 0n ? "-" : ""}${(value < 0n ? -value : value) / 100n}.${((value < 0n ? -value : value) % 100n).toString().padStart(2, "0")}`;
export function money(value: string, currency = "KZT") {
  const n = minor(value);
  const absolute = n < 0n ? -n : n;
  return `${n < 0n ? "−" : ""}${(absolute / 100n).toLocaleString("ru-RU")}${absolute % 100n ? "," + (absolute % 100n).toString().padStart(2, "0") : ""} ${currency === "KZT" ? "₸" : currency}`;
}
export const date = (v: string) =>
  new Date(v).toLocaleString("ru-RU", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
