import React, { useRef, useState } from 'react';
import { Code2, ImagePlus, Loader2, Sparkles, X } from 'lucide-react';
import { fetchPresetScene, solveProblemImage, solveProblemText } from '../api';
import { useAppStore } from '../store';
import { VIEWER_THEMES } from '../theme';
import type { DomainType } from '../types';

interface SidebarLeftProps {
  onOpenDslEditor: () => void;
  onCloseDrawer?: () => void;
}

const DOMAIN_TABS: { id: 'all' | DomainType; label: string }[] = [
  { id: 'all', label: 'Tất cả' },
  { id: 'solid_geometry', label: 'Hình học' },
  { id: 'calculus_3d', label: 'Tích phân' },
  { id: 'oxyz', label: 'Oxyz' },
];

const MATH_SYMBOLS: { label: string; insert: string; title: string }[] = [
  { label: '⊥', insert: '⊥', title: 'Vuông góc' },
  { label: '∥', insert: '∥', title: 'Song song' },
  { label: '∠', insert: '∠', title: 'Góc' },
  { label: '△', insert: '△', title: 'Tam giác' },
  { label: '√', insert: '√', title: 'Căn bậc hai' },
  { label: 'π', insert: 'π', title: 'Số pi' },
  { label: '∫', insert: '∫', title: 'Tích phân' },
  { label: '°', insert: '°', title: 'Độ' },
  { label: '²', insert: '²', title: 'Bình phương' },
  { label: '³', insert: '³', title: 'Lập phương' },
  { label: '⇒', insert: '⇒', title: 'Suy ra' },
  { label: '∈', insert: '∈', title: 'Thuộc' },
  { label: '∩', insert: '∩', title: 'Giao nhau' },
  { label: 'α', insert: 'α', title: 'Alpha' },
  { label: 'a√2', insert: 'a√2', title: 'a căn 2' },
  { label: 'a√3/2', insert: 'a√3/2', title: 'a căn 3 trên 2' },
];

export const SidebarLeft: React.FC<SidebarLeftProps> = ({ onOpenDslEditor, onCloseDrawer }) => {
  const presets = useAppStore((s) => s.presets);
  const activePresetId = useAppStore((s) => s.activePresetId);
  const status = useAppStore((s) => s.status);
  const loading = useAppStore((s) => s.loading);
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];

  const setLoading = useAppStore((s) => s.setLoading);
  const setError = useAppStore((s) => s.setError);
  const applySolveResult = useAppStore((s) => s.applySolveResult);

  const [prompt, setPrompt] = useState(
    'Cho hình chóp S.ABCD có đáy là hình vuông cạnh a, SA ⊥ (ABCD), SA = a√2. Gọi M là trung điểm SC.',
  );
  const [domainFilter, setDomainFilter] = useState<'all' | DomainType>('all');
  const fileRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const filteredPresets =
    domainFilter === 'all' ? presets : presets.filter((p) => p.domain === domainFilter);

  const insertSymbol = (sym: string) => {
    const el = textareaRef.current;
    if (!el) {
      setPrompt((p) => p + sym);
      return;
    }
    const start = el.selectionStart ?? prompt.length;
    const end = el.selectionEnd ?? prompt.length;
    const next = prompt.slice(0, start) + sym + prompt.slice(end);
    setPrompt(next);
    requestAnimationFrame(() => {
      el.focus();
      const pos = start + sym.length;
      el.setSelectionRange(pos, pos);
    });
  };

  const handleSelectPreset = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchPresetScene(id);
      applySolveResult(res, id);
      setPrompt(res.scene.problem_statement);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được đề bài mẫu.');
    } finally {
      setLoading(false);
    }
  };

  const handleSolveText = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = prompt.trim();
    if (cleaned.length < 3) return;
    setLoading(true);
    setError(null);
    try {
      const res = await solveProblemText(cleaned, true);
      applySolveResult(res, null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi phân tích đề bài.');
    } finally {
      setLoading(false);
    }
  };

  const handleUploadImage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const res = await solveProblemImage(file, '');
      applySolveResult(res, null);
      if (res.scene.problem_statement) setPrompt(res.scene.problem_statement);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không nhận diện được ảnh.');
    } finally {
      setLoading(false);
      e.target.value = '';
    }
  };

  const hasVision = Boolean(status?.providers.find((p) => p.id === 'gemini' && p.configured));

  return (
    <aside
      className="flex flex-col h-full border-r overflow-hidden"
      style={{
        backgroundColor: theme.panelBg,
        borderColor: theme.cardBorder,
        color: theme.textPrimary,
      }}
    >
      {/* Mobile drawer header */}
      {onCloseDrawer && (
        <div
          className="flex items-center justify-between px-4 py-2.5 border-b lg:hidden"
          style={{ borderColor: theme.cardBorder }}
        >
          <span className="text-xs font-semibold">Đề bài & Mẫu THPT</span>
          <button
            type="button"
            aria-label="Đóng"
            onClick={onCloseDrawer}
            className="p-1 rounded-md cursor-pointer"
            style={{ color: theme.textMuted }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Problem Input */}
      <form
        onSubmit={handleSolveText}
        className="p-4 border-b space-y-2.5"
        style={{ borderColor: theme.cardBorder }}
      >
        <div className="flex items-center justify-between">
          <label htmlFor="problem-input" className="text-xs font-semibold" style={{ color: theme.textPrimary }}>
            Nhập đề bài Toán THPT
          </label>
          <button
            type="button"
            onClick={onOpenDslEditor}
            className="inline-flex items-center gap-1 text-[11px] font-medium cursor-pointer"
            style={{ color: theme.accent }}
          >
            <Code2 className="w-3.5 h-3.5" />
            JSON DSL
          </button>
        </div>

        <textarea
          ref={textareaRef}
          id="problem-input"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          rows={3}
          placeholder="Ví dụ: Tính thể tích khối tròn xoay y = √x, y = 0, x = 1, x = 4 quanh trục Ox..."
          className="w-full rounded-lg border px-3 py-2 text-xs focus:outline-none resize-none leading-relaxed"
          style={{
            backgroundColor: theme.cardBg,
            borderColor: theme.cardBorder,
            color: theme.textPrimary,
          }}
        />

        {/* Quick Math Symbol Toolbar */}
        <div className="space-y-1">
          <div className="text-[10px] font-medium" style={{ color: theme.textMuted }}>
            Chèn nhanh ký hiệu toán học
          </div>
          <div className="flex flex-wrap gap-1">
            {MATH_SYMBOLS.map((s) => (
              <button
                key={s.label}
                type="button"
                title={s.title}
                onClick={() => insertSymbol(s.insert)}
                className="px-1.5 py-0.5 rounded border text-[11px] font-mono font-medium transition-colors cursor-pointer hover:opacity-80"
                style={{
                  backgroundColor: theme.cardBg,
                  borderColor: theme.cardBorder,
                  color: theme.textPrimary,
                }}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 pt-0.5">
          <button
            type="submit"
            disabled={loading}
            className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg font-semibold text-xs py-2 px-3 transition-opacity hover:opacity-90 disabled:opacity-50 cursor-pointer"
            style={{
              backgroundColor: theme.accent,
              color: theme.isLight ? '#ffffff' : '#0f172a',
            }}
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            Dựng mô hình 3D
          </button>

          <input
            ref={fileRef}
            type="file"
            accept="image/*"
            onChange={handleUploadImage}
            className="hidden"
          />
          <button
            type="button"
            disabled={loading}
            onClick={() => fileRef.current?.click()}
            title={
              hasVision
                ? 'Chụp / tải ảnh đề bài (Gemini OCR)'
                : 'Cần GEMINI_API_KEY trong backend/.env để bật OCR ảnh'
            }
            className="inline-flex items-center justify-center rounded-lg border p-2 transition-opacity hover:opacity-80 cursor-pointer"
            style={{
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              color: theme.textSecondary,
            }}
          >
            <ImagePlus className="w-4 h-4" />
          </button>
        </div>
      </form>

      {/* Preset Library */}
      <div className="flex-1 flex flex-col min-h-0">
        <div className="px-4 pt-3 pb-2 space-y-2">
          <div className="text-xs font-semibold" style={{ color: theme.textPrimary }}>
            Thư viện đề mẫu (Offline 100%)
          </div>
          <div
            className="flex items-center gap-1 rounded-lg p-1 border"
            style={{ backgroundColor: theme.cardBg, borderColor: theme.cardBorder }}
          >
            {DOMAIN_TABS.map((tab) => {
              const active = domainFilter === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setDomainFilter(tab.id)}
                  className="flex-1 whitespace-nowrap text-[11px] font-medium py-1 px-1.5 rounded-md transition-colors cursor-pointer"
                  style={{
                    backgroundColor: active ? theme.accentSoft : 'transparent',
                    color: active ? theme.accent : theme.textMuted,
                  }}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-3 pb-4 space-y-1.5">
          {filteredPresets.map((p) => {
            const active = activePresetId === p.id;
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => handleSelectPreset(p.id)}
                className="w-full text-left rounded-lg px-3 py-2.5 border transition-colors cursor-pointer"
                style={{
                  backgroundColor: active ? theme.accentSoft : theme.cardBg,
                  borderColor: active ? theme.accent : theme.cardBorder,
                  color: theme.textPrimary,
                }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold leading-snug">{p.title}</span>
                  <span className="text-[10px] font-mono shrink-0" style={{ color: theme.textMuted }}>
                    {p.grade}
                  </span>
                </div>
                <p className="text-[11px] mt-1 line-clamp-2 leading-relaxed" style={{ color: theme.textMuted }}>
                  {p.category}
                </p>
              </button>
            );
          })}
        </div>
      </div>
    </aside>
  );
};
