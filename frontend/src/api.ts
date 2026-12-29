import type { PresetSummary, ProviderStatusResponse, SolveResponse } from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err?.detail) message = err.detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export async function fetchStatus(): Promise<ProviderStatusResponse> {
  const res = await fetch(`${API_BASE}/api/status`);
  return handleJson<ProviderStatusResponse>(res);
}

export async function fetchPresets(): Promise<PresetSummary[]> {
  const res = await fetch(`${API_BASE}/api/presets`);
  return handleJson<PresetSummary[]>(res);
}

export async function fetchPresetScene(presetId: string): Promise<SolveResponse> {
  const res = await fetch(`${API_BASE}/api/presets/${encodeURIComponent(presetId)}`);
  return handleJson<SolveResponse>(res);
}

export async function solveProblemText(problemText: string, useCache = true): Promise<SolveResponse> {
  const res = await fetch(`${API_BASE}/api/solve/text`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ problem_text: problemText, use_cache: useCache }),
  });
  return handleJson<SolveResponse>(res);
}

export async function solveProblemImage(file: File, note = ''): Promise<SolveResponse> {
  const form = new FormData();
  form.append('file', file);
  form.append('note', note);
  const res = await fetch(`${API_BASE}/api/solve/image`, {
    method: 'POST',
    body: form,
  });
  return handleJson<SolveResponse>(res);
}

export async function compileDirectDSL(dsl: Record<string, unknown>): Promise<SolveResponse> {
  const res = await fetch(`${API_BASE}/api/compile-dsl`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dsl }),
  });
  return handleJson<SolveResponse>(res);
}
