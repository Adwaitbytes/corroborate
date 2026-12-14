// The seat galaxy from preflight-lemon.vercel.app's hero, made deterministic for HyperFrames:
// every value is a function of the time the scene passes in, never of the wall clock.
import * as THREE from "./three.module.js";
import { SEATS } from "./seats.js";

const MAX_ROWS = 256;
export const INNER = 1.15;
export const OUTER = 4.7;
const TWIST = 0.42;
const TAU = Math.PI * 2;

function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    return (s >>> 0) / 4294967296;
  };
}

/** Each subnet is a spoke; each seat a point along it. Earning seats are scattered along their spoke */
function buildSeats() {
  const columns = SEATS.seats;
  const total = columns.reduce((sum, [, miners]) => sum + Math.min(miners, MAX_ROWS), 0);
  const positions = new Float32Array(total * 3);
  const earn = new Float32Array(total);
  const seed = new Float32Array(total);
  let i = 0;
  columns.forEach(([netuid, miners, earning], index) => {
    const rows = Math.min(miners, MAX_ROWS);
    const random = rng(netuid * 7919 + 17);
    const lit = new Set();
    while (lit.size < Math.min(earning, rows)) lit.add(Math.floor(random() * rows));
    const base = (index / columns.length) * TAU;
    for (let r = 0; r < rows; r++) {
      const radius = INNER + (OUTER - INNER) * ((r + random() * 0.6) / MAX_ROWS);
      const angle = base + radius * TWIST + (random() - 0.5) * 0.018;
      const lift = (random() - 0.5) * 0.09 * (1.2 - radius / OUTER);
      positions[i * 3] = Math.cos(angle) * radius;
      positions[i * 3 + 1] = lift;
      positions[i * 3 + 2] = Math.sin(angle) * radius;
      earn[i] = lit.has(r) ? 1 : 0;
      seed[i] = random();
      i++;
    }
  });
  return { positions, earn, seed, count: total };
}

const VERTEX = /* glsl */ `
uniform float uTime;
uniform float uSweep;
uniform float uPixelRatio;
uniform float uSize;
uniform float uReveal;
uniform float uCollapse;
uniform float uTarget;
uniform float uTargetGlow;
attribute float aEarn;
attribute float aSeed;
attribute float aIndex;
varying float vEarn;
varying float vGlow;
varying float vTarget;
void main() {
  vec3 p = position;
  float ang = atan(p.z, p.x);
  // Collapse spirals every seat into the centre for the end card
  float c = clamp(uCollapse, 0.0, 1.0);
  float swirl = c * c * 2.4;
  float r = length(p.xz) * (1.0 - c);
  p = vec3(cos(ang + swirl) * r, p.y * (1.0 - c), sin(ang + swirl) * r);
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  float behind = mod(uSweep - ang + 12.566370, 6.283185);
  float trail = exp(-behind * 2.6);
  float pulse = 0.65 + 0.35 * sin(uTime * 1.3 + aSeed * 6.283185);
  // A dark seat gains its reason as the closing sweep passes it
  float phase = fract((ang + 3.14159265) / 6.283185 + aSeed * 0.06);
  float revealed = smoothstep(phase - 0.04, phase, uReveal);
  float earnNow = max(aEarn, revealed);
  float target = 1.0 - step(0.5, abs(aIndex - uTarget));
  vEarn = earnNow;
  vTarget = target * uTargetGlow;
  vGlow = earnNow * pulse + trail * (0.55 + earnNow * 0.9);
  float size = uSize * mix(1.0, 2.5, earnNow) * (1.0 + trail * 0.9) * (1.0 + vTarget * 5.0);
  gl_PointSize = size * uPixelRatio * (9.0 / -mv.z);
  gl_Position = projectionMatrix * mv;
}`;

const FRAGMENT = /* glsl */ `
uniform float uFade;
varying float vEarn;
varying float vGlow;
varying float vTarget;
void main() {
  float d = length(gl_PointCoord - 0.5);
  float soft = pow(smoothstep(0.5, 0.0, d), 2.0);
  vec3 dust = vec3(0.56, 0.61, 0.78);
  vec3 earn = vec3(0.45, 0.56, 1.0);
  vec3 hot = vec3(0.86, 0.91, 1.0);
  vec3 zero = vec3(1.0, 0.54, 0.3);
  vec3 col = mix(dust, earn, vEarn);
  col = mix(col, hot, clamp(vGlow - 0.9, 0.0, 1.0) * 0.7);
  col = mix(col, zero, vTarget);
  float alpha = uFade * soft * mix(0.07 + 0.55 * clamp(vGlow, 0.0, 1.0), 0.5 + 0.5 * clamp(vGlow, 0.0, 1.4), vEarn);
  alpha = max(alpha, soft * vTarget);
  if (alpha < 0.008) discard;
  gl_FragColor = vec4(col * alpha, alpha);
}`;

const BEAM_VERTEX = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

const BEAM_FRAGMENT = /* glsl */ `
uniform float uSweep;
uniform float uFade;
varying vec2 vUv;
void main() {
  vec2 p = vUv * 2.0 - 1.0;
  float r = length(p);
  if (r > 1.0 || r < 0.22) discard;
  float ang = atan(p.y, p.x);
  float behind = mod(uSweep - ang + 12.566370, 6.283185);
  float wedge = exp(-behind * 5.0) * smoothstep(1.0, 0.55, r);
  float edge = exp(-behind * 60.0) * 0.35;
  float a = uFade * (wedge * 0.16 + edge * 0.35) * smoothstep(0.22, 0.4, r);
  gl_FragColor = vec4(vec3(0.45, 0.58, 1.0) * a, a);
}`;

const ADDITIVE = {
  blending: THREE.CustomBlending,
  blendEquation: THREE.AddEquation,
  blendSrc: THREE.OneFactor,
  blendDst: THREE.OneFactor,
  blendSrcAlpha: THREE.OneFactor,
  blendDstAlpha: THREE.OneFactor,
};

/**
 * Builds the galaxy on `canvas`. The caller owns the camera path: set `camera` and `disc`, set the
 * uniforms for the frame, then call `render()`. `seatIndexNear(x, z)` finds a dark seat to dive into.
 */
export function createGalaxy(canvas, { width = 1920, height = 1080, size = 3.6 } = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(1);
  renderer.setSize(width, height, false);
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, width / height, 0.01, 100);
  const disc = new THREE.Group();
  scene.add(disc);

  const data = buildSeats();
  const index = new Float32Array(data.count);
  for (let i = 0; i < data.count; i++) index[i] = i;
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(data.positions, 3));
  geometry.setAttribute("aEarn", new THREE.BufferAttribute(data.earn, 1));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(data.seed, 1));
  geometry.setAttribute("aIndex", new THREE.BufferAttribute(index, 1));
  const uniforms = {
    uTime: { value: 0 },
    uSweep: { value: 0 },
    uPixelRatio: { value: 1 },
    uSize: { value: size },
    uFade: { value: 1 },
    uReveal: { value: 0 },
    uCollapse: { value: 0 },
    uTarget: { value: -10 },
    uTargetGlow: { value: 0 },
  };
  const material = new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: FRAGMENT, uniforms, transparent: true, depthWrite: false, ...ADDITIVE });
  disc.add(new THREE.Points(geometry, material));

  const beamGeometry = new THREE.PlaneGeometry(OUTER * 2.2, OUTER * 2.2);
  beamGeometry.rotateX(-Math.PI / 2);
  const beam = new THREE.Mesh(
    beamGeometry,
    new THREE.ShaderMaterial({ vertexShader: BEAM_VERTEX, fragmentShader: BEAM_FRAGMENT, uniforms: { uSweep: uniforms.uSweep, uFade: uniforms.uFade }, transparent: true, depthWrite: false, ...ADDITIVE }),
  );
  beam.scale.z = -1;
  disc.add(beam);

  const ringMaterial = new THREE.LineBasicMaterial({ color: 0x7c93ff, transparent: true, opacity: 0.1 });
  for (const radius of [INNER - 0.1, 2.3, 3.5, OUTER + 0.15]) {
    const points = Array.from({ length: 160 }, (_, k) => new THREE.Vector3(Math.cos((k / 160) * TAU) * radius, 0, Math.sin((k / 160) * TAU) * radius));
    disc.add(new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(points), ringMaterial));
  }

  /** The dark seat closest to (x, z) in the disc's own plane, with its local position */
  function seatIndexNear(x, z) {
    let best = -1;
    let bestD = Infinity;
    for (let i = 0; i < data.count; i++) {
      if (data.earn[i] > 0.5) continue;
      const dx = data.positions[i * 3] - x;
      const dz = data.positions[i * 3 + 2] - z;
      const d = dx * dx + dz * dz;
      if (d < bestD) {
        bestD = d;
        best = i;
      }
    }
    return best;
  }

  function seatLocal(i) {
    return new THREE.Vector3(data.positions[i * 3], data.positions[i * 3 + 1], data.positions[i * 3 + 2]);
  }

  /** Sets the clock-driven uniforms: the slow turn and the radar sweep, as the site runs them */
  function setTime(t) {
    uniforms.uTime.value = t;
    uniforms.uSweep.value = (t * 0.9) % TAU;
  }

  return {
    THREE,
    renderer,
    scene,
    camera,
    disc,
    uniforms,
    ringMaterial,
    count: data.count,
    seatIndexNear,
    seatLocal,
    setTime,
    render: () => renderer.render(scene, camera),
  };
}
