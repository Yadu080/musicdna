"use client";

import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { TIER_CONFIG, useGraphicsTier } from "@/hooks/useGraphicsTier";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import type { GraphicsTier } from "@/lib/types";

// Nebula gradient, sampled from the Jade Laboratory ramp so the WebGL
// scene and the DOM agree. Three stops: a dim teal core, jade through the
// body, pale mint at the bright tips. Values are the sRGB renderings of
// oklch(0.36 0.07 178) / (0.69 0.12 172) / (0.92 0.06 168) — the first is
// gamut-clipped by a hair, which is fine for a particle at 40% alpha but
// would not be for a UI surface.
const CORE = new THREE.Color("#07463b");
const JADE = new THREE.Color("#32b393");
const TIP = new THREE.Color("#bff2dd");

const COUNTS: Record<GraphicsTier, number> = {
  low: 2500,
  medium: 6000,
  high: 12000,
};

const vertexShader = /* glsl */ `
  uniform float uTime;
  uniform float uPixelRatio;
  attribute float aScale;
  attribute float aPhase;
  attribute float aRadius;
  attribute float aMix;
  varying float vMix;
  varying float vTwinkle;

  void main() {
    vMix = aMix;
    float angle = atan(position.z, position.x);
    // slow differential rotation: inner particles orbit faster
    angle += uTime * (0.35 / (0.4 + aRadius * 0.12));
    vec3 p = vec3(cos(angle) * aRadius, position.y, sin(angle) * aRadius);
    p.y += sin(uTime * 0.5 + aPhase) * 0.18;

    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = aScale * uPixelRatio * (28.0 / -mv.z);
    vTwinkle = 0.75 + 0.25 * sin(uTime * 2.0 + aPhase * 7.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform vec3 uCore;
  uniform vec3 uJade;
  uniform vec3 uTip;
  varying float vMix;
  varying float vTwinkle;

  void main() {
    vec2 uv = gl_PointCoord - 0.5;
    float d = length(uv);
    float alpha = smoothstep(0.5, 0.0, d);
    alpha *= alpha * vTwinkle;
    vec3 color = mix(uCore, uJade, smoothstep(0.0, 0.55, vMix));
    color = mix(color, uTip, smoothstep(0.55, 1.0, vMix));
    gl_FragColor = vec4(color, alpha * 0.85);
  }
`;

function NebulaPoints({ tier, frozen }: { tier: GraphicsTier; frozen: boolean }) {
  const material = useRef<THREE.ShaderMaterial>(null);
  const group = useRef<THREE.Group>(null);
  const count = COUNTS[tier];

  const { positions, scales, phases, radii, mixes } = useMemo(() => {
    const rng = mulberry32(42);
    const positions = new Float32Array(count * 3);
    const scales = new Float32Array(count);
    const phases = new Float32Array(count);
    const radii = new Float32Array(count);
    const mixes = new Float32Array(count);
    const ARMS = 3;
    for (let i = 0; i < count; i++) {
      const arm = i % ARMS;
      const t = Math.pow(rng(), 0.65); // denser toward center
      const radius = 1.2 + t * 11;
      const armAngle = (arm / ARMS) * Math.PI * 2 + t * 2.6;
      const spread = (rng() - 0.5) * (0.5 + t * 1.6);
      const angle = armAngle + spread * 0.5;
      positions[i * 3] = Math.cos(angle) * radius;
      positions[i * 3 + 1] = (rng() - 0.5) * (0.4 + t * 1.4);
      positions[i * 3 + 2] = Math.sin(angle) * radius;
      radii[i] = radius + (rng() - 0.5) * 0.4;
      scales[i] = 0.6 + rng() * (rng() > 0.96 ? 4.5 : 1.6);
      phases[i] = rng() * Math.PI * 2;
      mixes[i] = Math.min(1, t + (rng() - 0.5) * 0.3);
    }
    return { positions, scales, phases, radii, mixes };
  }, [count]);

  useFrame((state, delta) => {
    if (material.current && !frozen) {
      material.current.uniforms.uTime!.value += delta;
    }
    if (group.current) {
      // mouse parallax — gentle, eased
      const targetX = state.pointer.y * 0.12 + 0.42;
      const targetY = -state.pointer.x * 0.18;
      group.current.rotation.x += (targetX - group.current.rotation.x) * 0.03;
      group.current.rotation.z += (targetY - group.current.rotation.z) * 0.03;
    }
  });

  return (
    <group ref={group} rotation={[0.42, 0, 0]} position={[0, 0.6, 0]}>
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[positions, 3]} />
          <bufferAttribute attach="attributes-aScale" args={[scales, 1]} />
          <bufferAttribute attach="attributes-aPhase" args={[phases, 1]} />
          <bufferAttribute attach="attributes-aRadius" args={[radii, 1]} />
          <bufferAttribute attach="attributes-aMix" args={[mixes, 1]} />
        </bufferGeometry>
        <shaderMaterial
          ref={material}
          vertexShader={vertexShader}
          fragmentShader={fragmentShader}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
          uniforms={{
            uTime: { value: 0 },
            uPixelRatio: { value: 1 },
            uCore: { value: CORE },
            uJade: { value: JADE },
            uTip: { value: TIP },
          }}
        />
      </points>
    </group>
  );
}

function PixelRatioSync() {
  const { gl, scene } = useThree();
  useFrame(() => {
    scene.traverse((obj) => {
      if (obj instanceof THREE.Points) {
        const mat = obj.material as THREE.ShaderMaterial;
        if (mat.uniforms?.uPixelRatio) {
          mat.uniforms.uPixelRatio.value = gl.getPixelRatio();
        }
      }
    });
  });
  return null;
}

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

export default function HeroNebula() {
  const { tier } = useGraphicsTier();
  const reduced = useReducedMotion();

  return (
    <div
      aria-hidden
      className="absolute inset-0"
      role="img"
      aria-label="A slowly rotating spiral nebula of jade and mint particles"
    >
      <Canvas
        dpr={TIER_CONFIG[tier].dpr}
        camera={{ position: [0, 2.2, 13], fov: 55 }}
        gl={{ antialias: false, powerPreference: "high-performance" }}
        frameloop={reduced ? "demand" : "always"}
      >
        <NebulaPoints tier={tier} frozen={reduced} />
        <PixelRatioSync />
      </Canvas>
      {/* bottom fade into the page */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-48 bg-gradient-to-b from-transparent to-field" />
    </div>
  );
}
