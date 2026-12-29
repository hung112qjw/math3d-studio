import React, { useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, Play, X, XCircle } from 'lucide-react';
import { compileDirectDSL } from '../api';
import { useAppStore } from '../store';

interface DSLEditorModalProps {
  open: boolean;
  onClose: () => void;
}

export const DSLEditorModal: React.FC<DSLEditorModalProps> = ({ open, onClose }) => {
  const dslRaw = useAppStore((s) => s.dslRaw);
  const applySolveResult = useAppStore((s) => s.applySolveResult);
  const [text, setText] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (open && dslRaw) {
      setText(JSON.stringify(dslRaw, null, 2));
      setErr(null);
    }
  }, [open, dslRaw]);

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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4" role="dialog" aria-modal="true" aria-label="Trình chỉnh sửa Math DSL">
      <div className="w-full max-w-3xl max-h-[88vh] flex flex-col rounded-xl bg-[#111622] border border-slate-700 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-slate-800">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Trình chỉnh sửa Math DSL (JSON)</h3>
            <p className="text-[11px] text-slate-400">
              Chỉnh sửa trực tiếp JSON và gửi qua SymPy Kernel để giải lại tọa độ 3D.
            </p>
          </div>
          <button
            type="button"
            aria-label="Đóng"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 p-4 min-h-0 flex flex-col gap-2">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            spellCheck={false}
            className="flex-1 min-h-[340px] w-full rounded-lg bg-[#0b0e14] border border-slate-700 p-3 font-mono text-xs text-sky-100 focus:outline-none focus:border-sky-500 leading-relaxed"
          />
          {err && (
            <div className="rounded-lg bg-red-500/10 border border-red-500/40 px-3 py-2 text-xs text-red-200">
              {err}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 px-4 py-3 border-t border-slate-800">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800 cursor-pointer"
          >
            Đóng
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={handleCompile}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold px-3.5 py-1.5 text-xs cursor-pointer"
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
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4" role="dialog" aria-modal="true" aria-label="Trạng thái AI Gateway & API Keys">
      <div className="w-full max-w-lg rounded-xl bg-[#111622] border border-slate-700 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-sky-400" />
            <h3 className="text-sm font-semibold text-slate-100">Trạng thái AI Gateway & API Keys</h3>
          </div>
          <button
            type="button"
            aria-label="Đóng"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-4 space-y-4 text-xs text-slate-300">
          <div className="space-y-2">
            {status?.providers.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between rounded-lg bg-[#0b0e14] border border-slate-800 px-3 py-2.5"
              >
                <div>
                  <div className="font-semibold text-slate-100">
                    {p.priority}. {p.name}
                  </div>
                  <div className="text-[11px] font-mono text-slate-400">{p.model}</div>
                </div>
                {p.configured ? (
                  <span className="inline-flex items-center gap-1 text-emerald-400 font-medium">
                    <CheckCircle2 className="w-4 h-4" />
                    Đã bật
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-slate-500 font-medium">
                    <XCircle className="w-4 h-4" />
                    Chưa có key
                  </span>
                )}
              </div>
            ))}
          </div>

          <div className="rounded-lg bg-[#0b0e14] border border-slate-800 p-3 space-y-1.5">
            <div className="font-semibold text-slate-200">Cách kích hoạt API sau này:</div>
            <p className="text-slate-400 leading-relaxed">
              Sao chép <code className="text-sky-300">D:\math3d-studio\backend\.env.example</code> thành{' '}
              <code className="text-sky-300">.env</code>, dán key vào các dòng dưới rồi khởi động lại backend:
            </p>
            <pre className="rounded bg-slate-950 p-2 font-mono text-[11px] text-sky-200 overflow-x-auto">
{`GEMINI_API_KEY=your_google_ai_studio_key
GROQ_API_KEY=your_groq_key
OPENROUTER_API_KEY=your_openrouter_key`}
            </pre>
            <p className="text-[11px] text-slate-400">
              Cache hiện tại: <span className="font-mono text-sky-300">{status?.cache_backend ?? 'sqlite-local'}</span>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
