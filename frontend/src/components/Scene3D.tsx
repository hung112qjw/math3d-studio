import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Grid, Html, Line, OrbitControls } from '@react-three/drei';
import { ChevronUp, List } from 'lucide-react';
import * as THREE from 'three';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import { useAppStore } from '../store';
import { VIEWER_THEMES, type ViewerTheme } from '../theme';
import { MathBlock } from './MathText';
import type { Angle3D, CalculusData, Face3D, OxyzPlaneSpec, SceneGraph, Vec3Tuple } from '../types';

function toVec3(t: Vec3Tuple): THREE.Vector3 {
  return new THREE.Vector3(t[0], t[1], t[2]);
}

function triangulatePolygon(verts: Vec3Tuple[]): number[] {
  const indices: number[] = [];
  for (let i = 1; i < verts.length - 1; i++) {
    indices.push(0, i, i + 1);
  }
  return indices;
}

const FaceMesh: React.FC<{
  face: Face3D;
  pointMap: Map<string, Vec3Tuple>;
  xrayOpacity: number;
  theme: ViewerTheme;
  writeDepthOccluder: boolean;
}> = ({ face, pointMap, xrayOpacity, theme, writeDepthOccluder }) => {
  const geometry = useMemo(() => {
    const coords = face.vertices
      .map((id) => pointMap.get(id))
      .filter((v): v is Vec3Tuple => Boolean(v));
    if (coords.length < 3) return null;
    const positions = new Float32Array(coords.flat());
    const indices = triangulatePolygon(coords);
    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geom.setIndex(indices);
    geom.computeVertexNormals();
    return geom;
  }, [face.vertices, pointMap]);

  useEffect(() => {
    return () => {
      geometry?.dispose();
    };
  }, [geometry]);

  if (!geometry) return null;
  const color = face.is_section
    ? theme.sectionTint
    : face.is_base
      ? theme.faceBaseTint
      : theme.faceTint;
  const effectiveOpacity = face.is_section
    ? Math.max(0.2, xrayOpacity * 1.25)
    : face.is_base
      ? Math.max(0.1, xrayOpacity * 0.72)
      : Math.max(0.04, xrayOpacity * 0.42);

  return (
    <group>
      {/* Pass 0: Invisible depth-only occluder writes real shell depth for dynamic HLR */}
      {writeDepthOccluder && !face.is_section && (
        <mesh geometry={geometry} renderOrder={0}>
          <meshBasicMaterial
            colorWrite={false}
            depthWrite={true}
            side={THREE.DoubleSide}
            polygonOffset={true}
            polygonOffsetFactor={1.5}
            polygonOffsetUnits={2.0}
          />
        </mesh>
      )}
      {/* Pass 3: Transparent X-ray colored face */}
      <mesh geometry={geometry} renderOrder={3}>
        <meshStandardMaterial
          color={color}
          transparent
          opacity={effectiveOpacity}
          side={THREE.DoubleSide}
          depthWrite={false}
          roughness={0.55}
          metalness={0.05}
        />
      </mesh>
    </group>
  );
};

/** Draws standard textbook right-angle square symbols (∟) at detected 90° corners. */
const RightAngleMarks: React.FC<{
  scene: SceneGraph;
  pointMap: Map<string, Vec3Tuple>;
  theme: ViewerTheme;
}> = ({ scene, pointMap, theme }) => {
  const marks = useMemo(() => {
    // Build adjacency list of visible segments
    const adj = new Map<string, Set<string>>();
    for (const seg of scene.segments) {
      if (!adj.has(seg.from_pt)) adj.set(seg.from_pt, new Set());
      if (!adj.has(seg.to_pt)) adj.set(seg.to_pt, new Set());
      adj.get(seg.from_pt)!.add(seg.to_pt);
      adj.get(seg.to_pt)!.add(seg.from_pt);
    }

    const result: { id: string; pts: Vec3Tuple[]; isVertical: boolean }[] = [];
    const seen = new Set<string>();

    for (const [vName, neighbors] of adj.entries()) {
      const vp = pointMap.get(vName);
      if (!vp) continue;
      const vv = toVec3(vp);
      const nbList = Array.from(neighbors).filter((n) => pointMap.has(n));

      for (let i = 0; i < nbList.length; i++) {
        for (let j = i + 1; j < nbList.length; j++) {
          const n1 = nbList[i];
          const n2 = nbList[j];
          const key = `${vName}:${[n1, n2].sort().join('-')}`;
          if (seen.has(key)) continue;

          const v1 = toVec3(pointMap.get(n1)!).sub(vv);
          const v2 = toVec3(pointMap.get(n2)!).sub(vv);
          const l1 = v1.length();
          const l2 = v2.length();
          if (l1 < 0.25 || l2 < 0.25) continue;

          const u1 = v1.clone().divideScalar(l1);
          const u2 = v2.clone().divideScalar(l2);
          const dot = Math.abs(u1.dot(u2));

          // Detect 90° within ~1.2° tolerance
          if (dot < 0.022) {
            const isVertical = Math.abs(u1.y) > 0.92 || Math.abs(u2.y) > 0.92;
            const s = Math.min(0.28, l1 * 0.22, l2 * 0.22);
            const pA = vv.clone().addScaledVector(u1, s);
            const pB = pA.clone().addScaledVector(u2, s);
            const pC = vv.clone().addScaledVector(u2, s);
            result.push({
              id: key,
              pts: [
                [pA.x, pA.y, pA.z],
                [pB.x, pB.y, pB.z],
                [pC.x, pC.y, pC.z],
              ],
              isVertical,
            });
            seen.add(key);
            // Limit vertical corner marks per vertex to max 2 for clean visuals
            if (result.filter((r) => r.id.startsWith(`${vName}:`)).length >= 2) break;
          }
        }
      }
    }
    return result;
  }, [scene.segments, pointMap]);

  return (
    <group>
      {marks.map((mk) => (
        <Line
          key={mk.id}
          points={mk.pts}
          color={mk.isVertical ? theme.edgeAltitude : theme.edgeHidden}
          lineWidth={mk.isVertical ? 2.2 : 1.5}
        />
      ))}
    </group>
  );
};

const AngleArc: React.FC<{
  angle: Angle3D;
  pointMap: Map<string, Vec3Tuple>;
  highlighted: boolean;
  theme: ViewerTheme;
}> = ({ angle, pointMap, highlighted, theme }) => {
  const { arcPoints, labelPos } = useMemo(() => {
    const p1 = pointMap.get(angle.points[0]);
    const v = pointMap.get(angle.points[1]);
    const p2 = pointMap.get(angle.points[2]);
    if (!p1 || !v || !p2) return { arcPoints: [], labelPos: null as Vec3Tuple | null };

    const vv = toVec3(v);
    const u1 = toVec3(p1).sub(vv).normalize();
    const u2 = toVec3(p2).sub(vv).normalize();
    const totalAngle = Math.acos(THREE.MathUtils.clamp(u1.dot(u2), -1, 1));
    const r = Math.min(0.72, toVec3(p1).distanceTo(vv) * 0.36, toVec3(p2).distanceTo(vv) * 0.36);

    const pts: Vec3Tuple[] = [];
    const steps = 18;
    const axis = new THREE.Vector3().crossVectors(u1, u2);
    if (axis.lengthSq() < 1e-8) return { arcPoints: [], labelPos: null as Vec3Tuple | null };
    axis.normalize();

    for (let i = 0; i <= steps; i++) {
      const t = (i / steps) * totalAngle;
      const dir = u1.clone().applyAxisAngle(axis, t).multiplyScalar(r);
      const pos = vv.clone().add(dir);
      pts.push([pos.x, pos.y, pos.z]);
    }
    const midDir = u1.clone().applyAxisAngle(axis, totalAngle * 0.5).multiplyScalar(r * 1.55);
    const lp = vv.clone().add(midDir);
    return { arcPoints: pts, labelPos: [lp.x, lp.y, lp.z] as Vec3Tuple };
  }, [angle, pointMap]);

  if (arcPoints.length < 2 || !labelPos) return null;

  const arcColor = highlighted ? theme.angleHighlight : theme.angleColor;

  return (
    <group>
      <Line points={arcPoints} color={arcColor} lineWidth={highlighted ? 3.8 : 2.6} />
      <Html position={labelPos} center zIndexRange={[5, 0]}>
        <div
          className="px-1.5 py-0.5 rounded-md text-[11px] font-mono font-semibold whitespace-nowrap pointer-events-none select-none border shadow-sm"
          style={{
            backgroundColor: theme.labelBg,
            borderColor: arcColor,
            color: theme.isLight ? (highlighted ? '#b45309' : '#0369a1') : (highlighted ? '#fde047' : '#e0f2fe'),
          }}
        >
          ∠{angle.points[0]}{angle.points[1]}{angle.points[2]} = {angle.label}
        </div>
      </Html>
    </group>
  );
};

const AxisMarkers: React.FC<{ length?: number; theme: ViewerTheme }> = ({ length = 3.6, theme }) => {
  const ticks = useMemo(() => {
    const arr: number[] = [];
    const maxTick = Math.max(1, Math.floor(length - 0.35));
    for (let i = 1; i <= maxTick; i++) arr.push(i);
    return arr;
  }, [length]);

  const neg = -Math.max(1.2, length * 0.42);
  const labelStyle = (color: string) => ({
    color,
    backgroundColor: theme.labelBg,
    fontFamily: "'KaTeX_Math', 'Times New Roman', serif",
  });

  return (
    <group>
      {/* Ox, Oy, Oz lines through origin O */}
      <Line points={[[neg, 0, 0], [length, 0, 0]]} color={theme.axisX} lineWidth={2.0} />
      <Line points={[[0, Math.max(neg * 0.4, -0.8), 0], [0, length, 0]]} color={theme.axisY} lineWidth={2.0} />
      <Line points={[[0, 0, neg], [0, 0, length]]} color={theme.axisZ} lineWidth={2.0} />

      {/* Cone arrowheads */}
      <mesh position={[length + 0.08, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
        <coneGeometry args={[0.09, 0.24, 16]} />
        <meshBasicMaterial color={theme.axisX} />
      </mesh>
      <mesh position={[0, length + 0.08, 0]}>
        <coneGeometry args={[0.09, 0.24, 16]} />
        <meshBasicMaterial color={theme.axisY} />
      </mesh>
      <mesh position={[0, 0, length + 0.08]} rotation={[Math.PI / 2, 0, 0]}>
        <coneGeometry args={[0.09, 0.24, 16]} />
        <meshBasicMaterial color={theme.axisZ} />
      </mesh>

      {/* Unit ticks */}
      {ticks.map((t) => (
        <group key={`ax-tick-${t}`}>
          <Line points={[[t, -0.07, 0], [t, 0.07, 0]]} color={theme.axisX} lineWidth={1.3} />
          <Line points={[[-0.07, t, 0], [0.07, t, 0]]} color={theme.axisY} lineWidth={1.3} />
          <Line points={[[0, -0.07, t], [0, 0.07, t]]} color={theme.axisZ} lineWidth={1.3} />
        </group>
      ))}

      {/* Origin & axis labels */}
      <Html position={[-0.28, -0.22, -0.28]} center zIndexRange={[4, 0]}>
        <span
          className="text-[11px] font-semibold italic select-none pointer-events-none px-0.5 rounded"
          style={labelStyle(theme.textSecondary)}
        >
          O
        </span>
      </Html>
      <Html position={[length + 0.36, 0, 0]} center zIndexRange={[4, 0]}>
        <span
          className="text-sm font-bold italic select-none pointer-events-none px-0.5 rounded"
          style={labelStyle(theme.axisX)}
        >
          x
        </span>
      </Html>
      <Html position={[0, length + 0.36, 0]} center zIndexRange={[4, 0]}>
        <span
          className="text-sm font-bold italic select-none pointer-events-none px-0.5 rounded"
          style={labelStyle(theme.axisY)}
        >
          y
        </span>
      </Html>
      <Html position={[0, 0, length + 0.36]} center zIndexRange={[4, 0]}>
        <span
          className="text-sm font-bold italic select-none pointer-events-none px-0.5 rounded"
          style={labelStyle(theme.axisZ)}
        >
          z
        </span>
      </Html>
    </group>
  );
};

/** Renders a segment with automatic per-pixel occlusion: visible=solid, occluded=dashed. */
const OcclusionAwareLine: React.FC<{
  points: [Vec3Tuple, Vec3Tuple];
  visibleColor: string;
  occludedColor: string;
  visibleWidth: number;
  occludedWidth: number;
  autoHiddenLines: boolean;
  alwaysDashed: boolean;
}> = ({
  points,
  visibleColor,
  occludedColor,
  visibleWidth,
  occludedWidth,
  autoHiddenLines,
  alwaysDashed,
}) => {
  if (!autoHiddenLines) {
    return (
      <Line
        points={points}
        color={alwaysDashed ? occludedColor : visibleColor}
        lineWidth={alwaysDashed ? occludedWidth : visibleWidth}
        dashed={alwaysDashed}
        dashSize={0.2}
        gapSize={0.13}
      />
    );
  }

  return (
    <group>
      {/* Pass 1: Fragments in front of occluder faces -> SOLID */}
      <Line
        points={points}
        color={visibleColor}
        lineWidth={alwaysDashed ? occludedWidth : visibleWidth}
        dashed={alwaysDashed}
        dashSize={0.2}
        gapSize={0.13}
        depthTest={true}
        depthWrite={false}
        depthFunc={THREE.LessEqualDepth}
        renderOrder={1}
      />
      {/* Pass 2: Fragments behind occluder faces -> DASHED */}
      <Line
        points={points}
        color={occludedColor}
        lineWidth={occludedWidth}
        dashed={true}
        dashSize={0.22}
        gapSize={0.14}
        transparent={true}
        opacity={0.78}
        depthTest={true}
        depthWrite={false}
        depthFunc={THREE.GreaterDepth}
        renderOrder={2}
      />
    </group>
  );
};

function gcd(a: number, b: number): number {
  let x = Math.abs(a);
  let y = Math.abs(b);
  while (y !== 0) {
    const t = y;
    y = x % y;
    x = t;
  }
  return x || 1;
}

/** Formats numbers as exact radicals (e.g. √2, 2√3/3, −√6/2) instead of decimal approximations when matched. */
function fmtNum(n: number): string {
  if (Math.abs(n) < 1e-4) return '0';
  const sign = n < 0 ? '−' : '';
  const val = Math.abs(n);

  // Exact integer or clean decimal (<= 2 decimals)
  if (Math.abs(val - Math.round(val)) < 1e-3) {
    return `${sign}${Math.round(val)}`;
  }

  // Try matching common textbook radicals: (p/q) * sqrt(r)
  const rads = [2, 3, 5, 6, 7];
  for (const r of rads) {
    const ratio = val / Math.sqrt(r);
    for (let q = 1; q <= 6; q++) {
      const p = Math.round(ratio * q);
      if (p > 0 && p <= 24 && Math.abs(ratio - p / q) < 1.2e-3) {
        const g = gcd(p, q);
        const ps = p / g;
        const qs = q / g;
        const num = ps === 1 ? `√${r}` : `${ps}√${r}`;
        return qs === 1 ? `${sign}${num}` : `${sign}${num}/${qs}`;
      }
    }
  }

  const rounded = Math.round(val * 100) / 100;
  return `${sign}${rounded}`;
}

/** Interactive point sphere with generous hover hitbox and floating coordinate tooltip. */
const InteractivePoint: React.FC<{
  id: string;
  label: string;
  position: Vec3Tuple;
  displayCoords: Vec3Tuple;
  labelOffset: Vec3Tuple;
  color: string;
  highlightColor: string;
  highlighted: boolean;
  showLabel: boolean;
  theme: ViewerTheme;
  radius?: number;
}> = ({
  id,
  label,
  position,
  displayCoords,
  labelOffset,
  color,
  highlightColor,
  highlighted,
  showLabel,
  theme,
  radius = 0.078,
}) => {
  const [hovered, setHovered] = useState(false);

  useEffect(() => {
    return () => {
      if (hovered) document.body.style.cursor = 'auto';
    };
  }, [hovered]);

  const active = hovered || highlighted;

  return (
    <group>
      {/* Generous invisible hitbox so hovering points feels effortless */}
      <mesh
        position={position}
        onPointerOver={(e) => {
          e.stopPropagation();
          setHovered(true);
          document.body.style.cursor = 'pointer';
        }}
        onPointerOut={(e) => {
          e.stopPropagation();
          setHovered(false);
          document.body.style.cursor = 'auto';
        }}
      >
        <sphereGeometry args={[0.24, 12, 12]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>

      {/* Visible point sphere */}
      <mesh position={position}>
        <sphereGeometry args={[active ? Math.max(0.115, radius * 1.4) : radius, 20, 20]} />
        <meshStandardMaterial
          color={active ? highlightColor : color}
          roughness={0.3}
          emissive={active ? highlightColor : '#000000'}
          emissiveIntensity={active ? 0.35 : 0}
        />
      </mesh>

      {/* Regular vertex label */}
      {showLabel && !hovered && (
        <Html position={labelOffset} center zIndexRange={[5, 0]}>
          <div
            className="px-1.5 py-0.5 rounded-md text-xs font-bold pointer-events-none select-none shadow-sm border"
            style={{
              backgroundColor: theme.labelBg,
              borderColor: highlighted ? highlightColor : theme.labelBorder,
              color: theme.labelText,
            }}
          >
            {label}
          </div>
        </Html>
      )}

      {/* Hover coordinate tooltip */}
      {hovered && (
        <Html position={[position[0], position[1] + 0.42, position[2]]} center zIndexRange={[8, 0]}>
          <div
            className="px-2 py-1 rounded-lg text-[11px] font-mono font-semibold whitespace-nowrap pointer-events-none select-none shadow-md border"
            style={{
              backgroundColor: theme.panelBg,
              borderColor: highlightColor,
              color: theme.textPrimary,
            }}
          >
            {id}({fmtNum(displayCoords[0])}; {fmtNum(displayCoords[1])}; {fmtNum(displayCoords[2])})
          </div>
        </Html>
      )}
    </group>
  );
};

const SolidGeometryView: React.FC<{ scene: SceneGraph; theme: ViewerTheme }> = ({ scene, theme }) => {
  const xrayOpacity = useAppStore((s) => s.xrayOpacity);
  const showLabels = useAppStore((s) => s.showLabels);
  const showRightAngleMarks = useAppStore((s) => s.showRightAngleMarks);
  const autoHiddenLines = useAppStore((s) => s.autoHiddenLines);
  const activeStepId = useAppStore((s) => s.activeStepId);

  const pointMap = useMemo(() => {
    const m = new Map<string, Vec3Tuple>();
    for (const p of scene.points) m.set(p.id, p.position);
    return m;
  }, [scene.points]);

  const activeStep = useMemo(
    () => scene.steps.find((st) => st.step_id === activeStepId) ?? null,
    [scene.steps, activeStepId],
  );

  const hlSegs = useMemo(() => new Set(activeStep?.highlight_segment_ids ?? []), [activeStep]);
  const hlAngles = useMemo(() => new Set(activeStep?.highlight_angle_ids ?? []), [activeStep]);
  const hlPts = useMemo(() => new Set(activeStep?.highlight_point_ids ?? []), [activeStep]);

  // Deduplicate angles that refer to the exact same vertex triple (keep latest / highlighted)
  const visibleAngles = useMemo(() => {
    const byTriple = new Map<string, Angle3D>();
    for (const ang of scene.angles) {
      const visible = ang.step_id == null || activeStepId == null || ang.step_id <= activeStepId;
      if (!visible) continue;
      const key = ang.points.join('-');
      const existing = byTriple.get(key);
      if (!existing || hlAngles.has(ang.id)) {
        byTriple.set(key, ang);
      }
    }
    return Array.from(byTriple.values());
  }, [scene.angles, activeStepId, hlAngles]);

  const center = scene.bounding_box.center;

  const resolveSegColor = (rawColor: string, isDashed: boolean, isHighlighted: boolean): string => {
    if (isHighlighted) return theme.edgeHighlight;
    const low = rawColor.toLowerCase();
    // Altitude / perpendicular red
    if (low === '#ef4444' || low === '#f87171') return theme.edgeAltitude;
    // Highlight / amber
    if (low === '#f59e0b' || low === '#fbbf24') return theme.edgeHighlight;
    // Primary structural edge
    if (isDashed) return theme.edgeHidden;
    return theme.edgePrimary;
  };

  return (
    <group>
      {/* Primitive solids (cone / cylinder / sphere) with invisible depth occluder */}
      {scene.primitives.map((pr) => (
        <group key={pr.id} position={pr.center}>
          {autoHiddenLines && (
            <mesh renderOrder={0}>
              {pr.kind === 'cone' && <coneGeometry args={[pr.radius, pr.height, 56, 1, false]} />}
              {pr.kind === 'cylinder' && <cylinderGeometry args={[pr.radius, pr.radius, pr.height, 56, 1, false]} />}
              {pr.kind === 'sphere' && <sphereGeometry args={[pr.radius, 44, 34]} />}
              <meshBasicMaterial
                colorWrite={false}
                depthWrite={true}
                side={THREE.DoubleSide}
                polygonOffset={true}
                polygonOffsetFactor={1.5}
                polygonOffsetUnits={2.0}
              />
            </mesh>
          )}
          <mesh renderOrder={3}>
            {pr.kind === 'cone' && <coneGeometry args={[pr.radius, pr.height, 56, 1, false]} />}
            {pr.kind === 'cylinder' && <cylinderGeometry args={[pr.radius, pr.radius, pr.height, 56, 1, false]} />}
            {pr.kind === 'sphere' && <sphereGeometry args={[pr.radius, 44, 34]} />}
            <meshStandardMaterial
              color={theme.faceTint}
              transparent
              opacity={Math.max(0.08, xrayOpacity * 0.85)}
              side={THREE.DoubleSide}
              depthWrite={false}
              roughness={0.35}
            />
          </mesh>
        </group>
      ))}

      {/* Faces */}
      {scene.faces.map((face) => (
        <FaceMesh
          key={face.id}
          face={face}
          pointMap={pointMap}
          xrayOpacity={xrayOpacity}
          theme={theme}
          writeDepthOccluder={autoHiddenLines}
        />
      ))}

      {/* Segments (dynamic solid/dashed based on camera occlusion) */}
      {scene.segments.map((seg) => {
        const a = pointMap.get(seg.from_pt);
        const b = pointMap.get(seg.to_pt);
        if (!a || !b) return null;
        const isHighlighted = hlSegs.has(seg.id);
        const stepVisible = seg.step_id == null || activeStepId == null || seg.step_id <= activeStepId;
        if (!stepVisible) return null;

        const isInternalHelper = seg.style === 'dashed';
        const visibleColor = resolveSegColor(seg.color, false, isHighlighted);
        const occludedColor = isHighlighted
          ? theme.edgeHighlight
          : seg.color.toLowerCase() === '#ef4444'
            ? theme.edgeAltitude
            : theme.edgeHidden;

        return (
          <OcclusionAwareLine
            key={seg.id}
            points={[a, b]}
            visibleColor={visibleColor}
            occludedColor={occludedColor}
            visibleWidth={isHighlighted ? 4.2 : 2.7}
            occludedWidth={isHighlighted ? 3.0 : 1.9}
            autoHiddenLines={autoHiddenLines}
            alwaysDashed={isInternalHelper}
          />
        );
      })}

      {/* Textbook right-angle marks (∟) */}
      {showRightAngleMarks && <RightAngleMarks scene={scene} pointMap={pointMap} theme={theme} />}

      {/* Angles */}
      {visibleAngles.map((ang) => (
        <AngleArc
          key={ang.id}
          angle={ang}
          pointMap={pointMap}
          highlighted={hlAngles.has(ang.id)}
          theme={theme}
        />
      ))}

      {/* Points & Crisp Billboard Labels with hover coordinates */}
      {scene.points.map((pt) => {
        const isHighlighted = hlPts.has(pt.id);
        const dir = toVec3(pt.position).sub(toVec3(center));
        if (dir.lengthSq() < 1e-4) dir.set(0, 1, 0);
        dir.normalize();
        const labelOffset: Vec3Tuple = [
          pt.position[0] + dir.x * 0.34,
          pt.position[1] + dir.y * 0.28 + 0.08,
          pt.position[2] + dir.z * 0.34,
        ];
        return (
          <InteractivePoint
            key={pt.id}
            id={pt.id}
            label={pt.label}
            position={pt.position}
            displayCoords={pt.position}
            labelOffset={labelOffset}
            color={theme.pointColor}
            highlightColor={theme.edgeHighlight}
            highlighted={isHighlighted}
            showLabel={showLabels}
            theme={theme}
          />
        );
      })}
    </group>
  );
};

/** Crisp 2D Cartesian grid on the XY plane with arrows, integer ticks, and O/x/y labels. */
const CartesianGridOxy: React.FC<{
  xMin: number;
  xMax: number;
  yMin: number;
  yMax: number;
  theme: ViewerTheme;
  zOffset?: number;
}> = ({ xMin, xMax, yMin, yMax, theme, zOffset = -0.02 }) => {
  const { minorLines, majorLines, xTicks, yTicks } = useMemo(() => {
    const minor: Vec3Tuple[][] = [];
    const major: Vec3Tuple[][] = [];
    const xt: number[] = [];
    const yt: number[] = [];

    const x0 = Math.floor(xMin);
    const x1 = Math.ceil(xMax);
    const y0 = Math.floor(yMin);
    const y1 = Math.ceil(yMax);

    for (let x = x0; x <= x1; x++) {
      if (x !== 0) major.push([[x, y0, zOffset], [x, y1, zOffset]]);
      if (x !== 0) xt.push(x);
      if (x < x1) {
        const xm = x + 0.5;
        minor.push([[xm, y0, zOffset], [xm, y1, zOffset]]);
      }
    }
    for (let y = y0; y <= y1; y++) {
      if (y !== 0) major.push([[x0, y, zOffset], [x1, y, zOffset]]);
      if (y !== 0) yt.push(y);
      if (y < y1) {
        const ym = y + 0.5;
        minor.push([[x0, ym, zOffset], [x1, ym, zOffset]]);
      }
    }
    return { minorLines: minor, majorLines: major, xTicks: xt, yTicks: yt };
  }, [xMin, xMax, yMin, yMax, zOffset]);

  const x0 = Math.floor(xMin);
  const x1 = Math.ceil(xMax);
  const y0 = Math.floor(yMin);
  const y1 = Math.ceil(yMax);

  return (
    <group>
      {/* Minor half-unit grid lines */}
      {minorLines.map((pts, i) => (
        <Line key={`mn-${i}`} points={pts} color={theme.gridCell} lineWidth={0.6} transparent opacity={0.45} />
      ))}
      {/* Major unit grid lines */}
      {majorLines.map((pts, i) => (
        <Line key={`mj-${i}`} points={pts} color={theme.gridSection} lineWidth={0.95} transparent opacity={0.68} />
      ))}

      {/* Main Ox and Oy axes */}
      <Line points={[[x0 - 0.3, 0, zOffset + 0.005], [x1 + 0.45, 0, zOffset + 0.005]]} color={theme.axisX} lineWidth={2.3} />
      <Line points={[[0, y0 - 0.3, zOffset + 0.005], [0, y1 + 0.45, zOffset + 0.005]]} color={theme.axisY} lineWidth={2.3} />

      {/* Axis arrows */}
      <mesh position={[x1 + 0.48, 0, zOffset + 0.005]} rotation={[0, 0, -Math.PI / 2]}>
        <coneGeometry args={[0.1, 0.26, 16]} />
        <meshBasicMaterial color={theme.axisX} />
      </mesh>
      <mesh position={[0, y1 + 0.48, zOffset + 0.005]}>
        <coneGeometry args={[0.1, 0.26, 16]} />
        <meshBasicMaterial color={theme.axisY} />
      </mesh>

      {/* Axis labels (textbook italic math serif) */}
      <Html position={[x1 + 0.78, -0.04, zOffset]} center zIndexRange={[4, 0]}>
        <span
          className="text-sm font-bold italic select-none pointer-events-none"
          style={{ color: theme.axisX, fontFamily: "'KaTeX_Math', 'Times New Roman', serif" }}
        >
          x
        </span>
      </Html>
      <Html position={[0.3, y1 + 0.56, zOffset]} center zIndexRange={[4, 0]}>
        <span
          className="text-sm font-bold italic select-none pointer-events-none"
          style={{ color: theme.axisY, fontFamily: "'KaTeX_Math', 'Times New Roman', serif" }}
        >
          y
        </span>
      </Html>
      <Html position={[-0.28, -0.3, zOffset]} center zIndexRange={[4, 0]}>
        <span
          className="text-xs font-semibold italic select-none pointer-events-none px-0.5 rounded"
          style={{
            color: theme.textSecondary,
            backgroundColor: theme.labelBg,
            fontFamily: "'KaTeX_Math', 'Times New Roman', serif",
          }}
        >
          O
        </span>
      </Html>

      {/* Integer ticks & numbers */}
      {xTicks.map((x) => (
        <group key={`xt-${x}`}>
          <Line points={[[x, -0.09, zOffset + 0.005], [x, 0.09, zOffset + 0.005]]} color={theme.axisX} lineWidth={1.4} />
          <Html position={[x, -0.32, zOffset]} center zIndexRange={[4, 0]}>
            <span
              className="text-[10px] font-mono select-none pointer-events-none px-0.5 rounded"
              style={{ color: theme.textMuted, backgroundColor: theme.labelBg }}
            >
              {x}
            </span>
          </Html>
        </group>
      ))}
      {yTicks.map((y) => (
        <group key={`yt-${y}`}>
          <Line points={[[-0.09, y, zOffset + 0.005], [0.09, y, zOffset + 0.005]]} color={theme.axisY} lineWidth={1.4} />
          <Html position={[-0.4, y, zOffset]} center zIndexRange={[4, 0]}>
            <span
              className="text-[10px] font-mono select-none pointer-events-none px-0.5 rounded"
              style={{ color: theme.textMuted, backgroundColor: theme.labelBg }}
            >
              {y}
            </span>
          </Html>
        </group>
      ))}
    </group>
  );
};

function buildFilledRegionGeometry(calc: CalculusData): THREE.ShapeGeometry | null {
  const c0 = calc.curves[0];
  if (!c0 || c0.samples.length < 2) return null;
  const c1 = calc.curves[1];
  const shape = new THREE.Shape();
  shape.moveTo(c0.samples[0].x, c0.samples[0].y);
  for (let i = 1; i < c0.samples.length; i++) {
    shape.lineTo(c0.samples[i].x, c0.samples[i].y);
  }
  if (c1 && c1.samples.length >= 2) {
    for (let i = c1.samples.length - 1; i >= 0; i--) {
      shape.lineTo(c1.samples[i].x, c1.samples[i].y);
    }
  } else {
    const last = c0.samples[c0.samples.length - 1];
    const first = c0.samples[0];
    shape.lineTo(last.x, 0);
    shape.lineTo(first.x, 0);
  }
  shape.closePath();
  return new THREE.ShapeGeometry(shape, 24);
}

const Calculus3DView: React.FC<{ scene: SceneGraph; theme: ViewerTheme }> = ({ scene, theme }) => {
  const calc = scene.calculus;
  const revolutionAngle = useAppStore((s) => s.revolutionAngle);
  const setRevolutionAngle = useAppStore((s) => s.setRevolutionAngle);
  const isAnimatingRev = useAppStore((s) => s.isAnimatingRev);
  const setIsAnimatingRev = useAppStore((s) => s.setIsAnimatingRev);
  const crossSectionPos = useAppStore((s) => s.crossSectionPos);
  const xrayOpacity = useAppStore((s) => s.xrayOpacity);
  const showAxes = useAppStore((s) => s.showAxes);

  useFrame((_state, delta) => {
    if (!isAnimatingRev) return;
    const next = revolutionAngle + delta * 95;
    if (next >= 360) {
      setRevolutionAngle(360);
      setIsAnimatingRev(false);
    } else {
      setRevolutionAngle(next);
    }
  });

  const isArea2D = calc?.subtype === 'area_between_curves';

  const regionGeo = useMemo(() => {
    if (!calc) return null;
    return buildFilledRegionGeometry(calc);
  }, [calc]);

  const latheGeos = useMemo(() => {
    if (!calc || calc.subtype !== 'solid_of_revolution') return [];
    const phiLength = THREE.MathUtils.degToRad(Math.max(1, revolutionAngle));
    return calc.curves
      .filter((c) => c.samples.length >= 2 && c.expr.trim() !== '0')
      .map((c, idx) => {
        const pts = c.samples.map((p) => new THREE.Vector2(Math.max(Math.abs(p.y), 0.002), p.x));
        const geo = new THREE.LatheGeometry(pts, 96, 0, phiLength);
        geo.computeVertexNormals();
        return { id: c.id, color: idx === 0 ? theme.curvePrimary : theme.curveSecondary, geo };
      });
  }, [calc, revolutionAngle, theme]);

  useEffect(() => {
    return () => {
      regionGeo?.dispose();
      latheGeos.forEach((l) => l.geo.dispose());
    };
  }, [regionGeo, latheGeos]);

  if (!calc) return null;
  const [a, b] = calc.bounds;
  const allYs = calc.curves.flatMap((c) => c.samples.map((p) => p.y)).concat([0]);
  const yMinRaw = Math.min(...allYs);
  const yMaxRaw = Math.max(...allYs);
  const gridXMin = Math.min(a, 0) - 1.5;
  const gridXMax = Math.max(b, 0) + 1.5;
  const gridYMin = isArea2D ? Math.min(yMinRaw, 0) - 1.2 : -Math.max(Math.abs(yMaxRaw), Math.abs(yMinRaw), 2) - 0.8;
  const gridYMax = isArea2D ? Math.max(yMaxRaw, 0) + 1.2 : Math.max(Math.abs(yMaxRaw), Math.abs(yMinRaw), 2) + 0.8;

  const curve0 = calc.curves[0];
  const curve1 = calc.curves[1];

  const sampleCurveAt = (c: typeof curve0 | undefined, t: number): number => {
    if (!c || c.samples.length < 2) return 0;
    const idx = THREE.MathUtils.clamp(t, 0, 1) * (c.samples.length - 1);
    const i0 = Math.floor(idx);
    const i1 = Math.min(c.samples.length - 1, i0 + 1);
    const f = idx - i0;
    return c.samples[i0].y * (1 - f) + c.samples[i1].y * f;
  };

  const sliceX = a + (b - a) * crossSectionPos;
  const sliceY1 = sampleCurveAt(curve0, crossSectionPos);
  const sliceY2 = sampleCurveAt(curve1, crossSectionPos);
  const rOuter = Math.max(Math.abs(sliceY1), Math.abs(sliceY2), 0.05);
  const rInner = Math.min(Math.abs(sliceY1), Math.abs(sliceY2));
  const hasHole = rInner > 0.04 && rOuter - rInner > 0.04;

  const endAY1 = sampleCurveAt(curve0, 0);
  const endBY1 = sampleCurveAt(curve0, 1);
  const endAY2 = sampleCurveAt(curve1, 0);
  const endBY2 = sampleCurveAt(curve1, 1);

  return (
    <group>
      {/* Crisp 2D Cartesian Coordinate Grid (Oxy) + optional Oz axis in 3D revolution mode */}
      {showAxes && (
        <group>
          <CartesianGridOxy
            xMin={gridXMin}
            xMax={gridXMax}
            yMin={gridYMin}
            yMax={gridYMax}
            theme={theme}
            zOffset={isArea2D ? -0.02 : -0.01}
          />
          {!isArea2D && (
            <group>
              <Line points={[[0, 0, -3.2], [0, 0, 3.6]]} color={theme.axisZ} lineWidth={2.0} />
              <mesh position={[0, 0, 3.68]} rotation={[Math.PI / 2, 0, 0]}>
                <coneGeometry args={[0.09, 0.24, 16]} />
                <meshBasicMaterial color={theme.axisZ} />
              </mesh>
              <Html position={[0, 0, 4.0]} center zIndexRange={[4, 0]}>
                <span
                  className="text-sm font-bold italic select-none pointer-events-none px-0.5 rounded"
                  style={{
                    color: theme.axisZ,
                    backgroundColor: theme.labelBg,
                    fontFamily: "'KaTeX_Math', 'Times New Roman', serif",
                  }}
                >
                  z
                </span>
              </Html>
            </group>
          )}
        </group>
      )}

      {/* Dashed boundary guides x = a and x = b */}
      <Line
        points={[[a, isArea2D ? Math.min(endAY1, endAY2, 0) : -Math.abs(endAY1), 0], [a, Math.max(endAY1, endAY2, 0), 0]]}
        color={theme.edgeHidden}
        lineWidth={1.6}
        dashed
        dashSize={0.14}
        gapSize={0.1}
      />
      <Line
        points={[[b, isArea2D ? Math.min(endBY1, endBY2, 0) : -Math.abs(endBY1), 0], [b, Math.max(endBY1, endBY2, 0), 0]]}
        color={theme.edgeHidden}
        lineWidth={1.6}
        dashed
        dashSize={0.14}
        gapSize={0.1}
      />

      {/* Filled 2D region between curves (smooth ShapeGeometry) */}
      {regionGeo && (
        <mesh
          geometry={regionGeo}
          rotation={isArea2D ? [0, 0, 0] : [THREE.MathUtils.degToRad(revolutionAngle), 0, 0]}
        >
          <meshStandardMaterial
            color={theme.curvePrimary}
            transparent
            opacity={isArea2D ? 0.34 : 0.42}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
      )}

      {/* Crisp smooth curves in XY plane + hoverable endpoints */}
      {calc.curves.map((c, idx) => {
        const color = idx === 0 ? theme.curvePrimary : theme.curveSecondary;
        const pStart = c.samples[0];
        const pEnd = c.samples[c.samples.length - 1];
        return (
          <group key={c.id}>
            <Line
              points={c.samples.map((p) => [p.x, p.y, 0.01] as Vec3Tuple)}
              color={color}
              lineWidth={3.4}
            />
            {pStart && (
              <InteractivePoint
                id={`${c.id}(a)`}
                label=""
                position={[pStart.x, pStart.y, 0.02]}
                displayCoords={[pStart.x, pStart.y, 0]}
                labelOffset={[pStart.x, pStart.y + 0.3, 0.02]}
                color={color}
                highlightColor={theme.edgeHighlight}
                highlighted={false}
                showLabel={false}
                theme={theme}
                radius={0.075}
              />
            )}
            {pEnd && (
              <InteractivePoint
                id={`${c.id}(b)`}
                label=""
                position={[pEnd.x, pEnd.y, 0.02]}
                displayCoords={[pEnd.x, pEnd.y, 0]}
                labelOffset={[pEnd.x, pEnd.y + 0.3, 0.02]}
                color={color}
                highlightColor={theme.edgeHighlight}
                highlighted={false}
                showLabel={false}
                theme={theme}
                radius={0.075}
              />
            )}
          </group>
        );
      })}

      {/* Smooth 96-segment Lathe solid of revolution around Ox */}
      {!isArea2D && revolutionAngle > 2 && (
        <group rotation={[0, 0, -Math.PI / 2]}>
          {latheGeos.map((l) => (
            <mesh key={l.id} geometry={l.geo}>
              <meshPhysicalMaterial
                color={l.color}
                transparent
                opacity={Math.max(0.24, Math.min(0.62, xrayOpacity * 1.45))}
                side={THREE.DoubleSide}
                depthWrite={false}
                roughness={0.28}
                metalness={0.08}
                clearcoat={0.25}
              />
            </mesh>
          ))}
        </group>
      )}

      {/* Sliding cross-section indicator */}
      {isArea2D ? (
        <group position={[sliceX, 0, 0.02]}>
          <Line
            points={[[0, sliceY2, 0], [0, sliceY1, 0]]}
            color={theme.sectionTint}
            lineWidth={3.8}
          />
          <Html position={[0, Math.max(sliceY1, sliceY2) + 0.38, 0]} center zIndexRange={[5, 0]}>
            <div
              className="px-1.5 py-0.5 rounded-md text-[11px] font-mono font-semibold border whitespace-nowrap pointer-events-none shadow-sm"
              style={{
                backgroundColor: theme.labelBg,
                borderColor: theme.sectionTint,
                color: theme.labelText,
              }}
            >
              x = {sliceX.toFixed(2)}, h = {Math.abs(sliceY1 - sliceY2).toFixed(2)}
            </div>
          </Html>
        </group>
      ) : (
        <group position={[sliceX, 0, 0]}>
          <mesh rotation={[0, Math.PI / 2, 0]}>
            {hasHole ? (
              <ringGeometry args={[rInner, rOuter, 64]} />
            ) : (
              <circleGeometry args={[rOuter, 64]} />
            )}
            <meshStandardMaterial
              color={theme.sectionTint}
              transparent
              opacity={0.48}
              side={THREE.DoubleSide}
              depthWrite={false}
            />
          </mesh>
          <Html position={[0, rOuter + 0.42, 0]} center zIndexRange={[5, 0]}>
            <div
              className="px-1.5 py-0.5 rounded-md text-[11px] font-mono font-semibold border whitespace-nowrap pointer-events-none shadow-sm"
              style={{
                backgroundColor: theme.labelBg,
                borderColor: theme.sectionTint,
                color: theme.labelText,
              }}
            >
              x = {sliceX.toFixed(2)} · S(x) ≈ {(Math.PI * (rOuter * rOuter - (hasHole ? rInner * rInner : 0))).toFixed(2)}
            </div>
          </Html>
        </group>
      )}
    </group>
  );
};

const OxyzPlaneMesh: React.FC<{ plane: OxyzPlaneSpec; xrayOpacity: number; theme: ViewerTheme }> = ({
  plane,
  xrayOpacity,
  theme,
}) => {
  const { position, quaternion } = useMemo(() => {
    const normalMath = new THREE.Vector3(plane.a, plane.b, plane.c);
    const normSq = normalMath.lengthSq();
    if (normSq < 1e-8) {
      return { position: new THREE.Vector3(0, 0, 0), quaternion: new THREE.Quaternion() };
    }
    const pointMath = normalMath.clone().multiplyScalar(-plane.d / normSq);
    const posThree = new THREE.Vector3(pointMath.x, pointMath.z, -pointMath.y);
    const nThree = new THREE.Vector3(plane.a, plane.c, -plane.b).normalize();
    const quat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), nThree);
    return { position: posThree, quaternion: quat };
  }, [plane]);

  return (
    <mesh position={position} quaternion={quaternion}>
      <planeGeometry args={[9, 9]} />
      <meshStandardMaterial
        color={theme.faceTint}
        transparent
        opacity={Math.max(0.14, xrayOpacity * 1.15)}
        side={THREE.DoubleSide}
        depthWrite={false}
      />
    </mesh>
  );
};

const OxyzView: React.FC<{ scene: SceneGraph; theme: ViewerTheme }> = ({ scene, theme }) => {
  const xrayOpacity = useAppStore((s) => s.xrayOpacity);
  const showLabels = useAppStore((s) => s.showLabels);

  const mapPt = (p: Vec3Tuple): Vec3Tuple => [p[0], p[2], -p[1]];

  return (
    <group>
      {scene.oxyz_planes.map((pl) => (
        <OxyzPlaneMesh key={pl.name} plane={pl} xrayOpacity={xrayOpacity} theme={theme} />
      ))}

      {scene.oxyz_lines.map((ln) => {
        const p0 = toVec3(mapPt(ln.point));
        const d = toVec3(mapPt(ln.direction)).normalize();
        const a = p0.clone().addScaledVector(d, -5);
        const b = p0.clone().addScaledVector(d, 5);
        return (
          <Line
            key={ln.name}
            points={[[a.x, a.y, a.z], [b.x, b.y, b.z]]}
            color={theme.edgeAltitude}
            lineWidth={2.8}
          />
        );
      })}

      {scene.oxyz_spheres.map((sp) => (
        <mesh key={sp.name} position={mapPt(sp.center)}>
          <sphereGeometry args={[sp.radius, 40, 32]} />
          <meshStandardMaterial
            color={theme.faceTint}
            transparent
            opacity={Math.max(0.08, xrayOpacity * 0.72)}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
      ))}

      {scene.points.map((pt) => {
        // Inverse-map Three.js (x, z, -y) back to math Oxyz (x, y, z) for accurate tooltip
        const mathCoords: Vec3Tuple = [pt.position[0], -pt.position[2], pt.position[1]];
        return (
          <InteractivePoint
            key={pt.id}
            id={pt.id}
            label={pt.label}
            position={pt.position}
            displayCoords={mathCoords}
            labelOffset={[pt.position[0], pt.position[1] + 0.35, pt.position[2]]}
            color={theme.edgeHighlight}
            highlightColor={theme.accent}
            highlighted={false}
            showLabel={showLabels}
            theme={theme}
            radius={0.1}
          />
        );
      })}
    </group>
  );
};

const CameraController: React.FC<{ is2DMode: boolean }> = ({ is2DMode }) => {
  const { camera } = useThree();
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const cameraRequest = useAppStore((s) => s.cameraRequest);
  const targetPos = useRef<THREE.Vector3 | null>(null);
  const targetLook = useRef<THREE.Vector3 | null>(null);

  useEffect(() => {
    if (!cameraRequest) return;
    if (is2DMode && controlsRef.current) {
      // Snap cleanly to orthogonal front XY view when switching into 2D Oxy mode
      camera.position.copy(toVec3(cameraRequest.position));
      controlsRef.current.target.copy(toVec3(cameraRequest.target));
      camera.up.set(0, 1, 0);
      controlsRef.current.update();
      targetPos.current = null;
      targetLook.current = null;
      return;
    }
    targetPos.current = toVec3(cameraRequest.position);
    targetLook.current = toVec3(cameraRequest.target);
  }, [cameraRequest, is2DMode, camera]);

  useFrame((_state, delta) => {
    if (!targetPos.current || !targetLook.current || !controlsRef.current) return;
    const t = Math.min(1, delta * 5.2);
    camera.position.lerp(targetPos.current, t);
    controlsRef.current.target.lerp(targetLook.current, t);
    controlsRef.current.update();
    if (
      camera.position.distanceTo(targetPos.current) < 0.05 &&
      controlsRef.current.target.distanceTo(targetLook.current) < 0.05
    ) {
      targetPos.current = null;
      targetLook.current = null;
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      onStart={() => {
        // Immediately cancel any camera transition when user grabs/rotates the view
        targetPos.current = null;
        targetLook.current = null;
      }}
      enableRotate={!is2DMode}
      enablePan={true}
      enableZoom={true}
      mouseButtons={
        is2DMode
          ? { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.PAN }
          : undefined
      }
      enableDamping
      dampingFactor={0.08}
      maxDistance={42}
      minDistance={1.5}
    />
  );
};

const SceneLegend: React.FC<{ scene: SceneGraph; theme: ViewerTheme }> = ({ scene, theme }) => {
  const showLegend = useAppStore((s) => s.showLegend);
  const setShowLegend = useAppStore((s) => s.setShowLegend);
  const initializedRef = useRef(false);

  useEffect(() => {
    if (initializedRef.current) return;
    initializedRef.current = true;
    if (typeof window !== 'undefined' && window.innerWidth < 1024) {
      setShowLegend(false);
    }
  }, [setShowLegend]);

  if (!showLegend) {
    return (
      <button
        type="button"
        onClick={() => setShowLegend(true)}
        className="pointer-events-auto absolute top-3 left-3 z-20 inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1.5 backdrop-blur-md shadow-sm text-[11px] font-medium transition-opacity hover:opacity-90 cursor-pointer"
        style={{
          backgroundColor: theme.labelBg,
          borderColor: theme.labelBorder,
          color: theme.textPrimary,
        }}
        title="Mở chú thích màu sắc"
      >
        <List className="w-3.5 h-3.5" style={{ color: theme.accent }} />
        <span>Chú thích</span>
      </button>
    );
  }

  return (
    <div
      className="pointer-events-auto absolute top-3 left-3 z-20 rounded-xl border px-2.5 py-2 backdrop-blur-md shadow-sm text-[11px] space-y-1.5 max-w-[220px]"
      style={{
        backgroundColor: theme.labelBg,
        borderColor: theme.labelBorder,
        color: theme.textSecondary,
      }}
    >
      <div
        className="flex items-center justify-between gap-3 pb-1 border-b"
        style={{ borderColor: theme.cardBorder }}
      >
        <span className="inline-flex items-center gap-1 font-semibold" style={{ color: theme.textPrimary }}>
          <List className="w-3 h-3" style={{ color: theme.accent }} />
          Chú thích
        </span>
        <button
          type="button"
          onClick={() => setShowLegend(false)}
          aria-label="Thu gọn chú thích"
          title="Thu gọn chú thích"
          className="p-0.5 rounded hover:opacity-75 cursor-pointer"
          style={{ color: theme.textMuted }}
        >
          <ChevronUp className="w-3.5 h-3.5" />
        </button>
      </div>

      {scene.domain === 'solid_geometry' && (
        <>
          <div className="flex items-center gap-2">
            <span className="inline-block w-5 h-0.5 rounded shrink-0" style={{ backgroundColor: theme.edgePrimary }} />
            <span>Cạnh chính (nét liền)</span>
          </div>
          <div className="flex items-center gap-2">
            <span
              className="inline-block w-5 border-t-2 border-dashed shrink-0"
              style={{ borderColor: theme.edgeHidden }}
            />
            <span>Đường khuất / đường chéo</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-block w-5 h-0.5 rounded shrink-0" style={{ backgroundColor: theme.edgeAltitude }} />
            <span>Đường cao (⊥ đáy)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-block w-5 h-0.5 rounded shrink-0" style={{ backgroundColor: theme.edgeHighlight }} />
            <span>Đối tượng / góc đang xét</span>
          </div>
        </>
      )}

      {scene.domain === 'calculus_3d' && scene.calculus && (
        <>
          {scene.calculus.curves.map((c, idx) => (
            <div key={c.id} className="flex items-center gap-2">
              <span
                className="inline-block w-5 h-0.5 rounded shrink-0"
                style={{ backgroundColor: idx === 0 ? theme.curvePrimary : theme.curveSecondary }}
              />
              <MathBlock
                latex={c.label || `y = ${c.expr}`}
                className="text-[11px]"
              />
            </div>
          ))}
          <div className="flex items-center gap-2">
            <span className="inline-block w-3 h-3 rounded-full opacity-75 shrink-0" style={{ backgroundColor: theme.sectionTint }} />
            <span>Mặt cắt S(x)</span>
          </div>
        </>
      )}

      {scene.domain === 'oxyz' && (
        <>
          <div className="flex items-center gap-2">
            <span className="inline-block w-3 h-3 rounded-sm opacity-60 shrink-0" style={{ backgroundColor: theme.faceTint }} />
            <span>Mặt phẳng (P) / Mặt cầu (S)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-block w-5 h-0.5 rounded shrink-0" style={{ backgroundColor: theme.edgeAltitude }} />
            <span>Đường thẳng d</span>
          </div>
        </>
      )}
    </div>
  );
};

export const Scene3D: React.FC = () => {
  const scene = useAppStore((s) => s.scene);
  const showAxes = useAppStore((s) => s.showAxes);
  const themeId = useAppStore((s) => s.themeId);
  const theme = VIEWER_THEMES[themeId];
  const isCalc = scene?.domain === 'calculus_3d';
  const is2DMode = Boolean(isCalc && scene?.calculus?.subtype === 'area_between_curves');

  return (
    <div className="relative w-full h-full" style={{ backgroundColor: theme.canvasBg }}>
      <Canvas
        camera={{ position: [6.2, 4.8, 6.8], fov: 40, near: 0.1, far: 140 }}
        dpr={[1, 2]}
        gl={{ antialias: true }}
      >
        <color attach="background" args={[theme.canvasBg]} />
        <ambientLight intensity={theme.isLight ? 0.95 : 0.78} />
        <directionalLight position={[10, 14, 10]} intensity={theme.isLight ? 0.95 : 1.15} />
        <directionalLight position={[-8, -4, -6]} intensity={0.35} color={theme.accent} />

        {/* Hide floor XZ grid in calculus 2D Oxy mode; show subtle floor grid in 3D modes */}
        {!isCalc && (
          <Grid
            position={[0, -0.015, 0]}
            args={[24, 24]}
            cellSize={1}
            cellThickness={0.55}
            cellColor={theme.gridCell}
            sectionSize={4}
            sectionThickness={1}
            sectionColor={theme.gridSection}
            fadeDistance={24}
            fadeStrength={1.2}
            infiniteGrid
          />
        )}

        {showAxes && !isCalc && (
          <AxisMarkers
            length={Math.max(3.6, Math.min(6.0, (scene?.bounding_box.radius ?? 2.5) * 1.45))}
            theme={theme}
          />
        )}

        {scene?.domain === 'solid_geometry' && <SolidGeometryView scene={scene} theme={theme} />}
        {scene?.domain === 'calculus_3d' && <Calculus3DView scene={scene} theme={theme} />}
        {scene?.domain === 'oxyz' && <OxyzView scene={scene} theme={theme} />}

        <CameraController is2DMode={is2DMode} />
      </Canvas>

      {scene && <SceneLegend scene={scene} theme={theme} />}

      {!scene && (
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div className="text-center text-sm" style={{ color: theme.textMuted }}>
            Chọn một đề bài mẫu bên trái hoặc nhập đề bài để dựng mô hình 3D.
          </div>
        </div>
      )}
    </div>
  );
};
