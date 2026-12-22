export interface ClientContext {
  matterId: 'matter-a' | 'matter-b';
  clientId: string;
  label: string;
}

export const CLIENTS: ClientContext[] = [
  { matterId: 'matter-a', clientId: 'aster-components', label: 'Matter A · Aster Components' },
  { matterId: 'matter-b', clientId: 'malabar-trading', label: 'Matter B · Malabar Trading' },
];

export type ApiErrorKind =
  | 'html_response'
  | 'backend_unreachable'
  | 'timeout'
  | 'not_found'
  | 'unauthorized'
  | 'invalid_json'
  | 'server_error'
  | 'network';

export class ApiError extends Error {
  status?: number;
  kind: ApiErrorKind;
  retryable: boolean;
  userTitle: string;
  hint?: string;

  constructor(opts: {
    message: string;
    kind: ApiErrorKind;
    userTitle: string;
    status?: number;
    retryable?: boolean;
    hint?: string;
  }) {
    super(opts.message);
    this.name = 'ApiError';
    this.status = opts.status;
    this.kind = opts.kind;
    this.retryable = Boolean(opts.retryable);
    this.userTitle = opts.userTitle;
    this.hint = opts.hint;
  }
}

const RAW_API_BASE = String((import.meta as any).env?.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const IS_PROD = Boolean((import.meta as any).env?.PROD);
const POINTS_TO_LOCALHOST = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(RAW_API_BASE);
// Never allow a production build to silently target localhost.
const API_BASE = IS_PROD && POINTS_TO_LOCALHOST ? '' : RAW_API_BASE;
const MISCONFIGURED_LOCALHOST_IN_PROD = IS_PROD && POINTS_TO_LOCALHOST;
const DEFAULT_TIMEOUT_MS = 18000;
const GET_CACHE_TTL_MS = 30000;

interface CacheEntry {
  data: unknown;
  expiresAt: number;
}

const getCache = new Map<string, CacheEntry>();
const inflightGets = new Map<string, Promise<unknown>>();

export function clearApiCache(): void {
  getCache.clear();
  inflightGets.clear();
}

function buildUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  if (!API_BASE) return path;
  return `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`;
}

/** Detect raw HTML/XML error pages (e.g. Netlify 404, nginx/proxy 502) so they never reach UI state. */
function looksLikeHtmlOrHostingError(text: string, contentType: string): boolean {
  const ct = contentType.toLowerCase();
  if (ct.includes('text/html') || ct.includes('application/xhtml+xml')) return true;
  const trimmed = text.trimStart().slice(0, 240).toLowerCase();
  return (
    trimmed.startsWith('<!doctype') ||
    trimmed.startsWith('<html') ||
    trimmed.startsWith('<head') ||
    trimmed.startsWith('<body') ||
    trimmed.startsWith('<style') ||
    trimmed.includes('page not found') && trimmed.includes('<') ||
    trimmed.includes('netlify') && trimmed.includes('<')
  );
}

/** Ensure any error message displayed in UI is concise plain text, never raw markup. */
export function sanitizeUiErrorMessage(raw: unknown, fallback = 'An unexpected service error occurred.'): string {
  if (typeof raw !== 'string') return fallback;
  const trimmed = raw.trim();
  if (!trimmed) return fallback;
  if (/<[a-z][\s\S]*>/i.test(trimmed) || trimmed.toLowerCase().includes('<!doctype')) {
    return fallback;
  }
  return trimmed.length > 260 ? `${trimmed.slice(0, 257)}…` : trimmed;
}

export function isApiError(err: unknown): err is ApiError {
  return err instanceof ApiError;
}

export function formatApiError(err: unknown): { title: string; message: string; hint?: string; retryable: boolean } {
  if (err instanceof ApiError) {
    return {
      title: err.userTitle,
      message: err.message,
      hint: err.hint,
      retryable: err.retryable,
    };
  }
  const msg = sanitizeUiErrorMessage((err as any)?.message, 'Unable to reach the VAIDH research service.');
  return {
    title: 'Service Request Failed',
    message: msg,
    retryable: true,
  };
}

export interface ApiFetchOptions extends RequestInit {
  timeoutMs?: number;
  bypassCache?: boolean;
}

function mapHttpError(status: number, detail: string | null, isHtml: boolean): ApiError {
  if (isHtml) {
    if (status === 404) {
      return new ApiError({
        status,
        kind: 'html_response',
        userTitle: 'Research API Not Connected',
        message: 'This deployment is serving the VAIDH web interface without a connected backend API endpoint.',
        hint: 'Run the local FastAPI server (uvicorn vaidh.api.server:app) or configure VITE_API_BASE_URL for live research queries.',
        retryable: false,
      });
    }
    return new ApiError({
      status,
      kind: 'html_response',
      userTitle: 'Unexpected Hosting Response',
      message: `The server returned an HTML error page instead of structured JSON (HTTP ${status}).`,
      hint: 'Verify that /api/* routes are proxied to the VAIDH FastAPI backend.',
      retryable: status >= 500,
    });
  }

  const safeDetail = detail ? sanitizeUiErrorMessage(detail) : null;

  if (status === 401 || status === 403) {
    return new ApiError({
      status,
      kind: 'unauthorized',
      userTitle: 'Access Restricted',
      message: safeDetail || 'This resource is not accessible under the active client matter context.',
      retryable: false,
    });
  }
  if (status === 404) {
    return new ApiError({
      status,
      kind: 'not_found',
      userTitle: 'Endpoint or Resource Not Found',
      message: safeDetail || 'The requested API endpoint or record could not be located.',
      hint: 'Verify backend API version and route configuration.',
      retryable: false,
    });
  }
  if (status >= 500) {
    return new ApiError({
      status,
      kind: 'server_error',
      userTitle: 'Research Engine Temporarily Unavailable',
      message: safeDetail || `The backend service encountered an internal error (HTTP ${status}).`,
      retryable: true,
    });
  }
  return new ApiError({
    status,
    kind: 'network',
    userTitle: 'Request Could Not Be Completed',
    message: safeDetail || `The server rejected this request (HTTP ${status}).`,
    retryable: false,
  });
}

export async function apiFetch<T>(
  path: string,
  opts: ApiFetchOptions = {},
  ctx?: ClientContext
): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, bypassCache = false, signal: externalSignal, ...fetchOpts } = opts;
  const method = (fetchOpts.method || 'GET').toUpperCase();
  const isCacheableGet = method === 'GET' && !bypassCache;
  const cacheKey = `${path}::${ctx?.matterId ?? 'public'}::${ctx?.clientId ?? 'none'}`;

  if (isCacheableGet) {
    const cached = getCache.get(cacheKey);
    if (cached && cached.expiresAt > Date.now()) {
      return cached.data as T;
    }
    const existing = inflightGets.get(cacheKey);
    if (existing) {
      return existing as Promise<T>;
    }
  }

  const execute = async (): Promise<T> => {
    if (MISCONFIGURED_LOCALHOST_IN_PROD) {
      throw new ApiError({
        kind: 'backend_unreachable',
        userTitle: 'Production API URL Misconfigured',
        message: 'VITE_API_BASE_URL is pointing to a localhost address inside a production build.',
        hint: 'Update VITE_API_BASE_URL in your Netlify environment settings to your deployed HTTPS Render backend URL and redeploy.',
        retryable: false,
      });
    }
    const headers = new Headers(fetchOpts.headers);
    if (!(fetchOpts.body instanceof FormData) && !headers.has('Content-Type') && fetchOpts.body) {
      headers.set('Content-Type', 'application/json');
    }
    headers.set('Accept', 'application/json');
    if (ctx) {
      headers.set('X-VAIDH-Matter', ctx.matterId);
      headers.set('X-VAIDH-Client', ctx.clientId);
    }

    const controller = new AbortController();
    let timedOut = false;
    const timer = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);

    const onExternalAbort = () => controller.abort();
    if (externalSignal) {
      if (externalSignal.aborted) {
        window.clearTimeout(timer);
        throw new DOMException('Aborted', 'AbortError');
      }
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }

    try {
      const res = await fetch(buildUrl(path), {
        ...fetchOpts,
        method,
        headers,
        signal: controller.signal,
      });

      const contentType = res.headers.get('content-type') || '';
      const text = await res.text();
      const isHtml = looksLikeHtmlOrHostingError(text, contentType);

      if (isHtml) {
        throw mapHttpError(res.status, null, true);
      }

      let data: any = null;
      if (text.trim()) {
        try {
          data = JSON.parse(text);
        } catch {
          if (!res.ok) {
            throw mapHttpError(res.status, text, false);
          }
          throw new ApiError({
            status: res.status,
            kind: 'invalid_json',
            userTitle: 'Invalid API Response',
            message: 'The service responded with malformed data that could not be safely parsed.',
            hint: 'Ensure the endpoint returns valid JSON with Content-Type: application/json.',
            retryable: true,
          });
        }
      }

      if (!res.ok) {
        const rawDetail = data?.detail || data?.message || null;
        throw mapHttpError(res.status, typeof rawDetail === 'string' ? rawDetail : null, false);
      }

      // Invalidate cached GET entries after any state-changing request
      if (method !== 'GET') {
        clearApiCache();
      } else if (isCacheableGet) {
        getCache.set(cacheKey, { data, expiresAt: Date.now() + GET_CACHE_TTL_MS });
      }

      return data as T;
    } catch (err: any) {
      if (err instanceof ApiError) throw err;
      if (err?.name === 'AbortError') {
        if (timedOut) {
          throw new ApiError({
            kind: 'timeout',
            userTitle: 'Request Timed Out',
            message: `The service did not respond within ${Math.round(timeoutMs / 1000)} seconds.`,
            hint: 'Heavy CPU models (Dense FAISS / Reranker) may still be warming up. Try again shortly.',
            retryable: true,
          });
        }
        throw err;
      }
      throw new ApiError({
        kind: 'backend_unreachable',
        userTitle: 'Backend Service Unreachable',
        message: 'Could not establish a connection to the VAIDH research API.',
        hint: 'Check your network connection or confirm that the FastAPI server is running.',
        retryable: true,
      });
    } finally {
      window.clearTimeout(timer);
      if (externalSignal) externalSignal.removeEventListener('abort', onExternalAbort);
    }
  };

  if (isCacheableGet) {
    const p = execute().finally(() => inflightGets.delete(cacheKey));
    inflightGets.set(cacheKey, p);
    return p;
  }

  return execute();
}
