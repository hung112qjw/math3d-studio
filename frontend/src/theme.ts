export type ViewerThemeId = 'paper' | 'chalkboard' | 'studio';

export interface ViewerTheme {
  id: ViewerThemeId;
  label: string;
  swatch: string;
  // 3D Canvas colors
  canvasBg: string;
  gridCell: string;
  gridSection: string;
  edgePrimary: string;
  edgeHidden: string;
  edgeHighlight: string;
  edgeAltitude: string;
  faceTint: string;
  faceBaseTint: string;
  sectionTint: string;
  pointColor: string;
  angleColor: string;
  angleHighlight: string;
  curvePrimary: string;
  curveSecondary: string;
  riemannColor: string;
  labelBg: string;
  labelBorder: string;
  labelText: string;
  axisX: string;
  axisY: string;
  axisZ: string;
  // UI surfaces
  appBg: string;
  panelBg: string;
  cardBg: string;
  cardBorder: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  accent: string;
  accentSoft: string;
  errorBg: string;
  errorBorder: string;
  errorText: string;
  warningBg: string;
  warningBorder: string;
  warningText: string;
  stepActiveBg: string;
  katexColor: string;
  isLight: boolean;
}

export const VIEWER_THEMES: Record<ViewerThemeId, ViewerTheme> = {
  paper: {
    id: 'paper',
    label: 'SGK Sáng',
    swatch: '#f8fafc',
    canvasBg: '#f3f6fb',
    gridCell: '#dbe4f0',
    gridSection: '#b8c7dc',
    edgePrimary: '#0f172a',
    edgeHidden: '#475569',
    edgeHighlight: '#d97706',
    edgeAltitude: '#dc2626',
    faceTint: '#2563eb',
    faceBaseTint: '#64748b',
    sectionTint: '#d97706',
    pointColor: '#0f172a',
    angleColor: '#0284c7',
    angleHighlight: '#d97706',
    curvePrimary: '#0369a1',
    curveSecondary: '#d97706',
    riemannColor: '#0ea5e9',
    labelBg: 'rgba(255, 255, 255, 0.92)',
    labelBorder: '#cbd5e1',
    labelText: '#0f172a',
    axisX: '#dc2626',
    axisY: '#16a34a',
    axisZ: '#2563eb',
    appBg: '#f1f5f9',
    panelBg: '#ffffff',
    cardBg: '#f8fafc',
    cardBorder: '#e2e8f0',
    textPrimary: '#0f172a',
    textSecondary: '#334155',
    textMuted: '#64748b',
    accent: '#0284c7',
    accentSoft: 'rgba(2, 132, 199, 0.1)',
    errorBg: '#fef2f2',
    errorBorder: '#fca5a5',
    errorText: '#991b1b',
    warningBg: '#fffbeb',
    warningBorder: 'rgba(217, 119, 6, 0.45)',
    warningText: '#92400e',
    stepActiveBg: 'rgba(217, 119, 6, 0.11)',
    katexColor: '#0369a1',
    isLight: true,
  },
  chalkboard: {
    id: 'chalkboard',
    label: 'Bảng phấn',
    swatch: '#133a34',
    canvasBg: '#0f2b27',
    gridCell: '#1a423c',
    gridSection: '#265c54',
    edgePrimary: '#f8fafc',
    edgeHidden: '#94a3b8',
    edgeHighlight: '#fde047',
    edgeAltitude: '#fda4af',
    faceTint: '#5eead4',
    faceBaseTint: '#2dd4bf',
    sectionTint: '#fcd34d',
    pointColor: '#ffffff',
    angleColor: '#67e8f9',
    angleHighlight: '#fde047',
    curvePrimary: '#67e8f9',
    curveSecondary: '#fde047',
    riemannColor: '#2dd4bf',
    labelBg: 'rgba(15, 43, 39, 0.9)',
    labelBorder: '#3f766d',
    labelText: '#f8fafc',
    axisX: '#fda4af',
    axisY: '#86efac',
    axisZ: '#7dd3fc',
    appBg: '#0b211e',
    panelBg: '#112f2b',
    cardBg: '#0c2320',
    cardBorder: '#235048',
    textPrimary: '#f1f5f9',
    textSecondary: '#cbd5e1',
    textMuted: '#86a9a2',
    accent: '#5eead4',
    accentSoft: 'rgba(94, 234, 212, 0.14)',
    errorBg: 'rgba(127, 29, 29, 0.62)',
    errorBorder: 'rgba(248, 113, 113, 0.58)',
    errorText: '#fee2e2',
    warningBg: 'rgba(120, 53, 15, 0.55)',
    warningBorder: 'rgba(251, 191, 36, 0.55)',
    warningText: '#fef3c7',
    stepActiveBg: 'rgba(253, 224, 71, 0.13)',
    katexColor: '#99f6e4',
    isLight: false,
  },
  studio: {
    id: 'studio',
    label: 'Studio Tối',
    swatch: '#172033',
    canvasBg: '#121a2b',
    gridCell: '#1e2c45',
    gridSection: '#2e4163',
    edgePrimary: '#f1f5f9',
    edgeHidden: '#94a3b8',
    edgeHighlight: '#fbbf24',
    edgeAltitude: '#f87171',
    faceTint: '#38bdf8',
    faceBaseTint: '#475569',
    sectionTint: '#f59e0b',
    pointColor: '#f8fafc',
    angleColor: '#38bdf8',
    angleHighlight: '#fbbf24',
    curvePrimary: '#38bdf8',
    curveSecondary: '#fbbf24',
    riemannColor: '#38bdf8',
    labelBg: 'rgba(15, 23, 42, 0.9)',
    labelBorder: '#334155',
    labelText: '#f8fafc',
    axisX: '#f87171',
    axisY: '#4ade80',
    axisZ: '#60a5fa',
    appBg: '#0e1524',
    panelBg: '#141d30',
    cardBg: '#0e1524',
    cardBorder: '#24324d',
    textPrimary: '#f1f5f9',
    textSecondary: '#cbd5e1',
    textMuted: '#94a3b8',
    accent: '#38bdf8',
    accentSoft: 'rgba(56, 189, 248, 0.14)',
    errorBg: 'rgba(127, 29, 29, 0.62)',
    errorBorder: 'rgba(248, 113, 113, 0.58)',
    errorText: '#fee2e2',
    warningBg: 'rgba(120, 53, 15, 0.55)',
    warningBorder: 'rgba(251, 191, 36, 0.55)',
    warningText: '#fef3c7',
    stepActiveBg: 'rgba(251, 191, 36, 0.14)',
    katexColor: '#7dd3fc',
    isLight: false,
  },
};

export const THEME_ORDER: ViewerThemeId[] = ['paper', 'chalkboard', 'studio'];
