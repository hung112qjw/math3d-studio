import React, { useEffect, useState } from 'react';
import { BookOpen, Box, KeyRound, PanelLeft } from 'lucide-react';
import { fetchPresetScene, fetchPresets, fetchStatus } from './api';
import { ApiKeyModal, DSLEditorModal } from './components/Modals';
import { PanelRight } from './components/PanelRight';
import { Scene3D } from './components/Scene3D';
import { SidebarLeft } from './components/SidebarLeft';
import { ViewportHUD } from './components/ViewportHUD';
import { useAppStore } from './store';
import { THEME_ORDER, VIEWER_THEMES } from './theme';

export const App: React.FC = () => {
  const status = useAppStore((s) => s.status);
  const error = useAppStore((s) => s.error);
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

  const theme = VIEWER_THEMES[themeId];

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
            className="lg:hidden inline-flex items-center justify-center rounded-md border p-1.5 cursor-pointer"
            style={{ borderColor: theme.cardBorder, color: theme.textSecondary }}
            title="Mở danh sách đề bài"
          >
            <PanelLeft className="w-4 h-4" />
          </button>

          <div
            className="w-7 h-7 rounded-lg border flex items-center justify-center shrink-0"
            style={{ backgroundColor: theme.accentSoft, borderColor: theme.accent }}
          >
            <Box className="w-4 h-4" style={{ color: theme.accent }} />
          </div>
          <div className="flex items-baseline gap-2 truncate">
            <span className="text-sm font-bold tracking-tight">Math3D Studio</span>
            <span className="hidden md:inline text-[11px]" style={{ color: theme.textMuted }}>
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
            className="lg:hidden inline-flex items-center justify-center rounded-md border p-1.5 cursor-pointer"
            style={{ borderColor: theme.cardBorder, color: theme.textSecondary }}
            title="Mở lời giải"
          >
            <BookOpen className="w-4 h-4" />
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
            <div className="absolute top-3 left-3 right-3 z-20 rounded-lg bg-red-500/15 border border-red-500/50 backdrop-blur-md px-3 py-2 text-xs text-red-700 flex items-center justify-between gap-3">
              <span style={{ color: theme.isLight ? '#991b1b' : '#fecaca' }}>{error}</span>
              <button
                type="button"
                onClick={() => setError(null)}
                className="text-[11px] underline shrink-0 cursor-pointer"
                style={{ color: theme.isLight ? '#991b1b' : '#fecaca' }}
              >
                Ẩn
              </button>
            </div>
          )}

          <div className="pointer-events-none absolute bottom-3 left-3 right-3 z-10 flex justify-center">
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
