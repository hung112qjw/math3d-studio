export type DomainType = 'solid_geometry' | 'calculus_3d' | 'oxyz';

export type Vec3Tuple = [number, number, number];

export interface Point3D {
  id: string;
  label: string;
  position: Vec3Tuple;
  color: string;
  radius: number;
  step_id?: number | null;
}

export interface Segment3D {
  id: string;
  from_pt: string;
  to_pt: string;
  style: 'solid' | 'dashed';
  color: string;
  width: number;
  label?: string | null;
  step_id?: number | null;
}

export interface Face3D {
  id: string;
  vertices: string[];
  color: string;
  opacity: number;
  is_base: boolean;
  is_section: boolean;
  step_id?: number | null;
}

export interface Angle3D {
  id: string;
  points: [string, string, string];
  degrees: number;
  label: string;
  color: string;
  step_id?: number | null;
}

export interface PrimitiveSolid3D {
  id: string;
  kind: 'cone' | 'cylinder' | 'sphere';
  center: Vec3Tuple;
  radius: number;
  height: number;
  axis: Vec3Tuple;
  color: string;
  opacity: number;
}

export interface CalculusCurvePoint {
  x: number;
  y: number;
}

export interface CalculusCurveData {
  id: string;
  label: string;
  expr: string;
  color: string;
  samples: CalculusCurvePoint[];
}

export interface CalculusSliceData {
  x: number;
  y_outer: number;
  y_inner: number;
  area: number;
}

export interface CalculusData {
  subtype: 'solid_of_revolution' | 'area_between_curves' | 'cross_section_volume';
  bounds: [number, number];
  curves: CalculusCurveData[];
  cross_section_shape: string;
  cross_section_area_expr?: string | null;
  default_slices: number;
  allow_riemann_slider: boolean;
  revolution_angle_deg: number;
  exact_value_latex: string;
  numeric_value: number;
  value_label: string;
  value_unit: string;
  sample_slices: CalculusSliceData[];
}

export interface OxyzPlaneSpec {
  name: string;
  a: number;
  b: number;
  c: number;
  d: number;
  color: string;
  opacity: number;
}

export interface OxyzLineSpec {
  name: string;
  point: Vec3Tuple;
  direction: Vec3Tuple;
  color: string;
}

export interface OxyzSphereSpec {
  name: string;
  center: Vec3Tuple;
  radius: number;
  color: string;
  opacity: number;
}

export interface MetricItem {
  label: string;
  value: string;
  latex?: string | null;
}

export interface BoundingBox3D {
  min: Vec3Tuple;
  max: Vec3Tuple;
  center: Vec3Tuple;
  radius: number;
}

export interface ResolvedStep {
  step_id: number;
  title: string;
  explanation: string;
  highlight_segment_ids: string[];
  highlight_angle_ids: string[];
  highlight_point_ids: string[];
  camera_position?: Vec3Tuple | null;
  target_plane_normal?: Vec3Tuple | null;
  target_plane_center?: Vec3Tuple | null;
}

export interface SceneGraph {
  domain: DomainType;
  title: string;
  problem_statement: string;
  points: Point3D[];
  segments: Segment3D[];
  faces: Face3D[];
  angles: Angle3D[];
  primitives: PrimitiveSolid3D[];
  calculus?: CalculusData | null;
  oxyz_planes: OxyzPlaneSpec[];
  oxyz_lines: OxyzLineSpec[];
  oxyz_spheres: OxyzSphereSpec[];
  metrics: MetricItem[];
  steps: ResolvedStep[];
  bounding_box: BoundingBox3D;
  camera_hint: Vec3Tuple;
  source_dsl: Record<string, unknown>;
}

export interface SolveResponse {
  scene: SceneGraph;
  source: 'cache' | 'preset' | 'local_parser' | 'gemini' | 'groq' | 'openrouter' | 'direct_dsl';
  cached: boolean;
  ai_retries: number;
  warning?: string | null;
  dsl_raw: Record<string, unknown>;
}

export interface PresetSummary {
  id: string;
  title: string;
  domain: DomainType;
  grade: string;
  category: string;
  problem_statement: string;
  dsl: Record<string, unknown>;
}

export interface ProviderInfo {
  id: string;
  name: string;
  model: string;
  configured: boolean;
  supports_vision: boolean;
  priority: number;
}

export interface ProviderStatusResponse {
  has_ai_provider: boolean;
  cache_backend: string;
  providers: ProviderInfo[];
}
