"use client";

import { Html, OrbitControls } from "@react-three/drei";
import { Canvas, useFrame, useThree, type ThreeEvent } from "@react-three/fiber";
import { useMemo, useRef, useState } from "react";
import * as THREE from "three";

import { oklchToSrgb, parseOklch } from "@/lib/color";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";

import { TIER_CONFIG, useGraphicsTier } from "@/hooks/useGraphicsTier";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import type { GalaxyArtist, GalaxyData, GraphicsTier } from "@/lib/types";

/* ---------- background starfield ---------- */

const starVertex = /* glsl */ `
  uniform float uTime;
  uniform float uPixelRatio;
  attribute float aScale;
  attribute float aPhase;
  varying float vAlpha;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = aScale * uPixelRatio * (60.0 / -mv.z);
    vAlpha = 0.4 + 0.6 * (0.5 + 0.5 * sin(uTime * 1.4 + aPhase));
  }
`;

const starFragment = /* glsl */ `
  varying float vAlpha;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float alpha = smoothstep(0.5, 0.05, d) * vAlpha;
    gl_FragColor = vec4(vec3(0.92, 0.90, 0.86), alpha * 0.7);
  }
`;

function Starfield({ tier, frozen }: { tier: GraphicsTier; frozen: boolean }) {
  const count = TIER_CONFIG[tier].bgStars;
  const material = useRef<THREE.ShaderMaterial>(null);
  const { positions, scales, phases } = useMemo(() => {
    const rng = mulberry32(7);
    const positions = new Float32Array(count * 3);
    const scales = new Float32Array(count);
    const phases = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      // shell distribution far behind the galaxy
      const r = 90 + rng() * 160;
      const theta = rng() * Math.PI * 2;
      const phi = Math.acos(2 * rng() - 1);
      positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      positions[i * 3 + 1] = r * Math.cos(phi);
      positions[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
      scales[i] = 0.3 + rng() * 1.2;
      phases[i] = rng() * Math.PI * 2;
    }
    return { positions, scales, phases };
  }, [count]);

  useFrame((state, delta) => {
    if (material.current && !frozen)
      material.current.uniforms.uTime!.value += delta;
    if (material.current)
      material.current.uniforms.uPixelRatio!.value = state.gl.getPixelRatio();
  });

  return (
    <points frustumCulled={false}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
        <bufferAttribute attach="attributes-aScale" args={[scales, 1]} />
        <bufferAttribute attach="attributes-aPhase" args={[phases, 1]} />
      </bufferGeometry>
      <shaderMaterial
        ref={material}
        vertexShader={starVertex}
        fragmentShader={starFragment}
        transparent
        depthWrite={false}
        uniforms={{ uTime: { value: 0 }, uPixelRatio: { value: 1 } }}
      />
    </points>
  );
}

/* ---------- artist stars (one draw call, glow in-shader) ---------- */

const artistVertex = /* glsl */ `
  uniform float uTime;
  uniform float uPixelRatio;
  attribute float aSize;
  attribute vec3 aColor;
  attribute float aPhase;
  attribute float aSelected;
  varying vec3 vColor;
  varying float vSelected;
  void main() {
    vColor = aColor;
    vSelected = aSelected;
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mv;
    float pulse = 1.0 + 0.12 * sin(uTime * 1.8 + aPhase) + aSelected * 0.6;
    gl_PointSize = aSize * pulse * uPixelRatio * (420.0 / -mv.z);
  }
`;

const artistFragment = /* glsl */ `
  varying vec3 vColor;
  varying float vSelected;
  void main() {
    vec2 uv = gl_PointCoord - 0.5;
    float d = length(uv);
    float core = smoothstep(0.28, 0.04, d);
    float glow = smoothstep(0.5, 0.08, d);
    vec3 gold = vec3(0.94, 0.79, 0.55);
    vec3 color = mix(vColor, vec3(1.0), core * 0.75);
    color = mix(color, gold, vSelected * glow * 0.5);
    float alpha = core + glow * glow * (0.5 + vSelected * 0.45);
    gl_FragColor = vec4(color, min(alpha, 1.0));
  }
`;

interface ArtistStarsProps {
  artists: GalaxyArtist[];
  frozen: boolean;
  selectedId: string | null;
  highlight: Set<string>;
  onSelect?: (artist: GalaxyArtist) => void;
  onHover?: (artist: GalaxyArtist | null) => void;
}

function ArtistStars({
  artists,
  frozen,
  selectedId,
  highlight,
  onSelect,
  onHover,
}: ArtistStarsProps) {
  const material = useRef<THREE.ShaderMaterial>(null);
  const selectedAttr = useRef<THREE.BufferAttribute>(null);
  const { raycaster } = useThree();
  raycaster.params.Points.threshold = 0.9;

  const { positions, sizes, colors, phases, selected } = useMemo(() => {
    const positions = new Float32Array(artists.length * 3);
    const sizes = new Float32Array(artists.length);
    const colors = new Float32Array(artists.length * 3);
    const phases = new Float32Array(artists.length);
    const selected = new Float32Array(artists.length);
    const c = new THREE.Color();
    artists.forEach((a, i) => {
      positions.set(a.position, i * 3);
      sizes[i] = (0.55 + a.popularity * 0.9) * (highlight.has(a.id) ? 1.5 : 1);
      c.copy(genreColor(a.color, highlight.has(a.id)));
      colors.set([c.r, c.g, c.b], i * 3);
      phases[i] = (i * 197) % 7;
    });
    return { positions, sizes, colors, phases, selected };
  }, [artists, highlight]);

  useFrame((state, delta) => {
    if (!material.current) return;
    if (!frozen) material.current.uniforms.uTime!.value += delta;
    material.current.uniforms.uPixelRatio!.value = state.gl.getPixelRatio();
    if (selectedAttr.current) {
      const arr = selectedAttr.current.array as Float32Array;
      let dirty = false;
      artists.forEach((a, i) => {
        const target = a.id === selectedId ? 1 : 0;
        const current = arr[i]!;
        if (Math.abs(current - target) > 0.01) {
          arr[i] = current + (target - current) * 0.15;
          dirty = true;
        }
      });
      if (dirty) selectedAttr.current.needsUpdate = true;
    }
  });

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.index !== undefined && artists[e.index] && onSelect) {
      onSelect(artists[e.index]!);
    }
  };

  return (
    <points
      onClick={onSelect ? handleClick : undefined}
      onPointerMove={
        onHover
          ? (e) => {
              e.stopPropagation();
              onHover(e.index !== undefined ? (artists[e.index] ?? null) : null);
            }
          : undefined
      }
      onPointerOut={onHover ? () => onHover(null) : undefined}
    >
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
        <bufferAttribute attach="attributes-aSize" args={[sizes, 1]} />
        <bufferAttribute attach="attributes-aColor" args={[colors, 3]} />
        <bufferAttribute attach="attributes-aPhase" args={[phases, 1]} />
        <bufferAttribute
          ref={selectedAttr}
          attach="attributes-aSelected"
          args={[selected, 1]}
        />
      </bufferGeometry>
      <shaderMaterial
        ref={material}
        vertexShader={artistVertex}
        fragmentShader={artistFragment}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
        uniforms={{ uTime: { value: 0 }, uPixelRatio: { value: 1 } }}
      />
    </points>
  );
}

/* ---------- constellation lines ---------- */

function ConstellationLines({ data }: { data: GalaxyData }) {
  const geometry = useMemo(() => {
    const byId = new Map(data.artists.map((a) => [a.id, a.position]));
    const verts: number[] = [];
    for (const [from, to] of data.edges) {
      const a = byId.get(from);
      const b = byId.get(to);
      if (a && b) verts.push(...a, ...b);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute(
      "position",
      new THREE.Float32BufferAttribute(new Float32Array(verts), 3),
    );
    return geo;
  }, [data]);

  return (
    <lineSegments geometry={geometry}>
      <lineBasicMaterial
        // Deep teal: present enough to read as structure, quiet
        // enough that the stars stay the brightest thing on screen.
        color="#2b5f55"
        transparent
        opacity={0.1}
        depthWrite={false}
      />
    </lineSegments>
  );
}

/* ---------- genre nebulae ---------- */

const nebulaVertex = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    vec4 mv = modelViewMatrix * vec4(0.0, 0.0, 0.0, 1.0);
    mv.xy += position.xy * vec2(14.0, 9.0);
    gl_Position = projectionMatrix * mv;
  }
`;

const nebulaFragment = /* glsl */ `
  uniform vec3 uColor;
  varying vec2 vUv;
  // cheap fbm-ish noise, 2 octaves
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) {
    vec2 i = floor(p); vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1,0)), f.x),
               mix(hash(i + vec2(0,1)), hash(i + vec2(1,1)), f.x), f.y);
  }
  void main() {
    vec2 uv = vUv - 0.5;
    float d = length(uv * vec2(1.0, 1.4));
    float n = noise(vUv * 5.0) * 0.5 + noise(vUv * 11.0) * 0.25;
    float alpha = smoothstep(0.5, 0.0, d) * (0.4 + n * 0.6);
    gl_FragColor = vec4(uColor, alpha * 0.06);
  }
`;

function GenreNebulae({ data, tier }: { data: GalaxyData; tier: GraphicsTier }) {
  const max = TIER_CONFIG[tier].nebulae;
  const genres = data.genres.slice(0, max);
  if (max === 0) return null;
  return (
    <>
      {genres.map((g) => (
        <mesh key={g.id} position={g.position} frustumCulled={false}>
          <planeGeometry args={[1, 1]} />
          <shaderMaterial
            vertexShader={nebulaVertex}
            fragmentShader={nebulaFragment}
            transparent
            depthWrite={false}
            blending={THREE.AdditiveBlending}
            uniforms={{
              uColor: { value: hueToColor(g.hue) },
            }}
          />
        </mesh>
      ))}
    </>
  );
}

/* ---------- genre labels ---------- */

function GenreLabels({ data }: { data: GalaxyData }) {
  return (
    <>
      {data.genres.map((g) => (
        <Html
          key={g.id}
          position={[g.position[0], g.position[1] + 2.2, g.position[2]]}
          center
          distanceFactor={30}
          style={{ pointerEvents: "none" }}
        >
          <span className="whitespace-nowrap font-mono text-[10px] uppercase tracking-[0.25em] text-white/50">
            {g.name}
          </span>
        </Html>
      ))}
    </>
  );
}

/* ---------- camera ---------- */

function CameraRig({
  focus,
  autoRotate,
}: {
  focus: [number, number, number] | null;
  autoRotate: boolean;
}) {
  const controls = useRef<OrbitControlsImpl>(null);
  const targetVec = useRef(new THREE.Vector3());

  useFrame(({ camera }) => {
    if (!controls.current) return;
    if (focus) {
      targetVec.current.set(...focus);
      controls.current.target.lerp(targetVec.current, 0.06);
      // ease the camera to a comfortable viewing distance from the star
      const desired = targetVec.current
        .clone()
        .sub(camera.position)
        .normalize()
        .multiplyScalar(-9)
        .add(targetVec.current);
      camera.position.lerp(desired, 0.04);
    }
    controls.current.update();
  });

  return (
    <OrbitControls
      ref={controls}
      enableDamping
      dampingFactor={0.06}
      autoRotate={autoRotate}
      autoRotateSpeed={0.4}
      minDistance={5}
      maxDistance={90}
      zoomSpeed={0.7}
    />
  );
}

/* ---------- helpers ---------- */

function mulberry32(seed: number): () => number {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** A genre colour, converted properly rather than approximated.
 *
 * `boost` is applied in OKLCH before conversion, so a highlighted star
 * gets perceptually-even extra lightness and chroma instead of the
 * uneven jump an HSL nudge produces. Colours are set with
 * `setRGB(..., SRGBColorSpace)` so three.js does its own linearisation
 * once — passing already-linear values here would double-correct and
 * wash every star out. */
function genreColor(oklch: string, boost = false): THREE.Color {
  const parsed = parseOklch(oklch);
  const { L, C, h } = parsed ?? { L: 0.76, C: 0.11, h: 172 };
  const { r, g, b } = oklchToSrgb(
    Math.min(0.97, L + (boost ? 0.1 : 0)),
    Math.min(0.37, C + (boost ? 0.04 : 0)),
    h,
  );
  return new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace);
}

function hueToColor(hue: number): THREE.Color {
  const { r, g, b } = oklchToSrgb(0.72, 0.1, hue);
  return new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace);
}

/* ---------- public component ---------- */

export interface GalaxySceneProps {
  data: GalaxyData;
  mode: "demo" | "full";
  selectedId?: string | null;
  highlightNames?: string[];
  onSelect?: (artist: GalaxyArtist) => void;
  className?: string;
}

export default function GalaxyScene({
  data,
  mode,
  selectedId = null,
  highlightNames = [],
  onSelect,
  className,
}: GalaxySceneProps) {
  const { tier } = useGraphicsTier();
  const reduced = useReducedMotion();
  const [hovered, setHovered] = useState<GalaxyArtist | null>(null);

  const highlight = useMemo(() => {
    const lower = new Set(highlightNames.map((n) => n.toLowerCase()));
    return new Set(
      data.artists.filter((a) => lower.has(a.name.toLowerCase())).map((a) => a.id),
    );
  }, [data, highlightNames]);

  const focus = useMemo(() => {
    if (!selectedId) return null;
    return data.artists.find((a) => a.id === selectedId)?.position ?? null;
  }, [data, selectedId]);

  const isDemo = mode === "demo";

  return (
    <div
      className={className}
      role="img"
      aria-label={`An interactive 3D galaxy of ${data.artists.length} artists grouped into ${data.genres.length} genre constellations`}
    >
      <Canvas
        dpr={TIER_CONFIG[tier].dpr}
        camera={{ position: isDemo ? [0, 20, 36] : [0, 15, 32], fov: 52 }}
        gl={{ antialias: false, powerPreference: "high-performance" }}
        frameloop={reduced ? "demand" : "always"}
        style={{ cursor: hovered ? "pointer" : "grab" }}
      >
        <Starfield tier={tier} frozen={reduced} />
        <GenreNebulae data={data} tier={tier} />
        <ConstellationLines data={data} />
        <ArtistStars
          artists={data.artists}
          frozen={reduced}
          selectedId={selectedId}
          highlight={highlight}
          onSelect={isDemo ? undefined : onSelect}
          onHover={isDemo ? undefined : setHovered}
        />
        {!isDemo && <GenreLabels data={data} />}
        <CameraRig
          focus={focus}
          autoRotate={(isDemo || !selectedId) && !reduced}
        />
      </Canvas>
      {hovered && !isDemo && (
        <div className="pointer-events-none absolute left-1/2 top-6 z-10 -translate-x-1/2 rounded-full border border-line bg-panel/90 px-4 py-1.5 text-sm text-ink backdrop-blur">
          {hovered.name}
          <span className="ml-2 font-mono text-xs text-muted">
            {hovered.genres[0]}
          </span>
        </div>
      )}
    </div>
  );
}
