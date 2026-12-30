"""Pydantic v2 contract schemas for Math DSL (LLM output) and 3D Scene Graph (R3F input)."""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union
from pydantic import BaseModel, Field, field_validator, model_validator


# ============================================================
# 1. Math DSL Input Contracts (produced by AI or Local Presets)
# ============================================================

class BaseSpec(BaseModel):
    type: Literal[
        "square",
        "rectangle",
        "right_triangle",
        "equilateral_triangle",
        "isosceles_triangle",
        "parallelogram",
        "rhombus",
        "trapezoid",
    ] = "square"
    vertices: list[str] = Field(default_factory=lambda: ["A", "B", "C", "D"])
    side: str | float | None = "a"
    width: str | float | None = None
    length: str | float | None = None
    height_2d: str | float | None = None
    top_side: str | float | None = None
    angle_deg: float | None = 60.0

    @field_validator("type", mode="before")
    @classmethod
    def _normalize_base_type(cls, v: Any) -> Any:
        if isinstance(v, str) and v.strip().lower() == "triangle":
            return "equilateral_triangle"
        return v


class ConstraintPerpToPlane(BaseModel):
    type: Literal["perpendicular_to_plane"] = "perpendicular_to_plane"
    segment: tuple[str, str]
    plane: list[str]
    length: str | float = "a"

    @field_validator("length", mode="before")
    @classmethod
    def _default_length(cls, v: Any) -> Any:
        return "a" if v is None else v


class ConstraintRegularPyramid(BaseModel):
    type: Literal["regular_pyramid"] = "regular_pyramid"
    apex: str = "S"
    height: str | float | None = None
    lateral_edge: str | float | None = None


class ConstraintVerticalPrism(BaseModel):
    type: Literal["vertical_prism"] = "vertical_prism"
    top_vertices: list[str]
    height: str | float = "a"

    @field_validator("height", mode="before")
    @classmethod
    def _default_height(cls, v: Any) -> Any:
        return "a" if v is None else v


class ConstraintMidpoint(BaseModel):
    type: Literal["midpoint"] = "midpoint"
    point: str
    of: tuple[str, str]


class ConstraintRatioPoint(BaseModel):
    type: Literal["ratio_point"] = "ratio_point"
    point: str
    of: tuple[str, str]
    ratio: float = Field(gt=0.0, lt=1.0, description="t in P = (1-t)*A + t*B")

    @field_validator("ratio", mode="before")
    @classmethod
    def _parse_ratio_str(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.strip()
            if "/" in s:
                parts = s.split("/", 1)
                if len(parts) == 2:
                    try:
                        num = float(parts[0].strip())
                        den = float(parts[1].strip())
                        if den != 0:
                            return num / den
                    except ValueError:
                        pass
            try:
                return float(s)
            except ValueError:
                pass
        return v


class ConstraintCentroid(BaseModel):
    type: Literal["centroid"] = "centroid"
    point: str
    of: list[str]


class ConstraintFootOfPerpendicular(BaseModel):
    type: Literal["foot_of_perpendicular"] = "foot_of_perpendicular"
    point: str
    from_point: str
    onto_segment: tuple[str, str] | None = None
    onto_plane: list[str] | None = None


class ConstraintCone(BaseModel):
    type: Literal["cone"] = "cone"
    apex: str = "S"
    center: str = "O"
    radius: str | float = "a"
    height: str | float = "2 * a"

    @field_validator("apex", mode="before")
    @classmethod
    def _default_apex(cls, v: Any) -> Any:
        return "S" if v is None else v

    @field_validator("center", mode="before")
    @classmethod
    def _default_center(cls, v: Any) -> Any:
        return "O" if v is None else v

    @field_validator("radius", mode="before")
    @classmethod
    def _default_radius(cls, v: Any) -> Any:
        return "a" if v is None else v

    @field_validator("height", mode="before")
    @classmethod
    def _default_height(cls, v: Any) -> Any:
        return "2 * a" if v is None else v


class ConstraintCylinder(BaseModel):
    type: Literal["cylinder"] = "cylinder"
    bottom_center: str = "O"
    top_center: str = "O'"
    radius: str | float = "a"
    height: str | float = "2 * a"

    @field_validator("bottom_center", mode="before")
    @classmethod
    def _default_bottom_center(cls, v: Any) -> Any:
        return "O" if v is None else v

    @field_validator("top_center", mode="before")
    @classmethod
    def _default_top_center(cls, v: Any) -> Any:
        return "O'" if v is None else v

    @field_validator("radius", mode="before")
    @classmethod
    def _default_radius(cls, v: Any) -> Any:
        return "a" if v is None else v

    @field_validator("height", mode="before")
    @classmethod
    def _default_height(cls, v: Any) -> Any:
        return "2 * a" if v is None else v


class ConstraintSphere(BaseModel):
    type: Literal["sphere"] = "sphere"
    center: str = "I"
    radius: str | float = "a"
    circumscribe_all: bool = False

    @field_validator("radius", mode="before")
    @classmethod
    def _default_radius(cls, v: Any) -> Any:
        return "a" if v is None else v


class ConstraintSectionPlane(BaseModel):
    type: Literal["section_plane"] = "section_plane"
    name: str = "P"
    vertices: list[str]
    color: str = "#f59e0b"
    opacity: float = 0.28


GeometryConstraint = Annotated[
    Union[
        ConstraintPerpToPlane,
        ConstraintRegularPyramid,
        ConstraintVerticalPrism,
        ConstraintMidpoint,
        ConstraintRatioPoint,
        ConstraintCentroid,
        ConstraintFootOfPerpendicular,
        ConstraintCone,
        ConstraintCylinder,
        ConstraintSphere,
        ConstraintSectionPlane,
    ],
    Field(discriminator="type"),
]


class HighlightSpec(BaseModel):
    type: Literal["segment", "angle", "face", "point"]
    from_pt: str | None = Field(default=None, alias="from")
    to_pt: str | None = Field(default=None, alias="to")
    points: list[str] | None = None
    style: Literal["solid", "dashed"] = "solid"
    color: str = "#38bdf8"
    label: str | None = None

    model_config = {"populate_by_name": True}


class SolutionStepDSL(BaseModel):
    step_id: int
    title: str
    explanation: str
    construct: list[GeometryConstraint] = Field(default_factory=list)
    highlights: list[HighlightSpec] = Field(default_factory=list)
    camera_position: tuple[float, float, float] | None = None
    target_plane: list[str] | None = None


class SolidGeometryDSL(BaseModel):
    domain: Literal["solid_geometry"] = "solid_geometry"
    title: str = "Bài toán Hình học Không gian"
    problem_statement: str = ""
    parameters: dict[str, float] = Field(default_factory=lambda: {"a": 2.0})
    base: BaseSpec | None = None
    solid_kind: Literal["pyramid", "prism", "tetrahedron", "cone", "cylinder", "sphere"] = "pyramid"
    constraints: list[GeometryConstraint] = Field(default_factory=list)
    steps: list[SolutionStepDSL] = Field(default_factory=list)


class FunctionSpec(BaseModel):
    id: str
    expr: str
    label: str = ""
    color: str = "#38bdf8"


class CalculusBounds(BaseModel):
    a: str | float
    b: str | float

    @model_validator(mode="before")
    @classmethod
    def _coerce_list_bounds(cls, v: Any) -> Any:
        if isinstance(v, (list, tuple)) and len(v) == 2:
            return {"a": v[0], "b": v[1]}
        return v


class CalculusVizConfig(BaseModel):
    default_slices: int = Field(default=24, ge=4, le=100)
    allow_riemann_slider: bool = True
    revolution_angle_deg: float = Field(default=360.0, ge=0.0, le=360.0)


class Calculus3DDSL(BaseModel):
    domain: Literal["calculus_3d"] = "calculus_3d"
    title: str = "Bài toán Tích phân & Ứng dụng 3D"
    problem_statement: str = ""
    subtype: Literal["solid_of_revolution", "area_between_curves", "cross_section_volume"] = "solid_of_revolution"
    axis: Literal["Ox"] = "Ox"
    parameters: dict[str, float] = Field(default_factory=dict)
    bounds: CalculusBounds
    functions: list[FunctionSpec] = Field(default_factory=list)
    cross_section_area_expr: str | None = None
    cross_section_shape: Literal["square", "semicircle", "equilateral_triangle", "custom"] = "square"
    visualization: CalculusVizConfig = Field(default_factory=CalculusVizConfig)
    steps: list[SolutionStepDSL] = Field(default_factory=list)

    @field_validator("axis", mode="before")
    @classmethod
    def _normalize_axis(cls, v: Any) -> Any:
        if isinstance(v, str) and v.strip().lower() == "ox":
            return "Ox"
        return v


class OxyzPointSpec(BaseModel):
    name: str
    coords: tuple[float, float, float]
    color: str = "#38bdf8"


class OxyzPlaneSpec(BaseModel):
    name: str
    # a*x + b*y + c*z + d = 0
    a: float
    b: float
    c: float
    d: float
    color: str = "#22d3ee"
    opacity: float = 0.25


class OxyzLineSpec(BaseModel):
    name: str
    point: tuple[float, float, float]
    direction: tuple[float, float, float]
    color: str = "#f59e0b"


class OxyzSphereSpec(BaseModel):
    name: str
    center: tuple[float, float, float]
    radius: float = Field(gt=0.0)
    color: str = "#60a5fa"
    opacity: float = 0.2


class OxyzDSL(BaseModel):
    domain: Literal["oxyz"] = "oxyz"
    title: str = "Bài toán Hình học giải tích Oxyz"
    problem_statement: str = ""
    points: list[OxyzPointSpec] = Field(default_factory=list)
    planes: list[OxyzPlaneSpec] = Field(default_factory=list)
    lines: list[OxyzLineSpec] = Field(default_factory=list)
    spheres: list[OxyzSphereSpec] = Field(default_factory=list)
    steps: list[SolutionStepDSL] = Field(default_factory=list)


MathDSL = Annotated[
    Union[SolidGeometryDSL, Calculus3DDSL, OxyzDSL],
    Field(discriminator="domain"),
]


# ============================================================
# 2. Normalized 3D Scene Graph Output (consumed by R3F Client)
# ============================================================

class Point3D(BaseModel):
    id: str
    label: str
    position: tuple[float, float, float]
    color: str = "#f8fafc"
    radius: float = 0.065
    step_id: int | None = None


class Segment3D(BaseModel):
    id: str
    from_pt: str
    to_pt: str
    style: Literal["solid", "dashed"] = "solid"
    color: str = "#e2e8f0"
    width: float = 2.0
    label: str | None = None
    step_id: int | None = None


class Face3D(BaseModel):
    id: str
    vertices: list[str]
    color: str = "#38bdf8"
    opacity: float = 0.2
    is_base: bool = False
    is_section: bool = False
    step_id: int | None = None


class Angle3D(BaseModel):
    id: str
    points: tuple[str, str, str]  # A - V - B, angle at vertex V
    degrees: float
    label: str
    color: str = "#f59e0b"
    step_id: int | None = None


class PrimitiveSolid3D(BaseModel):
    id: str
    kind: Literal["cone", "cylinder", "sphere"]
    center: tuple[float, float, float]
    radius: float
    height: float = 0.0
    axis: tuple[float, float, float] = (0.0, 1.0, 0.0)
    color: str = "#38bdf8"
    opacity: float = 0.22


class CalculusCurvePoint(BaseModel):
    x: float
    y: float


class CalculusCurveData(BaseModel):
    id: str
    label: str
    expr: str
    color: str
    samples: list[CalculusCurvePoint]


class CalculusSliceData(BaseModel):
    x: float
    y_outer: float
    y_inner: float
    area: float


class CalculusData(BaseModel):
    subtype: Literal["solid_of_revolution", "area_between_curves", "cross_section_volume"]
    bounds: tuple[float, float]
    curves: list[CalculusCurveData]
    cross_section_shape: str = "square"
    cross_section_area_expr: str | None = None
    default_slices: int = 24
    allow_riemann_slider: bool = True
    revolution_angle_deg: float = 360.0
    exact_value_latex: str = ""
    numeric_value: float = 0.0
    value_label: str = "V"
    value_unit: str = ""
    sample_slices: list[CalculusSliceData] = Field(default_factory=list)


class MetricItem(BaseModel):
    label: str
    value: str
    latex: str | None = None


class BoundingBox3D(BaseModel):
    min: tuple[float, float, float]
    max: tuple[float, float, float]
    center: tuple[float, float, float]
    radius: float


class ResolvedStep(BaseModel):
    step_id: int
    title: str
    explanation: str
    highlight_segment_ids: list[str] = Field(default_factory=list)
    highlight_angle_ids: list[str] = Field(default_factory=list)
    highlight_point_ids: list[str] = Field(default_factory=list)
    camera_position: tuple[float, float, float] | None = None
    target_plane_normal: tuple[float, float, float] | None = None
    target_plane_center: tuple[float, float, float] | None = None


class SceneGraph(BaseModel):
    domain: Literal["solid_geometry", "calculus_3d", "oxyz"]
    title: str
    problem_statement: str = ""
    points: list[Point3D] = Field(default_factory=list)
    segments: list[Segment3D] = Field(default_factory=list)
    faces: list[Face3D] = Field(default_factory=list)
    angles: list[Angle3D] = Field(default_factory=list)
    primitives: list[PrimitiveSolid3D] = Field(default_factory=list)
    calculus: CalculusData | None = None
    oxyz_planes: list[OxyzPlaneSpec] = Field(default_factory=list)
    oxyz_lines: list[OxyzLineSpec] = Field(default_factory=list)
    oxyz_spheres: list[OxyzSphereSpec] = Field(default_factory=list)
    metrics: list[MetricItem] = Field(default_factory=list)
    steps: list[ResolvedStep] = Field(default_factory=list)
    bounding_box: BoundingBox3D
    camera_hint: tuple[float, float, float]
    source_dsl: dict[str, Any]


# ============================================================
# 3. API Request / Response Contracts
# ============================================================

class SolveTextRequest(BaseModel):
    problem_text: str = Field(min_length=3, max_length=4000)
    use_cache: bool = True

    @field_validator("problem_text", mode="before")
    @classmethod
    def _strip_problem_text(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.strip()
        return v


class CompileDSLRequest(BaseModel):
    dsl: dict[str, Any]


class SolveResponse(BaseModel):
    scene: SceneGraph
    source: Literal["cache", "preset", "local_parser", "gemini", "groq", "openrouter", "direct_dsl"]
    cached: bool = False
    ai_retries: int = 0
    warning: str | None = None
    dsl_raw: dict[str, Any]


class PresetSummary(BaseModel):
    id: str
    title: str
    domain: Literal["solid_geometry", "calculus_3d", "oxyz"]
    grade: str
    category: str
    problem_statement: str
    dsl: dict[str, Any]


class ProviderStatusResponse(BaseModel):
    has_ai_provider: bool
    cache_backend: str
    providers: list[dict[str, object]]
