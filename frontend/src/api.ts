import type { PresetSummary, ProviderStatusResponse, SolveResponse } from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');
const SOLVE_TIMEOUT_MS = 65_000;
const METADATA_TIMEOUT_MS = 15_000;

interface FastApiValidationItem {
  msg?: unknown;
  loc?: unknown;
}

export function isAbortError(err: unknown): boolean {
  return (
    (err instanceof DOMException && err.name === 'AbortError') ||
    (err instanceof Error && err.name === 'AbortError')
  );
}

function formatValidationItem(item: unknown): string | null {
  if (typeof item === 'string') {
    const trimmed = item.trim();
    return trimmed || null;
  }
  if (typeof item === 'object' && item !== null) {
    const candidate = item as FastApiValidationItem;
    if (typeof candidate.msg === 'string' && candidate.msg.trim()) {
      const field = Array.isArray(candidate.loc)
        ? candidate.loc
            .filter((part): part is string => typeof part === 'string' && part !== 'body')
            .join('.')
        : '';
      return field ? `${field}: ${candidate.msg.trim()}` : candidate.msg.trim();
    }
    try {
      return JSON.stringify(item);
    } catch {
      return null;
    }
  }
  return null;
}

function extractErrorDetail(payload: unknown): string | null {
  if (typeof payload === 'string') {
    const trimmed = payload.trim();
    return trimmed || null;
  }
  if (typeof payload !== 'object' || payload === null) {
    return null;
  }

  const record = payload as Record<string, unknown>;
  const detail = record.detail;

  if (typeof detail === 'string') {
    const trimmed = detail.trim();
    return trimmed || null;
  }

  if (Array.isArray(detail)) {
    const parts = detail
      .map(formatValidationItem)
      .filter((msg): msg is string => Boolean(msg));
    if (parts.length > 0) {
      return Array.from(new Set(parts)).join('; ');
    }
  } else if (typeof detail === 'object' && detail !== null) {
    const nested = formatValidationItem(detail);
    if (nested) return nested;
  }

  if (typeof record.message === 'string' && record.message.trim()) {
    return record.message.trim();
  }
  if (typeof record.error === 'string' && record.error.trim()) {
    return record.error.trim();
  }

  return null;
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Lỗi máy chủ (HTTP ${res.status})`;
    try {
      const rawText = (await res.text()).trim();
      if (rawText) {
        try {
          const parsed: unknown = JSON.parse(rawText);
          const extracted = extractErrorDetail(parsed);
          if (extracted) {
            message = extracted;
          }
        } catch {
          const cleaned = rawText.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
          if (
            (res.status === 502 || res.status === 503 || res.status === 504) &&
            (!cleaned || /bad gateway|gateway time-?out|proxy|service unavailable/i.test(cleaned))
          ) {
            message = `Máy chủ Backend tạm thời không phản hồi (HTTP ${res.status}). Vui lòng thử lại.`;
          } else if (cleaned) {
            message = cleaned.length > 220 ? `${cleaned.slice(0, 220)}…` : cleaned;
          }
        }
      }
    } catch {
      // keep HTTP status fallback
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number,
  externalSignal?: AbortSignal,
): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => {
    controller.abort(externalSignal?.reason);
  };

  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason);
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const timer = globalThis.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err) {
    if (timedOut) {
      throw new Error(
        timeoutMs >= 60_000
          ? 'Hệ thống xử lý quá thời gian chờ (65 giây). Vui lòng thử lại hoặc rút gọn đề bài.'
          : 'Kết nối máy chủ quá thời gian chờ. Vui lòng thử lại.',
      );
    }
    if (externalSignal?.aborted) {
      throw err instanceof Error && err.name === 'AbortError'
        ? err
        : new DOMException('Yêu cầu đã bị hủy', 'AbortError');
    }
    if (isAbortError(err)) {
      throw new Error('Yêu cầu đã bị hủy hoặc quá thời gian chờ.');
    }
    if (err instanceof TypeError) {
      throw new Error('Không thể kết nối tới máy chủ Backend. Vui lòng kiểm tra kết nối mạng.');
    }
    throw err;
  } finally {
    globalThis.clearTimeout(timer);
    externalSignal?.removeEventListener('abort', onExternalAbort);
  }
}

export async function fetchStatus(): Promise<ProviderStatusResponse> {
  const res = await fetchWithTimeout(`${API_BASE}/api/status`, {}, METADATA_TIMEOUT_MS);
  return handleJson<ProviderStatusResponse>(res);
}

export async function fetchPresets(): Promise<PresetSummary[]> {
  const res = await fetchWithTimeout(`${API_BASE}/api/presets`, {}, METADATA_TIMEOUT_MS);
  return handleJson<PresetSummary[]>(res);
}

export async function fetchPresetScene(presetId: string): Promise<SolveResponse> {
  const res = await fetchWithTimeout(
    `${API_BASE}/api/presets/${encodeURIComponent(presetId)}`,
    {},
    METADATA_TIMEOUT_MS,
  );
  return handleJson<SolveResponse>(res);
}

export async function solveProblemText(
  problemText: string,
  useCache = true,
  signal?: AbortSignal,
): Promise<SolveResponse> {
  const res = await fetchWithTimeout(
    `${API_BASE}/api/solve/text`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ problem_text: problemText, use_cache: useCache }),
    },
    SOLVE_TIMEOUT_MS,
    signal,
  );
  return handleJson<SolveResponse>(res);
}

export async function solveProblemImage(
  file: File,
  note = '',
  signal?: AbortSignal,
): Promise<SolveResponse> {
  const form = new FormData();
  form.append('file', file);
  form.append('note', note);
  const res = await fetchWithTimeout(
    `${API_BASE}/api/solve/image`,
    {
      method: 'POST',
      body: form,
    },
    SOLVE_TIMEOUT_MS,
    signal,
  );
  return handleJson<SolveResponse>(res);
}

export async function compileDirectDSL(dsl: Record<string, unknown>): Promise<SolveResponse> {
  const res = await fetchWithTimeout(
    `${API_BASE}/api/compile-dsl`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dsl }),
    },
    METADATA_TIMEOUT_MS,
  );
  return handleJson<SolveResponse>(res);
}
