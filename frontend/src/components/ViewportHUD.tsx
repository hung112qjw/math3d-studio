import React from 'react';
import { CornerDownRight, Eye, EyeOff, List, Minus, Pause, Play, RotateCcw, Tag } from 'lucide-react';
import { useAppStore } from '../store';
import { VIEWER_THEMES } from '../theme';

export const ViewportHUD: React.FC = () => {
  const scene = useAppStore((s) => s.scene);
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];

  const xrayOpacity = useAppStore((s) => s.xrayOpacity);
  const setXrayOpacity = useAppStore((s) => s.setXrayOpacity);
  const showLabels = useAppStore((s) => s.showLabels);
  const setShowLabels = useAppStore((s) => s.setShowLabels);
  const showAxes = useAppStore((s) => s.showAxes);
  const setShowAxes = useAppStore((s) => s.setShowAxes);
  const showLegend = useAppStore((s) => s.showLegend);
  const setShowLegend = useAppStore((s) => s.setShowLegend);
  const showRightAngleMarks = useAppStore((s) => s.showRightAngleMarks);
  const setShowRightAngleMarks = useAppStore((s) => s.setShowRightAngleMarks);
  const autoHiddenLines = useAppStore((s) => s.autoHiddenLines);
  const setAutoHiddenLines = useAppStore((s) => s.setAutoHiddenLines);
  const revolutionAngle = useAppStore((s) => s.revolutionAngle);
  const setRevolutionAngle = useAppStore((s) => s.setRevolutionAngle);
  const isAnimatingRev = useAppStore((s) => s.isAnimatingRev);
  const setIsAnimatingRev = useAppStore((s) => s.setIsAnimatingRev);
  const crossSectionPos = useAppStore((s) => s.crossSectionPos);
  const setCrossSectionPos = useAppStore((s) => s.setCrossSectionPos);
  const resetCamera = useAppStore((s) => s.resetCamera);

  if (!scene) return null;

  const isCalc = scene.domain === 'calculus_3d' && scene.calculus;
  const isRev = isCalc && scene.calculus?.subtype === 'solid_of_revolution';

  const handleTogglePlay = () => {
    if (!isAnimatingRev && revolutionAngle >= 359) {
      setRevolutionAngle(0);
    }
    setIsAnimatingRev(!isAnimatingRev);
  };

  const pillBtnStyle = (active: boolean) => ({
    backgroundColor: active ? theme.accentSoft : 'transparent',
    borderColor: active ? theme.accent : theme.cardBorder,
    color: active ? theme.accent : theme.textMuted,
  });

  return (
    <div
      className="pointer-events-auto flex flex-wrap items-center justify-center gap-x-3 gap-y-2 rounded-xl backdrop-blur-md border px-3.5 py-2 shadow-lg text-xs max-w-full"
      style={{
        backgroundColor: theme.labelBg,
        borderColor: theme.labelBorder,
        color: theme.textSecondary,
        ['--accent-color' as string]: theme.accent,
      }}
    >
      {/* X-Ray opacity */}
      <label className="flex items-center gap-2">
        <span className="text-[11px] font-medium whitespace-nowrap">Độ mờ</span>
        <input
          type="range"
          min={0.05}
          max={0.85}
          step={0.05}
          value={xrayOpacity}
          onChange={(e) => setXrayOpacity(parseFloat(e.target.value))}
          className="studio-slider w-16"
        />
      </label>

      {/* Calculus-specific controls */}
      {isCalc && (
        <>
          {isRev && (
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={handleTogglePlay}
                className="inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium cursor-pointer"
                style={pillBtnStyle(true)}
              >
                {isAnimatingRev ? <Pause className="w-3 h-3" /> : <Play className="w-3 h-3" />}
                {Math.round(revolutionAngle)}°
              </button>
              <input
                type="range"
                min={0}
                max={360}
                step={2}
                value={revolutionAngle}
                onChange={(e) => {
                  setIsAnimatingRev(false);
                  setRevolutionAngle(parseFloat(e.target.value));
                }}
                className="studio-slider w-16"
              />
            </div>
          )}

          <label className="flex items-center gap-1.5">
            <span className="text-[11px] font-medium whitespace-nowrap" style={{ color: theme.edgeHighlight }}>
              S(x)
            </span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.01}
              value={crossSectionPos}
              onChange={(e) => setCrossSectionPos(parseFloat(e.target.value))}
              className="studio-slider w-14"
            />
          </label>
        </>
      )}

      {/* Toggle Buttons */}
      <div className="flex items-center gap-1.5">
        {scene.domain === 'solid_geometry' && (
          <>
            <button
              type="button"
              onClick={() => setAutoHiddenLines(!autoHiddenLines)}
              title="Tự động vẽ nét đứt cho phần cạnh bị che khuất khi xoay camera"
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 border text-[11px] font-medium cursor-pointer"
              style={pillBtnStyle(autoHiddenLines)}
            >
              <Minus className="w-3 h-3" />
              Nét đứt động
            </button>
            <button
              type="button"
              onClick={() => setShowRightAngleMarks(!showRightAngleMarks)}
              title="Ẩn/hiện ký hiệu góc vuông ∟"
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 border text-[11px] font-medium cursor-pointer"
              style={pillBtnStyle(showRightAngleMarks)}
            >
              <CornerDownRight className="w-3 h-3" />
              Góc ⊥
            </button>
          </>
        )}

        <button
          type="button"
          onClick={() => setShowLabels(!showLabels)}
          title="Ẩn/hiện nhãn đỉnh"
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 border text-[11px] font-medium cursor-pointer"
          style={pillBtnStyle(showLabels)}
        >
          <Tag className="w-3 h-3" />
          Nhãn
        </button>

        <button
          type="button"
          onClick={() => setShowLegend(!showLegend)}
          title="Ẩn/hiện chú thích màu sắc"
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 border text-[11px] font-medium cursor-pointer"
          style={pillBtnStyle(showLegend)}
        >
          <List className="w-3 h-3" />
          Chú thích
        </button>

        <button
          type="button"
          onClick={() => setShowAxes(!showAxes)}
          title="Ẩn/hiện trục tọa độ"
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 border text-[11px] font-medium cursor-pointer"
          style={pillBtnStyle(showAxes)}
        >
          {showAxes ? <Eye className="w-3 h-3" /> : <EyeOff className="w-3 h-3" />}
          Trục
        </button>

        <button
          type="button"
          onClick={resetCamera}
          title="Đặt lại góc nhìn camera"
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 border text-[11px] font-medium cursor-pointer"
          style={{
            borderColor: theme.cardBorder,
            color: theme.textPrimary,
          }}
        >
          <RotateCcw className="w-3 h-3" />
          Reset
        </button>
      </div>
    </div>
  );
};
