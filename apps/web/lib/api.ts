"use client";
// Client API cùng origin. Cookie phiên HttpOnly do server đặt; CSRF đọc từ cookie acud_csrf (double-submit).

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function csrf(): string {
  if (typeof document === "undefined") return "";
  const m = document.cookie.match(/(?:^|; )acud_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

async function parse(r: Response) {
  const ct = r.headers.get("content-type") || "";
  const body = ct.includes("application/json") ? await r.json() : await r.text();
  if (!r.ok) {
    let msg = typeof body === "string" ? body : body?.detail;
    if (Array.isArray(msg)) msg = msg.map((d: { msg?: string; loc?: string[] }) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
    if (r.status === 401 && typeof window !== "undefined" && !location.pathname.startsWith("/login")) {
      location.href = "/login?next=" + encodeURIComponent(location.pathname);
    }
    throw new ApiError(r.status, msg || `Lỗi HTTP ${r.status}`);
  }
  return body;
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; headers?: Record<string, string> } = {}): Promise<T> {
  const method = opts.method || "GET";
  const headers: Record<string, string> = { ...(opts.headers || {}) };
  let body: BodyInit | undefined;
  if (opts.body instanceof FormData) body = opts.body;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  if (method !== "GET") headers["X-CSRF-Token"] = csrf();
  const r = await fetch("/api/v1" + path, { method, headers, body, credentials: "same-origin" });
  return parse(r);
}

export const get = <T = any>(p: string) => api<T>(p);
export const post = <T = any>(p: string, body?: unknown, headers?: Record<string, string>) => api<T>(p, { method: "POST", body: body ?? {}, headers });
export const patch = <T = any>(p: string, body?: unknown, headers?: Record<string, string>) => api<T>(p, { method: "PATCH", body, headers });
export const put = <T = any>(p: string, body?: unknown) => api<T>(p, { method: "PUT", body });
export const del = <T = any>(p: string) => api<T>(p, { method: "DELETE" });

export function newKey() {
  return (crypto as Crypto & { randomUUID?: () => string }).randomUUID?.() || String(Date.now()) + Math.random();
}

export async function sha256Hex(buf: ArrayBuffer): Promise<string> {
  const d = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(d)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** Upload chia phần, tiếp tục được sau khi mất kết nối (server báo số byte đã nhận). */
export async function chunkedUpload(pid: string, file: File, meta: Record<string, string>, onProgress?: (p: number) => void) {
  const buf = await file.arrayBuffer();
  const sha = await sha256Hex(buf);
  const us = await post(`/projects/${pid}/uploads`, { filename: file.name, size: buf.byteLength, sha256: sha, ...meta });
  const CH = 4 * 1024 * 1024;
  let off = us.received || 0;
  let retries = 0;
  while (off < buf.byteLength) {
    try {
      const r = await fetch(`/api/v1/projects/${pid}/uploads/${us.id}?offset=${off}`, {
        method: "PUT", body: buf.slice(off, off + CH), headers: { "X-CSRF-Token": csrf(), "Content-Type": "application/octet-stream" },
      });
      const j = await parse(r);
      off = j.received;
      retries = 0;
      onProgress?.(off / buf.byteLength);
    } catch (e) {
      if (++retries > 5) throw e;
      await new Promise((res) => setTimeout(res, 1000 * retries));
      const st = await get(`/projects/${pid}/uploads/${us.id}`);
      off = st.received;
    }
  }
  return post(`/projects/${pid}/uploads/${us.id}/complete`);
}
