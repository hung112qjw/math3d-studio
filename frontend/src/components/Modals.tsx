import React, { useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, Play, X, XCircle } from 'lucide-react';
import { compileDirectDSL } from '../api';
import { useAppStore } from '../store';
import { VIEWER_THEMES } from '../theme';

interface DSLEditorModalProps {
  open: boolean;
  onClose: () => void;
}

export const DSLEditorModal: React.FC<DSLEditorModalProps> = ({ open, onClose }) => {
  const dslRaw = useAppStore((s) => s.dslRaw);
  const applySolveResult = useAppStore((s) => s.applySolveResult);
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];
  const [text, setText] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (open && dslRaw) {
      setText(JSON.stringify(dslRaw, null, 2));
      setErr(null);
    }
  }, [open, dslRaw]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const handleCompile = async () => {
    setErr(null);
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(text) as Record<string, unknown>;
    } catch (e) {
      setErr(`JSON không hợp lệ: ${e instanceof Error ? e.message : String(e)}`);
      return;
    }
    setSubmitting(true);
    try {
      const res = await compileDirectDSL(parsed);
      applySolveResult(res, null);
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Lỗi kiểm chứng SymPy.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center backdrop-blur-sm p-4"
      style={{ backgroundColor: theme.isLight ? 'rgba(15, 23, 42, 0.45)' : 'rgba(0, 0, 0, 0.68)' }}
      role="dialog"
      aria-modal="true"
      aria-label="Trình chỉnh sửa Math DSL"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="w-full max-w-3xl max-h-[88vh] flex flex-col rounded-xl border shadow-2xl overflow-hidden"
        style={{
          backgroundColor: theme.panelBg,
          borderColor: theme.cardBorder,
          color: theme.textPrimary,
        }}
      >
        <div
          className="flex items-center justify-between px-4 py-3 border-b"
          style={{ borderColor: theme.cardBorder }}
        >
          <div>
            <h3 className="text-sm font-semibold" style={{ color: theme.textPrimary }}>
              Trình chỉnh sửa Math DSL (JSON)
            </h3>
            <p className="text-[11px]" style={{ color: theme.textMuted }}>
              Chỉnh sửa trực tiếp JSON và gửi qua SymPy Kernel để giải lại tọa độ 3D.
            </p>
          </div>
          <button
            type="button"
            aria-label="Đóng"
            onClick={onClose}
            className="p-1.5 rounded-lg transition-opacity hover:opacity-80 cursor-pointer"
            style={{ color: theme.textMuted, backgroundColor: theme.cardBg }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 p-4 min-h-0 flex flex-col gap-2">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            spellCheck={false}
            className="flex-1 min-h-[340px] w-full rounded-lg border p-3 font-mono text-xs focus:outline-none leading-relaxed"
            style={{
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              color: theme.textPrimary,
            }}
          />
          {err && (
            <div
              className="rounded-lg border px-3 py-2 text-xs"
              style={{
                backgroundColor: theme.errorBg,
                borderColor: theme.errorBorder,
                color: theme.errorText,
              }}
            >
              {err}
            </div>
          )}
        </div>

        <div
          className="flex items-center justify-end gap-2 px-4 py-3 border-t"
          style={{ borderColor: theme.cardBorder }}
        >
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border px-3 py-1.5 text-xs font-medium transition-opacity hover:opacity-85 cursor-pointer"
            style={{
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              color: theme.textSecondary,
            }}
          >
            Đóng
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={handleCompile}
            className="inline-flex items-center gap-1.5 rounded-lg font-semibold px-3.5 py-1.5 text-xs transition-opacity hover:opacity-90 disabled:opacity-50 cursor-pointer"
            style={{
              backgroundColor: theme.accent,
              color: theme.isLight ? '#ffffff' : '#0f172a',
            }}
          >
            <Play className="w-3.5 h-3.5" />
            Biên dịch SymPy
          </button>
        </div>
      </div>
    </div>
  );
};

interface ApiKeyModalProps {
  open: boolean;
  onClose: () => void;
}

export const ApiKeyModal: React.FC<ApiKeyModalProps> = ({ open, onClose }) => {
  const status = useAppStore((s) => s.status);
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center backdrop-blur-sm p-4"
      style={{ backgroundColor: theme.isLight ? 'rgba(15, 23, 42, 0.45)' : 'rgba(0, 0, 0, 0.68)' }}
      role="dialog"
      aria-modal="true"
      aria-label="Trạng thái AI Gateway & API Keys"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="w-full max-w-lg rounded-xl border shadow-2xl overflow-hidden"
        style={{
          backgroundColor: theme.panelBg,
          borderColor: theme.cardBorder,
          color: theme.textPrimary,
        }}
      >
        <div
          className="flex items-center justify-between px-4 py-3 border-b"
          style={{ borderColor: theme.cardBorder }}
        >
          <div className="flex items-center gap-2">
            <KeyRound className="w-4 h-4" style={{ color: theme.accent }} />
            <h3 className="text-sm font-semibold" style={{ color: theme.textPrimary }}>
              Trạng thái AI Gateway & API Keys
            </h3>
          </div>
          <button
            type="button"
            aria-label="Đóng"
            onClick={onClose}
            className="p-1.5 rounded-lg transition-opacity hover:opacity-80 cursor-pointer"
            style={{ color: theme.textMuted, backgroundColor: theme.cardBg }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-4 space-y-4 text-xs" style={{ color: theme.textSecondary }}>
          <div className="space-y-2">
            {status?.providers.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between rounded-lg border px-3 py-2.5"
                style={{ backgroundColor: theme.cardBg, borderColor: theme.cardBorder }}
              >
                <div>
                  <div className="font-semibold" style={{ color: theme.textPrimary }}>
                    {p.priority}. {p.name}
                  </div>
                  <div className="text-[11px] font-mono" style={{ color: theme.textMuted }}>
                    {p.model}
                  </div>
                </div>
                {p.configured ? (
                  <span
                    className="inline-flex items-center gap-1 font-medium"
                    style={{ color: theme.isLight ? '#047857' : '#6ee7b7' }}
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    Đã bật
                  </span>
                ) : (
                  <span
                    className="inline-flex items-center gap-1 font-medium"
                    style={{ color: theme.textMuted }}
                  >
                    <XCircle className="w-4 h-4" />
                    Chưa có key
                  </span>
                )}
              </div>
            ))}
          </div>

          <div
            className="rounded-lg border p-3 space-y-1.5"
            style={{ backgroundColor: theme.cardBg, borderColor: theme.cardBorder }}
          >
            <div className="font-semibold" style={{ color: theme.textPrimary }}>
              Cách kích hoạt API sau này:
            </div>
            <p className="leading-relaxed" style={{ color: theme.textSecondary }}>
              Sao chép{' '}
              <code className="font-mono" style={{ color: theme.katexColor }}>
                D:\math3d-studio\backend\.env.example
              </code>{' '}
              thành{' '}
              <code className="font-mono" style={{ color: theme.katexColor }}>
                .env
              </code>
              , dán key vào các dòng dưới rồi khởi động lại backend:
            </p>
            <pre
              className="rounded border p-2 font-mono text-[11px] overflow-x-auto"
              style={{
                backgroundColor: theme.appBg,
                borderColor: theme.cardBorder,
                color: theme.textPrimary,
              }}
            >
{`GEMINI_API_KEY=your_google_ai_studio_key
GROQ_API_KEY=your_groq_key
OPENROUTER_API_KEY=your_openrouter_key`}
            </pre>
            <p className="text-[11px]" style={{ color: theme.textMuted }}>
              Cache hiện tại:{' '}
              <span className="font-mono font-medium" style={{ color: theme.accent }}>
                {status?.cache_backend ?? 'sqlite-local'}
              </span>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
