import { create } from 'zustand';
import type { ViewerThemeId } from './theme';
import type { PresetSummary, ProviderStatusResponse, SceneGraph, SolveResponse, Vec3Tuple } from './types';

interface AppState {
  status: ProviderStatusResponse | null;
  presets: PresetSummary[];
  activePresetId: string | null;
  scene: SceneGraph | null;
  dslRaw: Record<string, unknown> | null;
  source: SolveResponse['source'] | null;
  warning: string | null;
  loading: boolean;
  loadingMessage: string | null;
  error: string | null;
  requestNonce: number;

  themeId: ViewerThemeId;
  leftDrawerOpen: boolean;
  rightDrawerOpen: boolean;

  activeStepId: number | null;
  xrayOpacity: number;
  showLabels: boolean;
  showAxes: boolean;
  showLegend: boolean;
  showRightAngleMarks: boolean;
  autoHiddenLines: boolean;
  revolutionAngle: number;
  isAnimatingRev: boolean;
  crossSectionPos: number;
  cameraRequest: { position: Vec3Tuple; target: Vec3Tuple; nonce: number } | null;

  setStatus: (s: ProviderStatusResponse) => void;
  setPresets: (p: PresetSummary[]) => void;
  setLoading: (l: boolean) => void;
  setLoadingMessage: (msg: string | null) => void;
  clearWarning: () => void;
  beginRequest: () => number;
  setError: (e: string | null) => void;
  setThemeId: (id: ViewerThemeId) => void;
  setLeftDrawerOpen: (v: boolean) => void;
  setRightDrawerOpen: (v: boolean) => void;
  applySolveResult: (res: SolveResponse, presetId?: string | null) => void;
  setActiveStepId: (stepId: number | null) => void;
  focusStepPlane: (stepId: number) => void;
  setXrayOpacity: (val: number) => void;
  setShowLabels: (val: boolean) => void;
  setShowAxes: (val: boolean) => void;
  setShowLegend: (val: boolean) => void;
  setShowRightAngleMarks: (val: boolean) => void;
  setAutoHiddenLines: (val: boolean) => void;
  setRevolutionAngle: (val: number) => void;
  setIsAnimatingRev: (val: boolean) => void;
  setCrossSectionPos: (val: number) => void;
  requestCamera: (position: Vec3Tuple, target: Vec3Tuple) => void;
  resetCamera: () => void;
}

export const useAppStore = create<AppState>((set, get) => ({
  status: null,
  presets: [],
  activePresetId: null,
  scene: null,
  dslRaw: null,
  source: null,
  warning: null,
  loading: false,
  loadingMessage: null,
  error: null,
  requestNonce: 0,

  themeId: 'paper',
  leftDrawerOpen: false,
  rightDrawerOpen: false,

  activeStepId: null,
  xrayOpacity: 0.22,
  showLabels: true,
  showAxes: true,
  showLegend: true,
  showRightAngleMarks: true,
  autoHiddenLines: true,
  revolutionAngle: 360,
  isAnimatingRev: false,
  crossSectionPos: 0.5,
  cameraRequest: null,

  setStatus: (status) => set({ status }),
  setPresets: (presets) => set({ presets }),
  setLoading: (loading) =>
    set((state) => ({
      loading,
      loadingMessage: loading ? state.loadingMessage : null,
    })),
  setLoadingMessage: (loadingMessage) => set({ loadingMessage }),
  clearWarning: () => set({ warning: null }),
  beginRequest: () => {
    const next = get().requestNonce + 1;
    set({ requestNonce: next });
    return next;
  },
  setError: (error) => set({ error }),
  setThemeId: (themeId) => set({ themeId }),
  setLeftDrawerOpen: (leftDrawerOpen) => set({ leftDrawerOpen }),
  setRightDrawerOpen: (rightDrawerOpen) => set({ rightDrawerOpen }),

  applySolveResult: (res, presetId = null) => {
    const calc = res.scene.calculus;
    set({
      scene: res.scene,
      dslRaw: res.dsl_raw,
      source: res.source,
      warning: res.warning ?? null,
      activePresetId: presetId,
      activeStepId: null,
      error: null,
      loading: false,
      loadingMessage: null,
      leftDrawerOpen: false,
      revolutionAngle: calc ? calc.revolution_angle_deg : 360,
      isAnimatingRev: false,
      cameraRequest: {
        position: res.scene.camera_hint,
        target: res.scene.bounding_box.center,
        nonce: Date.now(),
      },
    });
  },

  setActiveStepId: (stepId) => {
    const { activeStepId } = get();
    const nextId = activeStepId === stepId ? null : stepId;
    // Highlight only — never hijack the user's camera angle unexpectedly when reading a step
    set({ activeStepId: nextId });
  },

  focusStepPlane: (stepId) => {
    const { scene } = get();
    if (!scene) return;
    const st = scene.steps.find((s) => s.step_id === stepId);
    if (!st) return;
    if (st.camera_position) {
      get().requestCamera(st.camera_position, scene.bounding_box.center);
      return;
    }
    if (st.target_plane_normal && st.target_plane_center) {
      const [nx, ny, nz] = st.target_plane_normal;
      const [cx, cy, cz] = st.target_plane_center;
      const dist = Math.max(scene.bounding_box.radius * 3.8, 7.2);
      // For horizontal base planes, use a stable elevated angle (~58 deg) so both base and height stay clear
      if (Math.abs(ny) > 0.85) {
        const horiz = dist * 0.52;
        const vert = dist * 0.85;
        get().requestCamera([cx + horiz, cy + vert, cz + horiz], [cx, cy, cz]);
        return;
      }
      get().requestCamera([cx + nx * dist, cy + ny * dist, cz + nz * dist], [cx, cy, cz]);
    }
  },

  setXrayOpacity: (xrayOpacity) => set({ xrayOpacity }),
  setShowLabels: (showLabels) => set({ showLabels }),
  setShowAxes: (showAxes) => set({ showAxes }),
  setShowLegend: (showLegend) => set({ showLegend }),
  setShowRightAngleMarks: (showRightAngleMarks) => set({ showRightAngleMarks }),
  setAutoHiddenLines: (autoHiddenLines) => set({ autoHiddenLines }),
  setRevolutionAngle: (revolutionAngle) => set({ revolutionAngle }),
  setIsAnimatingRev: (isAnimatingRev) => set({ isAnimatingRev }),
  setCrossSectionPos: (crossSectionPos) => set({ crossSectionPos }),

  requestCamera: (position, target) =>
    set({ cameraRequest: { position, target, nonce: Date.now() } }),

  resetCamera: () => {
    const scene = get().scene;
    if (!scene) return;
    get().requestCamera(scene.camera_hint, scene.bounding_box.center);
  },
}));
