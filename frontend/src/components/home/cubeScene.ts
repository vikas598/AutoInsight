// cubeScene — the hero's 3D conveyor. Loose cubes (raw records) drift in from
// the left, linked by blue lines while they gather into blocks (answers), which
// then spin as they move right. Decorative only: it reads no data and calls no API.
//
// World units are CSS pixels on the z = 0 plane, origin at the top-left of the
// canvas with y pointing down the page, so it lines up with the HTML around it.

import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

export interface SceneFocus {
  /** Centre of the block under the pointer, in canvas pixels. */
  x: number;
  y: number;
  size: number;
  /** Which of the four shapes it is. */
  shape: number;
  visible: boolean;
}

export interface CubeScene {
  /** Pointer position in canvas pixels, or null when it has left. */
  setPointer(point: { x: number; y: number } | null): void;
  /** Re-reads the canvas size and where the band should sit. */
  resize(): void;
  dispose(): void;
}

interface Options {
  canvas: HTMLCanvasElement;
  /** Element whose box the assembled blocks travel through. */
  stage: HTMLElement;
  reducedMotion: boolean;
  onFocus: (focus: SceneFocus) => void;
}

const N = 6;                         // small cubes along each side of a block
const PER_BLOCK = N * N * 3;         // a slab: 6 × 6 × 3
const BLOCKS = 7;
const SPEED = 62;                    // px per second
const SPIN = 0.9;                    // radians per second
const TILT = 0.38;                   // leans blocks so their tops show
const ACCENT = 0x2563eb;

/** Where a cube sits once assembled, in cube units from the block centre
 *  (y down), or null if the shape doesn't use it. The four shapes follow the
 *  order of the hero's capability tags: table, rising trend, segments, check. */
function place(shape: number, col: number, row: number): [number, number] | null {
  const x = col - (N - 1) / 2;
  const y = row - (N - 1) / 2;
  if (shape === 0) return [x, y + (Math.floor(row / 2) - 1) * 0.45];
  if (shape === 1) return N - row <= [2, 3, 3, 4, 5, 6][col] ? [x + (col - 2.5) * 0.12, y] : null;
  if (shape === 2) return [x + Math.sign(x) * 0.45, y + Math.sign(y) * 0.45];
  const top = [2, 3, 4, 3, 2, 1][col];
  return row === top || row === top + 1 ? [x, y] : null;
}

/** Repeatable pseudo-random number in [0, 1). */
const hash = (n: number) => {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
};
const smooth = (a: number, b: number, v: number) => {
  const t = Math.min(1, Math.max(0, (v - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export function createCubeScene({ canvas, stage, reducedMotion, onFocus }: Options): CubeScene {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(20, 1, 10, 20000);

  scene.add(new THREE.HemisphereLight(0xffffff, 0xa8957c, 2.1));
  const sun = new THREE.DirectionalLight(0xfff3e4, 1.7);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.bias = -0.0008;
  scene.add(sun, sun.target);

  const geometry = new RoundedBoxGeometry(1, 1, 1, 2, 0.08);
  const material = new THREE.MeshStandardMaterial({ color: 0xefebe6, roughness: 0.85 });
  const mesh = new THREE.InstancedMesh(geometry, material, BLOCKS * PER_BLOCK);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  scene.add(mesh);

  // Blue links joining the cubes that are gathering into the same shape
  const linkPositions = new Float32Array(BLOCKS * PER_BLOCK * 6);
  const linkGeometry = new THREE.BufferGeometry();
  linkGeometry.setAttribute("position", new THREE.BufferAttribute(linkPositions, 3).setUsage(THREE.DynamicDrawUsage));
  const linkMaterial = new THREE.LineBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.7 });
  const links = new THREE.LineSegments(linkGeometry, linkMaterial);
  links.frustumCulled = false;
  scene.add(links);

  let width = 1;
  let height = 1;
  let bandY = 0;
  let bandHeight = 0;
  let cube = 14;                     // side of one small cube
  let spacing = 400;                 // distance between block centres
  let pointer: { x: number; y: number } | null = null;
  /** Fully assembled blocks in the current frame. */
  let complete: { x: number; shape: number }[] = [];
  let onScreen = true;
  let frame = 0;
  let time = 9;                      // start part-way, so the first frame is full
  let last = performance.now();

  const dummy = new THREE.Object3D();

  /** Joins every point with the shortest set of lines (a minimum spanning
   *  tree), so no cube of a gathering shape is left unconnected. */
  function link(points: THREE.Vector3[], used: number) {
    const nearest = points.map((p) => p.distanceToSquared(points[0]));
    const from = points.map(() => 0);
    const joined = points.map((_, k) => k === 0);
    for (let step = 1; step < points.length; step++) {
      let next = -1;
      for (let k = 1; k < points.length; k++) {
        if (!joined[k] && (next < 0 || nearest[k] < nearest[next])) next = k;
      }
      joined[next] = true;
      points[from[next]].toArray(linkPositions, used * 6);
      points[next].toArray(linkPositions, used * 6 + 3);
      used++;
      for (let k = 1; k < points.length; k++) {
        const d = points[k].distanceToSquared(points[next]);
        if (!joined[k] && d < nearest[k]) { nearest[k] = d; from[k] = next; }
      }
    }
    return used;
  }

  /** Reports the assembled block under the pointer, if any. */
  function reportFocus() {
    const size = cube * N;
    const reach = size * 0.7;
    const hit = pointer && Math.abs(pointer.y - bandY) < reach
      ? complete.find((block) => Math.abs(block.x - pointer!.x) < reach)
      : undefined;
    onFocus({ x: hit?.x ?? 0, y: bandY, size, shape: hit?.shape ?? 0, visible: !!hit });
  }

  function draw() {
    const track = spacing * BLOCKS;
    const gatherStart = width * 0.06; // blocks left of here are fully loose
    const gatherEnd = width * 0.38;   // and right of here fully assembled
    const block = cube * N;
    complete = [];
    let i = 0;
    let used = 0;

    for (let b = 0; b < BLOCKS; b++) {
      const travelled = b * spacing + time * SPEED;
      const cx = (travelled % track) - spacing * 1.5 + width * 0.08;
      const lap = Math.floor(travelled / track);
      const turn = time * SPIN + b * 1.7;
      const cos = Math.cos(turn);
      const sin = Math.sin(turn);
      const tiltCos = Math.cos(TILT);
      const tiltSin = Math.sin(TILT);
      // The whole block gathers together, so its cubes arrive as one shape
      const gathering = 1 - smooth(gatherStart, gatherEnd, cx);
      const members: THREE.Vector3[] = [];

      // Counts answers in the order they reach the middle
      const answer = lap * BLOCKS + (BLOCKS - 1 - b);

      if (cx >= gatherEnd) complete.push({ x: cx, shape: answer % 4 });

      for (let n = 0; n < PER_BLOCK; n++, i++) {
        const col = n % N;
        const row = Math.floor(n / N) % N;
        const slot = place(answer % 4, col, row);
        const [gx, gy] = slot ?? [col - (N - 1) / 2, row - (N - 1) / 2];
        const gz = Math.floor(n / (N * N)) - 1;
        const lx = gx * cube;
        const ly = -gy * cube;
        const lz = gz * cube;
        // Spin about the vertical axis, then tilt towards the viewer
        const turnedZ = -lx * sin + lz * cos;
        let x = cx + lx * cos + lz * sin;
        let y = bandY - (ly * tiltCos - turnedZ * tiltSin);
        let z = ly * tiltSin + turnedZ * tiltCos;

        const seed = b * PER_BLOCK + n;
        // Cubes settle one after another rather than all at once
        const scatter = smooth(0, 1, gathering * (1.6 + hash(seed + 0.9)) - hash(seed + 0.9));
        let rx = TILT;
        let ry = turn;
        let rz = 0;
        // A cube the shape doesn't use exists only while loose
        let size = cube * 0.92 * (slot ? 1 : smooth(0, 0.5, scatter));

        if (scatter > 0) {
          x += (hash(seed) - 0.5) * spacing * 1.1 * scatter;
          // The shape's own cubes stay near the band, clear of the headline;
          // on wide screens the spare ones drift over the full height
          const spread = slot || width < 1024
            ? bandY + (hash(seed + 0.3) - 0.5) * bandHeight * 1.5
            : (hash(seed + 0.3) * 1.16 - 0.08) * height;
          y += (spread - y) * scatter;
          z += (hash(seed + 0.6) - 0.5) * 300 * scatter;
          rx += (hash(seed + 0.1) * 6 + time * 0.8) * scatter;
          ry += hash(seed + 0.2) * 6 * scatter;
          rz = hash(seed + 0.4) * 6 * scatter;
          // Only a few spare cubes stay visible, so the swarm reads as sparse
          if (!slot && hash(seed + 0.7) > 0.3) size *= 1 - smooth(0.45, 0.95, scatter);
          if (slot && scatter > 0.02) members.push(new THREE.Vector3(x, -y, z));
        }

        dummy.position.set(x, -y, z);
        dummy.rotation.set(rx, ry, rz);
        dummy.scale.setScalar(Math.max(size, 0.001));
        dummy.updateMatrix();
        mesh.setMatrixAt(i, dummy.matrix);
      }
      if (members.length > 1) used = link(members, used);
    }
    mesh.instanceMatrix.needsUpdate = true;

    linkGeometry.setDrawRange(0, used * 2);
    linkGeometry.attributes.position.needsUpdate = true;

    renderer.render(scene, camera);
    reportFocus();
  }

  const running = () => !reducedMotion && onScreen && !document.hidden;

  function tick(now: number) {
    frame = 0;
    time += Math.min(now - last, 50) / 1000;
    last = now;
    draw();
    schedule();
  }
  function schedule() {
    if (!frame && running()) frame = requestAnimationFrame(tick);
  }
  function restart() {
    cancelAnimationFrame(frame);
    frame = 0;
    last = performance.now();
    schedule();
  }

  function resize() {
    const box = canvas.getBoundingClientRect();
    const band = stage.getBoundingClientRect();
    width = Math.max(box.width, 1);
    height = Math.max(box.height, 1);
    bandY = band.top - box.top + band.height / 2;
    cube = Math.max(5, Math.min(band.height * 0.06, Math.max(width * 0.011, 7)));
    bandHeight = band.height;
    spacing = Math.max(cube * N * 1.9, width * 0.23);

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height, false);

    // Distance at which one world unit on z = 0 is one CSS pixel
    const distance = height / 2 / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    camera.aspect = width / height;
    camera.position.set(width / 2, -height / 2, distance);
    camera.lookAt(width / 2, -height / 2, 0);
    camera.updateProjectionMatrix();

    const reach = Math.max(width, height);
    sun.target.position.set(width / 2, -height / 2, 0);
    sun.position.set(width / 2 - reach * 0.5, -height / 2 + reach * 0.6, reach * 0.8);
    const s = sun.shadow.camera;
    s.left = s.bottom = -reach * 0.75;
    s.right = s.top = reach * 0.75;
    s.near = 1;
    s.far = reach * 3;
    s.updateProjectionMatrix();

    draw();
  }

  const observer = new IntersectionObserver(([entry]) => {
    onScreen = entry.isIntersecting;
    restart();
  });
  observer.observe(canvas);
  const sizes = new ResizeObserver(resize);
  sizes.observe(canvas);
  sizes.observe(stage);
  document.addEventListener("visibilitychange", restart);

  resize();
  schedule();

  return {
    resize,
    setPointer(point) {
      pointer = point;
      reportFocus();
    },
    dispose() {
      cancelAnimationFrame(frame);
      observer.disconnect();
      sizes.disconnect();
      document.removeEventListener("visibilitychange", restart);
      geometry.dispose();
      material.dispose();
      linkGeometry.dispose();
      linkMaterial.dispose();
      mesh.dispose();
      renderer.dispose();
    },
  };
}
