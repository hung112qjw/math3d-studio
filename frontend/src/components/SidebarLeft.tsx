import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, Code2, ImagePlus, Loader2, Sparkles, X } from 'lucide-react';
import { fetchPresetScene, isAbortError, solveProblemImage, solveProblemText } from '../api';
import { useAppStore } from '../store';
import { VIEWER_THEMES } from '../theme';
import type { DomainType } from '../types';

interface SidebarLeftProps {
  onOpenDslEditor: () => void;
  onCloseDrawer?: () => void;
}

const MAX_IMAGE_BYTES = 8 * 1024 * 1024;
const ALLOWED_IMAGE_EXT_RE = /\.(png|jpe?g|webp|gif|bmp|heic|heif)$/i;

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
  const loadingMessage = useAppStore((s) => s.loadingMessage);
  const error = useAppStore((s) => s.error);
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];

  const setLoading = useAppStore((s) => s.setLoading);
  const setLoadingMessage = useAppStore((s) => s.setLoadingMessage);
  const beginRequest = useAppStore((s) => s.beginRequest);
  const setError = useAppStore((s) => s.setError);
  const applySolveResult = useAppStore((s) => s.applySolveResult);

  const [prompt, setPrompt] = useState(
    'Cho hình chóp S.ABCD có đáy là hình vuông cạnh a, SA ⊥ (ABCD), SA = a√2. Gọi M là trung điểm SC.',
  );
  const [localError, setLocalError] = useState<string | null>(null);
  const [pendingImage, setPendingImage] = useState<File | null>(null);
  const [pendingImageUrl, setPendingImageUrl] = useState<string | null>(null);
  const [imageNote, setImageNote] = useState('');
  const [domainFilter, setDomainFilter] = useState<'all' | DomainType>('all');
  const fileRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!pendingImage) {
      setPendingImageUrl(null);
      return;
    }
    const url = URL.createObjectURL(pendingImage);
    setPendingImageUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [pendingImage]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, []);

  const filteredPresets =
    domainFilter === 'all' ? presets : presets.filter((p) => p.domain === domainFilter);

  const insertSymbol = (sym: string) => {
    const el = textareaRef.current;
    setLocalError(null);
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
    abortRef.current?.abort();
    abortRef.current = null;
    const reqId = beginRequest();
    setLocalError(null);
    setError(null);
    setLoadingMessage('Đang tải đề bài mẫu...');
    setLoading(true);
    try {
      const res = await fetchPresetScene(id);
      if (useAppStore.getState().requestNonce !== reqId) return;
      applySolveResult(res, id);
      setPrompt(res.scene.problem_statement);
    } catch (err) {
      if (useAppStore.getState().requestNonce !== reqId) return;
      setError(err instanceof Error ? err.message : 'Không tải được đề bài mẫu.');
    } finally {
      if (useAppStore.getState().requestNonce === reqId) {
        setLoading(false);
      }
    }
  };

  const submitTextProblem = async () => {
    const cleaned = prompt.trim();
    if (cleaned.length < 3) {
      setLocalError('Vui lòng nhập đề bài tối thiểu 3 ký tự trước khi dựng mô hình.');
      textareaRef.current?.focus();
      return;
    }
    if (cleaned.length > 4000) {
      setLocalError('Đề bài vượt quá 4.000 ký tự. Vui lòng rút gọn nội dung.');
      textareaRef.current?.focus();
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = beginRequest();

    setLocalError(null);
    setError(null);
    setLoadingMessage('Đang phân tích đề bài...');
    setLoading(true);

    try {
      const res = await solveProblemText(cleaned, true, controller.signal);
      if (controller.signal.aborted || useAppStore.getState().requestNonce !== reqId) return;
      applySolveResult(res, null);
    } catch (err) {
      if (
        isAbortError(err) ||
        controller.signal.aborted ||
        useAppStore.getState().requestNonce !== reqId
      ) {
        return;
      }
      setError(err instanceof Error ? err.message : 'Lỗi phân tích đề bài.');
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      if (useAppStore.getState().requestNonce === reqId) {
        setLoading(false);
      }
    }
  };

  const handleSolveText = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    await submitTextProblem();
  };

  const handleUploadImage = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    if (file.size === 0) {
      setLocalError('Tệp ảnh rỗng (0 byte). Vui lòng chọn ảnh đề bài hợp lệ.');
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setLocalError('Kích thước ảnh vượt quá giới hạn 8 MB. Vui lòng nén hoặc chọn ảnh nhỏ hơn.');
      return;
    }

    const isImageMime = file.type.startsWith('image/');
    const isOctetImage =
      file.type === 'application/octet-stream' && ALLOWED_IMAGE_EXT_RE.test(file.name);
    const hasImageExt = !file.type && ALLOWED_IMAGE_EXT_RE.test(file.name);
    if (!isImageMime && !isOctetImage && !hasImageExt) {
      setLocalError('Định dạng tệp không hợp lệ. Vui lòng chọn ảnh PNG, JPG, WebP hoặc GIF.');
      return;
    }

    setLocalError(null);
    setError(null);
    setPendingImage(file);
  };

  const clearPendingImage = () => {
    setPendingImage(null);
    setImageNote('');
  };

  const submitImageProblem = async () => {
    if (!pendingImage || loading) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = beginRequest();

    const trimmedNote = imageNote.trim();
    setLocalError(null);
    setError(null);
    setLoadingMessage(
      trimmedNote
        ? `Đang nhận diện & giải: "${trimmedNote}"...`
        : 'Đang nhận diện ảnh đề bài...',
    );
    setLoading(true);

    try {
      const res = await solveProblemImage(pendingImage, trimmedNote, controller.signal);
      if (controller.signal.aborted || useAppStore.getState().requestNonce !== reqId) return;
      applySolveResult(res, null);
      if (res.scene.problem_statement) setPrompt(res.scene.problem_statement);
    } catch (err) {
      if (
        isAbortError(err) ||
        controller.signal.aborted ||
        useAppStore.getState().requestNonce !== reqId
      ) {
        return;
      }
      setError(err instanceof Error ? err.message : 'Không nhận diện được ảnh đề bài.');
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      if (useAppStore.getState().requestNonce === reqId) {
        setLoading(false);
      }
    }
  };

  const hasVision = Boolean(status?.providers.find((p) => p.id === 'gemini' && p.configured));
  const errorBoxStyle = {
    backgroundColor: theme.isLight ? 'rgba(220, 38, 38, 0.08)' : 'rgba(248, 113, 113, 0.14)',
    borderColor: theme.isLight ? 'rgba(220, 38, 38, 0.35)' : 'rgba(248, 113, 113, 0.4)',
    color: theme.isLight ? '#991b1b' : '#fecaca',
  };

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

      {/* Mobile-drawer-only server/request error banner (§3.2 Single-Error-Banner Contract) */}
      {error && onCloseDrawer && (
        <div
          role="alert"
          className="mx-4 mt-3 rounded-lg border px-3 py-2 text-[11px] leading-relaxed flex items-start justify-between gap-2 lg:hidden"
          style={errorBoxStyle}
        >
          <span className="flex items-start gap-1.5 min-w-0">
            <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span className="break-words">{error}</span>
          </span>
          <button
            type="button"
            onClick={() => setError(null)}
            className="text-[11px] underline shrink-0 cursor-pointer"
            style={{ color: errorBoxStyle.color }}
          >
            Ẩn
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
          onChange={(e) => {
            setPrompt(e.target.value);
            if (localError) setLocalError(null);
          }}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
              e.preventDefault();
              if (!loading) {
                void submitTextProblem();
              }
            }
          }}
          rows={3}
          placeholder="Ví dụ: Tính thể tích khối tròn xoay y = √x, y = 0, x = 1, x = 4 quanh trục Ox..."
          className="w-full rounded-lg border px-3 py-2 text-xs focus:outline-none resize-none leading-relaxed"
          style={{
            backgroundColor: theme.cardBg,
            borderColor: localError ? errorBoxStyle.borderColor : theme.cardBorder,
            color: theme.textPrimary,
          }}
        />

        {/* Quick Math Symbol Toolbar */}
        <div className="space-y-1">
          <div className="flex items-center justify-between gap-2 text-[10px] font-medium" style={{ color: theme.textMuted }}>
            <span>Chèn nhanh ký hiệu toán học</span>
            <span className="hidden sm:inline font-mono opacity-80">Ctrl+Enter để gửi</span>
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

        {/* Inline form-local validation error */}
        {localError && (
          <div
            role="alert"
            className="rounded-lg border px-2.5 py-1.5 text-[11px] leading-relaxed flex items-start justify-between gap-2"
            style={errorBoxStyle}
          >
            <span className="flex items-start gap-1.5 min-w-0">
              <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span>{localError}</span>
            </span>
            <button
              type="button"
              onClick={() => setLocalError(null)}
              className="text-[10px] underline shrink-0 cursor-pointer"
              style={{ color: errorBoxStyle.color }}
            >
              Ẩn
            </button>
          </div>
        )}

        {/* Pending OCR Image card with problem selector note */}
        {pendingImage && (
          <div
            className="rounded-lg border p-2.5 space-y-2"
            style={{
              backgroundColor: theme.cardBg,
              borderColor: theme.accent,
            }}
          >
            <div className="flex items-center gap-2">
              {pendingImageUrl && (
                <img
                  src={pendingImageUrl}
                  alt="Ảnh đề bài đã chọn"
                  className="w-11 h-11 rounded object-cover border shrink-0"
                  style={{ borderColor: theme.cardBorder }}
                />
              )}
              <div className="min-w-0 flex-1">
                <p className="text-[11px] font-semibold truncate" style={{ color: theme.textPrimary }}>
                  {pendingImage.name}
                </p>
                <p className="text-[10px]" style={{ color: theme.textMuted }}>
                  {(pendingImage.size / 1024).toFixed(0)} KB — ghi rõ bài cần giải bên dưới
                </p>
              </div>
              <button
                type="button"
                aria-label="Xóa ảnh đã chọn"
                onClick={clearPendingImage}
                disabled={loading}
                className="p-1 rounded hover:opacity-80 cursor-pointer shrink-0 disabled:opacity-50"
                style={{ color: theme.textMuted }}
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>

            <input
              type="text"
              value={imageNote}
              onChange={(e) => setImageNote(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  void submitImageProblem();
                }
              }}
              placeholder="Cần giải bài nào? VD: Câu 3, Bài 2 ý b, câu cuối..."
              aria-label="Chỉ định bài cần giải trong ảnh"
              className="w-full rounded-md border px-2.5 py-1.5 text-[11px] focus:outline-none focus:ring-1"
              style={{
                backgroundColor: theme.panelBg,
                borderColor: theme.cardBorder,
                color: theme.textPrimary,
              }}
            />

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={loading}
                onClick={() => void submitImageProblem()}
                className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-md font-semibold text-[11px] py-1.5 px-2.5 hover:opacity-90 disabled:opacity-50 cursor-pointer"
                style={{
                  backgroundColor: theme.accent,
                  color: theme.isLight ? '#ffffff' : '#0f172a',
                }}
              >
                {loading ? <Loader2 className="w-3 h-3 animate-spin" /> : <Sparkles className="w-3 h-3" />}
                Giải từ ảnh này
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={() => fileRef.current?.click()}
                className="px-2 py-1.5 rounded-md border text-[11px] font-medium hover:opacity-80 cursor-pointer shrink-0"
                style={{
                  backgroundColor: theme.panelBg,
                  borderColor: theme.cardBorder,
                  color: theme.textSecondary,
                }}
              >
                Đổi ảnh
              </button>
            </div>
          </div>
        )}

        <div className="flex items-center gap-2 pt-0.5">
          <button
            type="submit"
            disabled={loading}
            className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg font-semibold text-xs py-2 px-3 transition-opacity hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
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
            aria-label="Tải ảnh đề bài OCR"
            onClick={() => fileRef.current?.click()}
            title={
              hasVision
                ? 'Chụp / tải ảnh đề bài (Gemini OCR, tối đa 8 MB)'
                : 'Cần GEMINI_API_KEY trong backend/.env để bật OCR ảnh'
            }
            className="shrink-0 inline-flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-medium whitespace-nowrap transition-opacity hover:opacity-80 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            style={{
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              color: theme.textSecondary,
            }}
          >
            <ImagePlus className="w-3.5 h-3.5" />
            <span>Ảnh OCR</span>
          </button>
        </div>

        {/* Explicit loading status message */}
        {loading && (
          <div
            role="status"
            aria-live="polite"
            className="flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium"
            style={{
              backgroundColor: theme.accentSoft,
              borderColor: theme.cardBorder,
              color: theme.accent,
            }}
          >
            <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
            <span>{loadingMessage ?? 'Đang xử lý đề bài...'}</span>
          </div>
        )}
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
