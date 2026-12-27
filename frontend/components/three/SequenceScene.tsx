"use client";

import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { TIER_CONFIG, useGraphicsTier } from "@/hooks/useGraphicsTier";
import { oklchToSrgb, parseOklch } from "@/lib/color";
import type { GalaxyData, GraphicsTier } from "@/lib/types";

/**
 * The scroll-driven product film, in one draw call.
 *
 * Every stage of the sequence — stars streaming in from the dark, the
 * genre constellations separating into an exploded view, the camera
 * diving into a single star, everything snapping home — is a `mix()` in
 * the vertex shader between precomputed attribute positions. Nothing
 * per-star is recomputed on the CPU and nothing re-renders React while
 * scrolling; the only thing crossing the boundary each frame is three
 * floats read from a ref.
 *
 * That is not premature optimisation. Animating ~800 stars by writing a
 * Float32Array each frame costs several milliseconds on an M1 Air and
 * the frame budget is 16.7. The scene has to hold frame rate while the
 * page is also scrolling and GSAP is driving a pinned layout, so the
 * per-frame CPU cost has to be close to zero.
 */

type Progress = { value: number };

const vertexShader = /* glsl */ `
  uniform float uTime;
  uniform float uAssemble;   // 0 = far away in the dark, 1 = home
  uniform float uExplode;    // 0 = home, 1 = constellations separated
  uniform float uPixelRatio;
  uniform float uFocus;      // 0 = whole galaxy, 1 = one star
  uniform vec3  uFocusPoint;

  attribute vec3  aOrigin;
  attribute vec3  aExploded;
  attribute vec3  aColor;
  attribute float aSize;
  attribute float aPhase;
  attribute float aDelay;
  attribute float aIsFocus;

  varying vec3  vColor;
  varying float vAlpha;

  void main() {
    // Staggered assembly: each star has its own delay so the galaxy
    // gathers rather than snapping into place all at once.
    float a = clamp((uAssemble - aDelay) / max(1.0 - aDelay, 0.001), 0.0, 1.0);
    a = a * a * (3.0 - 2.0 * a);                 // smoothstep, cheap

    vec3 p = mix(aOrigin, position, a);
    p = mix(p, aExploded, uExplode);

    // During the dive, everything that is not the focus star drifts away
    // and dims, so the subject is isolated by motion rather than by a
    // depth-of-field pass we cannot afford.
    float away = (1.0 - aIsFocus) * uFocus;
    p += normalize(p - uFocusPoint + vec3(0.001)) * away * 18.0;

    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;

    float twinkle = 0.78 + 0.22 * sin(uTime * 1.3 + aPhase * 6.2831);
    gl_PointSize = aSize * uPixelRatio * twinkle * (420.0 / -mv.z);
    gl_PointSize *= 1.0 + aIsFocus * uFocus * 2.6;
    gl_PointSize = min(gl_PointSize, 46.0 * uPixelRatio);

    vColor = aColor;
    vAlpha = mix(0.42, 1.0, a) * mix(1.0, 0.06 + aIsFocus * 0.94, uFocus);
  }
`;

const fragmentShader = /* glsl */ `
  varying vec3  vColor;
  varying float vAlpha;

  void main() {
    // Glow in-shader: a soft core plus a wide falloff, so one additive
    // Points pass looks like a bloom pass that would cost a full
    // render target we do not have the budget for.
    vec2 uv = gl_PointCoord - 0.5;
    float d = length(uv);
    float core = smoothstep(0.5, 0.06, d);
    float halo = smoothstep(0.5, 0.0, d);
    float alpha = (core * 0.85 + halo * halo * 0.4) * vAlpha;
    if (alpha < 0.004) discard;
    gl_FragColor = vec4(vColor * (0.65 + core * 0.9), alpha);
  }
`;

function hash(n: number): number {
  const x = Math.sin(n * 127.1) * 43758.5453;
  return x - Math.floor(x);
}

function Stars({
  data,
  tier,
  progress,
  focusName,
}: {
  data: GalaxyData;
  tier: GraphicsTier;
  progress: React.RefObject<Progress>;
  focusName: React.RefObject<string | null>;
}) {
  const material = useRef<THREE.ShaderMaterial>(null);
  const cap = { low: 220, medium: 420, high: 800 }[tier];

  const geo = useMemo(() => {
    const artists = data.artists.slice(0, cap);
    const n = artists.length;
    const position = new Float32Array(n * 3);
    const aOrigin = new Float32Array(n * 3);
    const aExploded = new Float32Array(n * 3);
    const aColor = new Float32Array(n * 3);
    const aSize = new Float32Array(n);
    const aPhase = new Float32Array(n);
    const aDelay = new Float32Array(n);
    const aIsFocus = new Float32Array(n);

    // Genre centroids, so the exploded view separates by constellation
    // rather than scattering every star independently. An exploded
    // engineering drawing separates *assemblies*; that is the whole
    // readability of the device.
    const centroid = new Map<string, THREE.Vector3>();
    for (const g of data.genres) {
      centroid.set(g.name, new THREE.Vector3(...g.position));
    }

    artists.forEach((a, i) => {
      const home = new THREE.Vector3(...a.position);
      home.toArray(position, i * 3);

      const c = centroid.get(a.genres[0] ?? "") ?? new THREE.Vector3();
      const dir = c.clone().normalize();
      home
        .clone()
        .add(dir.multiplyScalar(26))
        .add(new THREE.Vector3(0, (hash(i) - 0.5) * 10, 0))
        .toArray(aExploded, i * 3);

      // Stars begin far out along their own bearing, so the assembly
      // reads as the galaxy pulling itself together from the dark.
      const out = home.clone().normalize().multiplyScalar(52 + hash(i) * 46);
      out.y += (hash(i + 7) - 0.5) * 34;
      out.toArray(aOrigin, i * 3);

      const parsed = parseOklch(a.color) ?? { L: 0.82, C: 0.12, h: 172 };
      const { r, g, b } = oklchToSrgb(parsed.L, parsed.C, parsed.h);
      aColor.set([r, g, b], i * 3);

      aSize[i] = 0.5 + a.popularity * 1.05;
      aPhase[i] = hash(i + 3);
      aDelay[i] = hash(i + 11) * 0.55;
      aIsFocus[i] = 0;
    });

    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(position, 3));
    g.setAttribute("aOrigin", new THREE.BufferAttribute(aOrigin, 3));
    g.setAttribute("aExploded", new THREE.BufferAttribute(aExploded, 3));
    g.setAttribute("aColor", new THREE.BufferAttribute(aColor, 3));
    g.setAttribute("aSize", new THREE.BufferAttribute(aSize, 1));
    g.setAttribute("aPhase", new THREE.BufferAttribute(aPhase, 1));
    g.setAttribute("aDelay", new THREE.BufferAttribute(aDelay, 1));
    g.setAttribute("aIsFocus", new THREE.BufferAttribute(aIsFocus, 1));
    return { geometry: g, artists };
  }, [data, cap]);

  // Pick the brightest star as the "driver" the camera dives into, and
  // publish its name so the DOM annotation can label the real artist.
  const focusIndex = useMemo(() => {
    let best = 0;
    geo.artists.forEach((a, i) => {
      if (a.popularity > (geo.artists[best]?.popularity ?? 0)) best = i;
    });
    return best;
  }, [geo]);

  useEffect(() => {
    const attr = geo.geometry.getAttribute("aIsFocus") as THREE.BufferAttribute;
    (attr.array as Float32Array).fill(0);
    (attr.array as Float32Array)[focusIndex] = 1;
    attr.needsUpdate = true;
    focusName.current = geo.artists[focusIndex]?.name ?? null;
  }, [geo, focusIndex, focusName]);

  const focusPoint = useMemo(
    () => new THREE.Vector3(...(geo.artists[focusIndex]?.position ?? [0, 0, 0])),
    [geo, focusIndex],
  );

  const { camera } = useThree();
  const target = useRef(new THREE.Vector3());

  useFrame((state, delta) => {
    const m = material.current;
    if (!m) return;
    const p = progress.current?.value ?? 0;

    m.uniforms.uTime!.value += delta;
    m.uniforms.uPixelRatio!.value = state.gl.getPixelRatio();

    // Phase envelopes. Each is a clamped ramp over its own slice of the
    // scroll, which keeps every stage independently tunable without the
    // ranges interfering with one another.
    const ramp = (a: number, b: number) =>
      Math.min(1, Math.max(0, (p - a) / (b - a)));

    const assemble = 0.1 + 0.9 * ramp(0.0, 0.26);
    const explode = ramp(0.4, 0.56) * (1 - ramp(0.88, 0.98));
    const focus = ramp(0.66, 0.78) * (1 - ramp(0.84, 0.92));

    m.uniforms.uAssemble!.value = assemble;
    m.uniforms.uExplode!.value = explode;
    m.uniforms.uFocus!.value = focus;
    (m.uniforms.uFocusPoint!.value as THREE.Vector3).copy(focusPoint);

    // Camera: a slow orbit that widens for the exploded view and dives
    // for the driver shot. Damped toward the target rather than set, so
    // a fast scroll flick glides instead of snapping.
    const orbit = p * Math.PI * 1.15;
    const wide = 1 + explode * 0.55;
    const dive = focus;

    const radius = (34 - assemble * 4) * wide * (1 - dive * 0.82);
    const height = (14 - assemble * 5) * wide * (1 - dive * 0.9);

    target.current.set(
      Math.sin(orbit) * radius + focusPoint.x * dive,
      height + focusPoint.y * dive,
      Math.cos(orbit) * radius + focusPoint.z * dive * 1.2,
    );
    camera.position.lerp(target.current, Math.min(1, delta * 3.2));
    camera.lookAt(
      focusPoint.x * dive,
      focusPoint.y * dive,
      focusPoint.z * dive,
    );
  });

  return (
    <points geometry={geo.geometry} frustumCulled={false}>
      <shaderMaterial
        ref={material}
        vertexShader={vertexShader}
        fragmentShader={fragmentShader}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
        uniforms={{
          uTime: { value: 0 },
          uAssemble: { value: 0 },
          uExplode: { value: 0 },
          uFocus: { value: 0 },
          uPixelRatio: { value: 1 },
          uFocusPoint: { value: new THREE.Vector3() },
        }}
      />
    </points>
  );
}

/** A soft round point sprite, generated once rather than shipped. */
function useDotTexture() {
  return useMemo(() => {
    const size = 32;
    const c = document.createElement("canvas");
    c.width = c.height = size;
    const ctx = c.getContext("2d")!;
    const g = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
    g.addColorStop(0, "rgba(255,255,255,1)");
    g.addColorStop(0.4, "rgba(255,255,255,0.5)");
    g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }, []);
}

/** Background field: static, cheap, gives the void some depth. */
function Dust({ tier }: { tier: GraphicsTier }) {
  const dot = useDotTexture();
  const geometry = useMemo(() => {
    const n = TIER_CONFIG[tier].bgStars;
    const pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const r = 140 + hash(i) * 260;
      const theta = hash(i + 1) * Math.PI * 2;
      const phi = Math.acos(2 * hash(i + 2) - 1);
      pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.cos(phi) * 0.5;
      pos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return g;
  }, [tier]);

  return (
    <points geometry={geometry} frustumCulled={false}>
      <pointsMaterial
        size={1.3}
        sizeAttenuation
        map={dot}
        alphaMap={dot}
        color="#7f9092"
        transparent
        opacity={0.42}
        depthWrite={false}
      />
    </points>
  );
}

export default function SequenceScene({
  data,
  progress,
  focusName,
}: {
  data: GalaxyData;
  progress: React.RefObject<Progress>;
  focusName: React.RefObject<string | null>;
}) {
  const { tier } = useGraphicsTier();
  const reduced =
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  return (
    <Canvas
      dpr={TIER_CONFIG[tier].dpr}
      gl={{ antialias: tier !== "low", powerPreference: "high-performance" }}
      camera={{ position: [0, 14, 34], fov: 48, near: 0.1, far: 600 }}
      // `demand` would stall the sequence; the scene is driven by scroll,
      // not by React, so it needs a live loop while visible. The parent
      // unmounts it when the pinned section leaves the viewport.
      frameloop={reduced ? "demand" : "always"}
    >
      <Dust tier={tier} />
      <Stars
        data={data}
        tier={tier}
        progress={progress}
        focusName={focusName}
      />
    </Canvas>
  );
}
