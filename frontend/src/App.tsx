import React, { useEffect, useState } from 'react';
import { AlertTriangle, BookOpen, Box, KeyRound, PanelLeft, X } from 'lucide-react';
import { fetchPresetScene, fetchPresets, fetchStatus } from './api';
import { ApiKeyModal, DSLEditorModal } from './components/Modals';
import { MathText } from './components/MathText';
import { PanelRight } from './components/PanelRight';
import { Scene3D } from './components/Scene3D';
import { SidebarLeft } from './components/SidebarLeft';
import { ViewportHUD } from './components/ViewportHUD';
import { useAppStore } from './store';
import { THEME_ORDER, VIEWER_THEMES } from './theme';

export const App: React.FC = () => {
  const status = useAppStore((s) => s.status);
  const error = useAppStore((s) => s.error);
  const warning = useAppStore((s) => s.warning);
  const scene = useAppStore((s) => s.scene);
  const themeId = useAppStore((s) => s.themeId);
  const setThemeId = useAppStore((s) => s.setThemeId);
  const leftDrawerOpen = useAppStore((s) => s.leftDrawerOpen);
  const setLeftDrawerOpen = useAppStore((s) => s.setLeftDrawerOpen);
  const rightDrawerOpen = useAppStore((s) => s.rightDrawerOpen);
  const setRightDrawerOpen = useAppStore((s) => s.setRightDrawerOpen);

  const setStatus = useAppStore((s) => s.setStatus);
  const setPresets = useAppStore((s) => s.setPresets);
  const setError = useAppStore((s) => s.setError);
  const applySolveResult = useAppStore((s) => s.applySolveResult);

  const [dslModalOpen, setDslModalOpen] = useState(false);
  const [apiModalOpen, setApiModalOpen] = useState(false);
  const [dismissedWarning, setDismissedWarning] = useState<string | null>(null);

  const theme = VIEWER_THEMES[themeId];

  useEffect(() => {
    if (!warning) {
      setDismissedWarning(null);
    } else if (dismissedWarning && dismissedWarning !== warning) {
      setDismissedWarning(null);
    }
  }, [warning, dismissedWarning]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [st, presetList] = await Promise.all([fetchStatus(), fetchPresets()]);
        if (!active) return;
        setStatus(st);
        setPresets(presetList);
        if (presetList.length > 0) {
          const initial = await fetchPresetScene(presetList[0].id);
          if (!active) return;
          applySolveResult(initial, presetList[0].id);
        }
      } catch (err) {
        if (!active) return;
        setError(
          err instanceof Error
            ? `Không kết nối được FastAPI Backend (cổng 8000): ${err.message}`
            : 'Không kết nối được Backend.',
        );
      }
    })();
    return () => {
      active = false;
    };
  }, [applySolveResult, setError, setPresets, setStatus]);

  return (
    <div
      className="flex flex-col h-screen w-screen overflow-hidden"
      style={{ backgroundColor: theme.appBg, color: theme.textPrimary }}
    >
      {/* Top Bar */}
      <header
        className="h-12 shrink-0 flex items-center justify-between px-3 sm:px-4 border-b gap-2"
        style={{ backgroundColor: theme.panelBg, borderColor: theme.cardBorder }}
      >
        <div className="flex items-center gap-2 min-w-0">
            <button
            type="button"
            onClick={() => setLeftDrawerOpen(!leftDrawerOpen)}
            className="lg:hidden inline-flex items-center gap-1.5 rounded-md border px-2 py-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            style={{
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              color: theme.textPrimary,
            }}
            aria-label="Mở danh sách đề bài"
            title="Mở danh sách đề bài"
          >
            <PanelLeft className="w-4 h-4 shrink-0" />
            <span className="hidden sm:inline text-xs font-medium">Đề bài</span>
          </button>

          <div
            className="w-7 h-7 rounded-lg border flex items-center justify-center shrink-0"
            style={{ backgroundColor: theme.accentSoft, borderColor: theme.accent }}
          >
            <Box className="w-4 h-4" style={{ color: theme.accent }} />
          </div>
          <div className="flex items-baseline gap-2 truncate">
            <span className="text-sm font-bold tracking-tight whitespace-nowrap">Math3D Studio</span>
            <span className="hidden xl:inline text-[11px]" style={{ color: theme.textMuted }}>
              Hình học Không gian & Tích phân 3D THPT
            </span>
          </div>
        </div>

        {/* Right Controls: Color Theme Switcher + API Status + Mobile Solution Drawer */}
        <div className="flex items-center gap-2 shrink-0">
          <div
            className="flex items-center gap-1 rounded-full border p-0.5"
            style={{ backgroundColor: theme.cardBg, borderColor: theme.cardBorder }}
            role="group"
            aria-label="Chọn bảng màu quan sát"
          >
            {THEME_ORDER.map((id) => {
              const t = VIEWER_THEMES[id];
              const active = themeId === id;
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => setThemeId(id)}
                  title={t.label}
                  className="inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-[11px] font-medium transition-colors cursor-pointer"
                  style={{
                    backgroundColor: active ? theme.panelBg : 'transparent',
                    color: active ? theme.textPrimary : theme.textMuted,
                    boxShadow: active ? '0 1px 2px rgba(0,0,0,0.12)' : 'none',
                  }}
                >
                  <span
                    className="w-2.5 h-2.5 rounded-full border"
                    style={{
                      backgroundColor: t.swatch,
                      borderColor: theme.isLight ? '#94a3b8' : '#64748b',
                    }}
                  />
                  <span className="hidden sm:inline">{t.label}</span>
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={() => setApiModalOpen(true)}
            className="hidden sm:inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-medium transition-colors cursor-pointer"
            style={{
              backgroundColor: status?.has_ai_provider ? 'rgba(16,185,129,0.1)' : 'rgba(245,158,11,0.12)',
              borderColor: status?.has_ai_provider ? 'rgba(16,185,129,0.45)' : 'rgba(245,158,11,0.45)',
              color: status?.has_ai_provider
                ? theme.isLight
                  ? '#047857'
                  : '#6ee7b7'
                : theme.isLight
                  ? '#b45309'
                  : '#fde68a',
            }}
          >
            <KeyRound className="w-3.5 h-3.5" />
            {status?.has_ai_provider ? 'AI: Đã bật' : 'Local · Thêm API'}
          </button>

          <button
            type="button"
            onClick={() => setRightDrawerOpen(!rightDrawerOpen)}
            className="lg:hidden inline-flex items-center gap-1.5 rounded-md border px-2 py-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            style={{
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              color: theme.textPrimary,
            }}
            aria-label="Mở lời giải"
            title="Mở lời giải"
          >
            <BookOpen className="w-4 h-4 shrink-0" />
            <span className="hidden sm:inline text-xs font-medium">Lời giải</span>
          </button>
        </div>
      </header>

      {/* Main Workspace */}
      <main className="relative flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[315px_1fr_340px]">
        {/* Desktop Left Sidebar */}
        <div className="min-h-0 hidden lg:block">
          <SidebarLeft onOpenDslEditor={() => setDslModalOpen(true)} />
        </div>

        {/* Mobile Left Drawer */}
        {leftDrawerOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div className="w-[310px] max-w-[85vw] h-full shadow-2xl">
              <SidebarLeft
                onOpenDslEditor={() => setDslModalOpen(true)}
                onCloseDrawer={() => setLeftDrawerOpen(false)}
              />
            </div>
            <button
              type="button"
              aria-label="Đóng menu"
              onClick={() => setLeftDrawerOpen(false)}
              className="flex-1 bg-black/45 cursor-pointer"
            />
          </div>
        )}

        {/* Center 3D Viewport */}
        <section className="relative min-h-[360px] h-full overflow-hidden">
          <Scene3D />

          {error && (
            <div
              className={`${leftDrawerOpen ? 'hidden lg:flex' : 'flex'} absolute top-3 left-3 right-3 z-50 rounded-lg border backdrop-blur-md px-3 py-2 text-xs items-center justify-between gap-3 shadow-md`}
              style={{
                backgroundColor: theme.errorBg,
                borderColor: theme.errorBorder,
                color: theme.errorText,
              }}
              role="alert"
            >
              <span>{error}</span>
              <button
                type="button"
                onClick={() => setError(null)}
                className="text-[11px] font-medium underline shrink-0 cursor-pointer"
                style={{ color: theme.errorText }}
              >
                Ẩn
              </button>
            </div>
          )}

          {!error && warning && !rightDrawerOpen && !leftDrawerOpen && dismissedWarning !== warning && (
            <div
              className="lg:hidden absolute top-3 right-3 z-30 max-w-[min(360px,calc(100%-7.5rem))] rounded-lg border backdrop-blur-md px-2.5 py-2 text-[11px] flex items-start gap-2 shadow-md"
              style={{
                backgroundColor: theme.warningBg,
                borderColor: theme.warningBorder,
                color: theme.warningText,
              }}
              role="status"
            >
              <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <div className="min-w-0 flex-1 space-y-1">
                <p className="leading-snug">{warning}</p>
                <button
                  type="button"
                  onClick={() => setRightDrawerOpen(true)}
                  className="font-semibold underline cursor-pointer"
                  style={{ color: theme.warningText }}
                >
                  Xem lời giải
                </button>
              </div>
              <button
                type="button"
                onClick={() => setDismissedWarning(warning)}
                aria-label="Ẩn cảnh báo"
                className="p-0.5 rounded hover:opacity-75 shrink-0 cursor-pointer"
                style={{ color: theme.warningText }}
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {!error &&
            (!warning || dismissedWarning === warning) &&
            scene &&
            !rightDrawerOpen &&
            !leftDrawerOpen && (
              <button
                type="button"
                onClick={() => setRightDrawerOpen(true)}
                className="lg:hidden absolute top-3 right-3 z-20 max-w-[min(280px,calc(100%-7.5rem))] truncate rounded-full border backdrop-blur-md px-3 py-1.5 text-[11px] font-medium shadow-sm cursor-pointer"
                style={{
                  backgroundColor: theme.labelBg,
                  borderColor: theme.labelBorder,
                  color: theme.textPrimary,
                }}
                title="Mở lời giải chi tiết"
              >
                <MathText text={scene.title} />
              </button>
            )}

          <div className="pointer-events-none absolute bottom-3 left-3 right-3 z-20 flex justify-center">
            <ViewportHUD />
          </div>
        </section>

        {/* Desktop Right Panel */}
        <div className="min-h-0 hidden lg:block">
          <PanelRight />
        </div>

        {/* Mobile Right Drawer */}
        {rightDrawerOpen && (
          <div className="fixed inset-0 z-40 flex justify-end lg:hidden">
            <button
              type="button"
              aria-label="Đóng lời giải"
              onClick={() => setRightDrawerOpen(false)}
              className="flex-1 bg-black/45 cursor-pointer"
            />
            <div className="w-[330px] max-w-[88vw] h-full shadow-2xl">
              <PanelRight onCloseDrawer={() => setRightDrawerOpen(false)} />
            </div>
          </div>
        )}
      </main>

      <DSLEditorModal open={dslModalOpen} onClose={() => setDslModalOpen(false)} />
      <ApiKeyModal open={apiModalOpen} onClose={() => setApiModalOpen(false)} />
    </div>
  );
};

export default App;
