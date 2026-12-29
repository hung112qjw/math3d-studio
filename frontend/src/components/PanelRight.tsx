import React from 'react';
import { Calculator, Compass, Layers, X } from 'lucide-react';
import { useAppStore } from '../store';
import { VIEWER_THEMES } from '../theme';
import { MathBlock, MathText } from './MathText';

const SOURCE_LABELS: Record<string, string> = {
  preset: 'Đề mẫu SymPy',
  cache: 'Cache SHA-256',
  local_parser: 'Parser cục bộ + SymPy',
  gemini: 'Gemini AI + SymPy',
  groq: 'Groq AI + SymPy',
  openrouter: 'OpenRouter + SymPy',
  direct_dsl: 'JSON DSL + SymPy',
};

interface PanelRightProps {
  onCloseDrawer?: () => void;
}

export const PanelRight: React.FC<PanelRightProps> = ({ onCloseDrawer }) => {
  const scene = useAppStore((s) => s.scene);
  const source = useAppStore((s) => s.source);
  const warning = useAppStore((s) => s.warning);
  const activeStepId = useAppStore((s) => s.activeStepId);
  const setActiveStepId = useAppStore((s) => s.setActiveStepId);
  const focusStepPlane = useAppStore((s) => s.focusStepPlane);
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];

  if (!scene) {
    return (
      <aside
        className="flex flex-col h-full border-l p-4 text-xs"
        style={{ backgroundColor: theme.panelBg, borderColor: theme.cardBorder, color: theme.textMuted }}
      >
        Chưa có dữ liệu lời giải.
      </aside>
    );
  }

  return (
    <aside
      className="flex flex-col h-full border-l overflow-y-auto"
      style={{
        backgroundColor: theme.panelBg,
        borderColor: theme.cardBorder,
        color: theme.textPrimary,
      }}
    >
      {onCloseDrawer && (
        <div
          className="flex items-center justify-between px-4 py-2.5 border-b lg:hidden"
          style={{ borderColor: theme.cardBorder }}
        >
          <span className="text-xs font-semibold">Kết quả & Lời giải</span>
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

      {/* Header */}
      <div className="p-4 border-b space-y-2" style={{ borderColor: theme.cardBorder }}>
        <div className="flex items-center justify-between gap-2">
          <span
            className="inline-flex items-center gap-1.5 text-[11px] font-mono font-medium"
            style={{ color: theme.accent }}
          >
            <Layers className="w-3.5 h-3.5" />
            {source ? SOURCE_LABELS[source] ?? source : 'SymPy'}
          </span>
        </div>
        <h2 className="text-sm font-bold leading-snug">
          <MathText text={scene.title} />
        </h2>
        {scene.problem_statement && (
          <div className="text-xs leading-relaxed" style={{ color: theme.textSecondary }}>
            <MathText text={scene.problem_statement} />
          </div>
        )}
        {warning && (
          <div className="rounded-lg bg-amber-500/10 border border-amber-500/40 px-2.5 py-2 text-[11px] leading-relaxed text-amber-700 dark:text-amber-200">
            <span style={{ color: theme.isLight ? '#92400e' : '#fde68a' }}>{warning}</span>
          </div>
        )}
      </div>

      {/* SymPy Metrics */}
      {scene.metrics.length > 0 && (
        <div className="p-4 border-b space-y-2.5" style={{ borderColor: theme.cardBorder }}>
          <div className="flex items-center gap-1.5 text-xs font-semibold">
            <Calculator className="w-3.5 h-3.5" style={{ color: theme.accent }} />
            Kết quả tính toán chính xác (SymPy)
          </div>
          <div className="grid grid-cols-1 gap-2">
            {scene.metrics.map((m, idx) => (
              <div
                key={idx}
                className="rounded-lg border px-3 py-2 flex flex-col gap-1"
                style={{ backgroundColor: theme.cardBg, borderColor: theme.cardBorder }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px]" style={{ color: theme.textMuted }}>
                    {m.label}
                  </span>
                  <span className="text-xs font-mono font-semibold" style={{ color: theme.accent }}>
                    {m.value}
                  </span>
                </div>
                {m.latex && (
                  <div
                    className="text-sm pt-1 leading-relaxed break-words rounded px-2 py-1"
                    style={{
                      backgroundColor: theme.isLight ? 'rgba(2, 132, 199, 0.05)' : 'rgba(56, 189, 248, 0.06)',
                      color: theme.textPrimary,
                    }}
                  >
                    <MathBlock latex={m.latex} />
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Interactive Solution Steps */}
      <div className="p-4 space-y-2.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-xs font-semibold">
            <Compass className="w-3.5 h-3.5" style={{ color: theme.edgeHighlight }} />
            Lời giải từng bước
          </div>
          {activeStepId !== null && (
            <button
              type="button"
              onClick={() => setActiveStepId(activeStepId)}
              className="text-[11px] font-medium cursor-pointer"
              style={{ color: theme.accent }}
            >
              Xem toàn bộ
            </button>
          )}
        </div>

        {scene.steps.length === 0 ? (
          <p className="text-xs" style={{ color: theme.textMuted }}>
            Mô hình này không có bước giải kèm theo. Bạn có thể tự xoay và kiểm tra góc nhìn 3D.
          </p>
        ) : (
          <div className="space-y-2">
            {scene.steps.map((st) => {
              const isActive = activeStepId === st.step_id;
              return (
                <button
                  key={st.step_id}
                  type="button"
                  onClick={() => setActiveStepId(st.step_id)}
                  className="w-full text-left rounded-lg p-3 border transition-colors cursor-pointer"
                  style={{
                    backgroundColor: isActive ? 'rgba(245, 158, 11, 0.14)' : theme.cardBg,
                    borderColor: isActive ? theme.edgeHighlight : theme.cardBorder,
                  }}
                >
                  <div className="flex items-center gap-2">
                    <span
                      className="w-5 h-5 rounded-full text-[11px] font-mono font-bold flex items-center justify-center shrink-0"
                      style={{
                        backgroundColor: isActive ? theme.edgeHighlight : theme.cardBorder,
                        color: isActive ? (theme.isLight ? '#ffffff' : '#0f172a') : theme.textPrimary,
                      }}
                    >
                      {st.step_id}
                    </span>
                    <span className="text-xs font-semibold">
                      <MathText text={st.title} />
                    </span>
                  </div>
                  <div className="mt-2 text-xs leading-relaxed" style={{ color: theme.textSecondary }}>
                    <MathText text={st.explanation} />
                  </div>
                  {(st.target_plane_normal || st.camera_position) && (
                    <div className="mt-2 pt-1.5 border-t" style={{ borderColor: theme.cardBorder }}>
                      <span
                        role="button"
                        tabIndex={0}
                        onClick={(e) => {
                          e.stopPropagation();
                          focusStepPlane(st.step_id);
                        }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            e.stopPropagation();
                            focusStepPlane(st.step_id);
                          }
                        }}
                        className="inline-flex items-center gap-1 text-[11px] font-medium hover:underline cursor-pointer"
                        style={{ color: theme.accent }}
                      >
                        <Compass className="w-3 h-3" />
                        Chiếu vuông góc mặt phẳng
                      </span>
                    </div>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>
    </aside>
  );
};
