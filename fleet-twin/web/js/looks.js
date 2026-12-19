// Visual skins drawn over MuJoCo's bodies. MuJoCo owns every position; this file only decides how things look.
// Frames follow MuJoCo: metres, z up, x forward, y left.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, y, z), DOWN = V(0, 0, -1), PI = Math.PI;
const std = (color, roughness = .8, metalness = 0, extra = {}) => new THREE.MeshStandardMaterial({color, roughness, metalness, ...extra});
const mesh = (geo, mat, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; return m; };
const cyl = (r, h, seg = 28) => new THREE.CylinderGeometry(r, r, h, seg).rotateX(PI / 2);   // axis along z
const wheel = (r, w) => new THREE.CylinderGeometry(r, r, w, 28);                              // axis along y

// ------------------------------------------------------------------ light: a warehouse hall with ceiling light strips
export function hallEnvironment(renderer) {
  const s = new THREE.Scene(), flat = (c, k = 1) => new THREE.MeshBasicMaterial({color:new THREE.Color(c).multiplyScalar(k), side:THREE.DoubleSide});
  s.add(new THREE.Mesh(new THREE.BoxGeometry(40, 40, 14), flat(0x9AA3AD, .75)));
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), flat(0xB9BDC2, .7)); floor.position.z = -6.9; s.add(floor);
  for (let y = -15; y <= 15; y += 6) { const p = new THREE.Mesh(new THREE.PlaneGeometry(34, 1.3), flat(0xFFF8EE, 9)); p.position.set(0, y, 6.8); s.add(p); }
  const pm = new THREE.PMREMGenerator(renderer), tex = pm.fromScene(s, .03).texture; pm.dispose(); return tex;
}

// ------------------------------------------------------------------ textures drawn on canvas
function canvasTex(w, h, draw, repeat) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  return t;
}
const tone = (hex, k) => '#' + new THREE.Color(hex).multiplyScalar(k).getHexString();
const rnd = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;
// Box atlas: left half = the four sides, right half = top and bottom.
function stack(base, cols, rows, seed, crate) {
  return canvasTex(1024, 512, g => {
    const r = rnd(seed);
    const cell = (x, y, w, h, top) => {
      g.fillStyle = tone(base, .9 + .16 * r()); g.fillRect(x, y, w, h);
      if (crate) {
        g.fillStyle = tone(base, 1.25); g.fillRect(x, y, w, h * .1);
        if (top) { g.fillStyle = tone(base, .45); g.fillRect(x + w * .07, y + h * .1, w * .86, h * .8); }
        else { g.fillStyle = tone(base, .72); for (let k = 1; k < 7; k++) g.fillRect(x + w * k / 7 - 3, y + h * .14, 5, h * .8);
               g.fillStyle = tone(base, .3); g.fillRect(x + w * .38, y + h * .2, w * .24, h * .13); }
      } else {
        g.fillStyle = 'rgba(226,200,150,.75)'; if (top) g.fillRect(x, y + h * .44, w, h * .12); else g.fillRect(x + w * .44, y, w * .12, h * .24);
        if (!top && r() > .35) {
          const lx = x + w * .62, ly = y + h * .42; g.fillStyle = '#F3F2EC'; g.fillRect(lx, ly, w * .28, h * .34);
          g.fillStyle = '#22252A'; for (let k = 0; k < 14; k++) g.fillRect(lx + w * .03 + k * w * .016, ly + h * .17, r() > .5 ? 3 : 1.5, h * .12);
          g.fillRect(lx + w * .03, ly + h * .05, w * .16, 3);
        }
      }
      g.strokeStyle = 'rgba(40,28,15,.55)'; g.lineWidth = 4; g.strokeRect(x, y, w, h);
    };
    for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) cell(i * 512 / cols, j * 512 / rows, 512 / cols, 512 / rows, false);
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) cell(512 + i * 256, j * 256, 256, 256, true);
  });
}
const wood = canvasTex(512, 256, g => {   // same atlas layout: pallet side with fork openings, then deck boards
  const r = rnd(5);
  g.fillStyle = '#1B1510'; g.fillRect(0, 0, 512, 256);
  g.fillStyle = '#B08D5F'; g.fillRect(0, 0, 256, 70); g.fillStyle = '#9C7B50'; g.fillRect(0, 206, 256, 50);
  for (const x of [0, 104, 208]) g.fillRect(x, 60, 48, 160);
  for (let k = 0; k < 7; k++) { g.fillStyle = tone(0xB08D5F, .85 + .25 * r()); g.fillRect(256 + k * 37, 0, 31, 256); }
});
const uprightTex = () => canvasTex(64, 64, g => { g.fillStyle = '#fff'; g.fillRect(0, 0, 64, 64); g.fillStyle = '#20252E'; g.fillRect(24, 14, 16, 30); }, [10, 10]);
const panelTex = () => canvasTex(128, 8, g => { for (let x = 0; x < 128; x++) { const v = 232 + 20 * Math.cos(x / 128 * 2 * PI * 2); g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(x, 0, 1, 8); } }, [1.5, 1]);
const beltTex = () => canvasTex(8, 64, g => { g.fillStyle = '#fff'; g.fillRect(0, 0, 8, 64); g.fillStyle = '#C6C9CE'; g.fillRect(0, 0, 8, 5); }, [1, 12]);

// Materials by MuJoCo material name; METRIC ones have texture coordinates in metres, ATLAS ones use the box atlas.
export const METRIC = new Set(['wall', 'upright', 'belt']), ATLAS = new Set(['carton0', 'carton1', 'carton2', 'pallet']);
export const ROUNDED = new Set(['forklift', 'cab', 'trailer', 'pedestal', 'dock']);
export function materials() {
  return {
    carton0: std(0xffffff, .88, 0, {map:stack(0xB98F62, 2, 2, 11)}), carton2: std(0xffffff, .8, 0, {map:stack(0xCDB08A, 3, 3, 23)}),
    carton1: std(0xffffff, .5, 0, {map:stack(0x3F5F92, 2, 3, 37, true)}), pallet: std(0xffffff, .9, 0, {map:wood}),
    upright: std(0x35507C, .45, .35, {map:uprightTex()}), beam: std(0xD06A2A, .5, .25), wall: std(0xAEBFC7, .8, .05, {map:panelTex()}),
    belt: std(0x24272B, .8, 0, {map:beltTex()}), steel: std(0xA9AFB6, .35, .85), deck: std(0x9DA3AB, .5, .6),
    forklift: std(0xE0A21A, .4, .15), forklift_dark: std(0x24272C, .55, .3), walkway: std(0x5E9A74, .8), yellow: std(0xE3B52C, .7),
  };
}
/** Re-lay a BoxGeometry's texture coordinates so "up" on every side is world z. */
export function boxUV(geo, w, d, h, name) {
  const uv = geo.attributes.uv, atlas = ATLAS.has(name), metric = METRIC.has(name);
  for (let f = 0; f < 6; f++) for (let k = 0; k < 4; k++) {
    const i = f * 4 + k, u = uv.getX(i), v = uv.getY(i);
    let [a, b] = f === 0 ? [v, 1 - u] : f === 1 ? [1 - v, u] : f === 2 ? [1 - u, 1 - v] : [u, v];
    if (atlas) a = f < 4 ? a / 2 : .5 + a / 2;
    else if (metric) { a *= f < 2 ? d : w; b *= f < 4 ? h : d; }
    uv.setXY(i, a, b);
  }
  return geo;
}

// ------------------------------------------------------------------ shapes
export function rbox(x, y, z, r = .02, b = Math.min(r, z / 2.1, .012)) {   // box with rounded vertical edges and a small bevel
  r = Math.min(r, x / 2.1, y / 2.1); b = Math.min(b, r);
  const g = new THREE.ExtrudeGeometry(roundRect(x - 2 * b, y - 2 * b, Math.max(r - b, .001)),
    {depth:z - 2 * b, bevelThickness:b, bevelSize:b, bevelSegments:3, curveSegments:8});
  return g.translate(0, 0, -z / 2 + b);
}
function roundRect(x, y, q, S = THREE.Shape) {
  const s = new S(), w = x / 2, h = y / 2;
  s.moveTo(-w + q, -h); s.lineTo(w - q, -h); s.absarc(w - q, -h + q, q, -PI / 2, 0); s.lineTo(w, h - q); s.absarc(w - q, h - q, q, 0, PI / 2);
  s.lineTo(-w + q, h); s.absarc(-w + q, h - q, q, PI / 2, PI); s.lineTo(-w, -h + q); s.absarc(-w + q, -h + q, q, PI, 1.5 * PI); return s;
}
let BIN;
export function bin(x, y, z) {   // open plastic tote, origin at the bottom centre, with a few parcels inside
  BIN ||= {wall:std(0x3A5E97, .48), rim:std(0x4A72B0, .45), inside:std(0x263F68, .7), box:materials().carton0};
  const g = new THREE.Group();
  const tube = (ox, oy, h, t) => { const s = roundRect(ox, oy, .03); s.holes.push(roundRect(ox - 2 * t, oy - 2 * t, .02, THREE.Path)); return new THREE.ExtrudeGeometry(s, {depth:h, bevelEnabled:false, curveSegments:5}); };
  g.add(mesh(tube(x - .03, y - .03, z - .02, .012), BIN.wall, 0, 0, .01), mesh(tube(x, y, .03, .03), BIN.rim, 0, 0, z - .03), mesh(tube(x - .01, y - .01, .015, .02), BIN.rim, 0, 0, z * .55));
  g.add(mesh(rbox(x - .05, y - .05, .015, .02), BIN.inside, 0, 0, .015));
  const rib = new THREE.BoxGeometry(.012, .012, z - .05);
  for (let k = -2; k <= 2; k++) for (const s of [-1, 1]) g.add(mesh(rib, BIN.wall, k * x / 5.5, s * (y / 2 - .012), z / 2), mesh(rib, BIN.wall, s * (x / 2 - .012), k * y / 5.5, z / 2));
  for (const [px, py, a, b, h] of [[-.22, -.2, .4, .42, .5], [.2, -.22, .34, .36, .62], [-.12, .22, .5, .34, .4], [.24, .2, .28, .38, .55]])
    g.add(mesh(boxUV(new THREE.BoxGeometry(a * x, b * y, h * z), a * x, b * y, h * z, 'carton0'), BIN.box, px * x, py * y, h * z / 2 + .02));
  return g;
}
export function bench(x, y, z) {   // workbench, origin at its centre (MuJoCo box)
  const g = new THREE.Group(), steel = std(0x8F969E, .4, .7), top = std(0xC9CDD2, .45, .2);
  g.add(mesh(rbox(x, y, .05, .02), top, 0, 0, z / 2 - .025), mesh(rbox(x - .12, y - .1, .025, .02), steel, 0, 0, -z / 2 + .22));
  for (const i of [-1, 1]) for (const j of [-1, 1]) g.add(mesh(rbox(.05, .05, z - .05, .008), steel, i * (x / 2 - .05), j * (y / 2 - .05), -.025));
  return g;
}

// ------------------------------------------------------------------ autonomous mobile robot (body origin 0.16 m above the floor)
export function amr(led, label) {
  const g = new THREE.Group(), white = std(0xEDEFF1, .32, .08), dark = std(0x23262B, .55, .2), rubber = std(0x121316, .9), yellow = std(0xE8B420, .4);
  g.add(mesh(rbox(.94, .64, .09, .11), dark, 0, 0, -.085), mesh(rbox(.92, .62, .13, .11, .03), white, 0, 0, .04), mesh(rbox(.936, .636, .016, .11, .004), led, 0, 0, -.034));
  g.add(mesh(rbox(.70, .53, .016, .05), dark, -.05, 0, .11));
  for (const s of [-1, 1]) {
    g.add(mesh(wheel(.085, .05), rubber, 0, s * .298, -.075), mesh(wheel(.035, .056), white, 0, s * .298, -.075));
    for (const x of [-.33, .33]) g.add(mesh(wheel(.035, .03), rubber, x, s * .2, -.125));
    g.add(mesh(new THREE.BoxGeometry(.008, .1, .022), new THREE.MeshStandardMaterial({color:0xffffff, emissive:0xFFF6E0, emissiveIntensity:2}), .457, s * .17, .05));
    const text = canvasTex(512, 96, c => { c.fillStyle = '#EDEFF1'; c.fillRect(0, 0, 512, 96); c.fillStyle = '#1C2430'; c.font = '600 60px "Segoe UI",sans-serif'; c.textAlign = 'center'; c.fillText(label, 256, 68); });
    const p = mesh(new THREE.PlaneGeometry(.32, .06), std(0xffffff, .5, 0, {map:text}), .02, s * .3115, .04); p.rotation.set(PI / 2, s > 0 ? PI : 0, 0); p.castShadow = false; g.add(p);
    g.add(mesh(cyl(.048, .05), yellow, s * .40, s * .25, -.035), mesh(cyl(.05, .022), rubber, s * .40, s * .25, -.035));   // safety scanners on two corners
  }
  g.add(mesh(cyl(.052, .02), dark, .36, 0, .115), mesh(cyl(.046, .035), std(0x0D1016, .12, .3), .36, 0, .142), mesh(cyl(.05, .014), dark, .36, 0, .166));   // LiDAR
  g.add(mesh(cyl(.026, .012), yellow, -.41, -.2, .112), mesh(cyl(.018, .022), std(0xC3261D, .4), -.41, -.2, .126));                                        // emergency stop
  const b = bin(.56, .42, .25); b.position.set(-.06, 0, .118); g.add(b);
  return g;
}
export function gripper() {   // vacuum gripper on the arm's flange (z = out of the flange)
  const g = new THREE.Group(), al = std(0xB9BEC4, .35, .8), dark = std(0x1C1E22, .6);
  g.add(mesh(cyl(.032, .02), al, 0, 0, .055), mesh(rbox(.11, .11, .022, .012), al, 0, 0, .076));
  for (const i of [-1, 1]) for (const j of [-1, 1]) g.add(mesh(cyl(.006, .03, 10), al, i * .038, j * .038, .10), mesh(new THREE.CylinderGeometry(.017, .011, .016, 18).rotateX(PI / 2), dark, i * .038, j * .038, .122));
  return g;
}
export function beacon() {   // tower light: the cobot's state, readable from across the hall
  const g = new THREE.Group(), lamps = {};
  g.add(mesh(cyl(.09, .02), std(0x2A2D32, .5), 0, 0, .01), mesh(cyl(.016, 1.5), std(0xA9AFB6, .35, .85), 0, 0, .76));
  [['GO', 0x22C55E], ['SLOW', 0xF59E0B], ['STOP', 0xEF4444]].forEach(([k, c], i) => { lamps[k] = mesh(cyl(.035, .075), std(c, .35, 0, {emissive:c, emissiveIntensity:0}), 0, 0, 1.55 + i * .08); g.add(lamps[k]); });
  g.add(mesh(cyl(.036, .015), std(0x2A2D32, .5), 0, 0, 1.76));
  g.show = s => { const on = s === 'WAITING_APPROVAL' ? 'STOP' : s; for (const k in lamps) lamps[k].material.emissiveIntensity = k === on ? 2.2 : .05; };
  return g;
}

/** Bake every plain mesh under `group` into one mesh per material: a thousand rack parts become a dozen draw calls. */
export function mergeStatic(group, keep = new Set()) {
  group.updateWorldMatrix(true, true);
  const inv = group.matrixWorld.clone().invert(), sets = new Map(), gone = [], mat = new THREE.Matrix4();
  group.traverse(m => { if (!m.isMesh || !m.visible || keep.has(m) || Array.isArray(m.material)) return;
    const key = `${m.material.uuid}|${m.castShadow}`; if (!sets.has(key)) sets.set(key, []); sets.get(key).push(m); gone.push(m); });
  for (const list of sets.values()) {
    let nv = 0, ni = 0; for (const {geometry:g} of list) { nv += g.attributes.position.count; ni += g.index ? g.index.count : g.attributes.position.count; }
    const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), U = new Float32Array(nv * 2), I = new Uint32Array(ni); let v = 0, i = 0;
    for (const m of list) {
      const g = m.geometry.clone().applyMatrix4(mat.multiplyMatrices(inv, m.matrixWorld)), n = g.attributes.position.count;
      P.set(g.attributes.position.array, v * 3); N.set(g.attributes.normal.array, v * 3); if (g.attributes.uv) U.set(g.attributes.uv.array, v * 2);
      if (g.index) for (let k = 0; k < g.index.count; k++) I[i++] = v + g.index.getX(k); else for (let k = 0; k < n; k++) I[i++] = v + k;
      v += n; g.dispose();
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3));
    g.setAttribute('uv', new THREE.BufferAttribute(U, 2)); g.setIndex(new THREE.BufferAttribute(I, 1));
    const o = new THREE.Mesh(g, list[0].material); o.castShadow = list[0].castShadow; o.receiveShadow = true; group.add(o);
  }
  gone.forEach(m => m.removeFromParent()); return group;
}

// ------------------------------------------------------------------ people: lofted body parts on a small skeleton
// A ring is [z, depth radius, half width, x offset].
function loft(rings, from = 0, to = 2 * PI, seg = 32) {
  rings = [...rings].sort((a, b) => a[0] - b[0]);
  const pos = [], idx = [], n = seg + 1, full = to - from > 6.28, e = .88, sq = v => Math.sign(v) * Math.abs(v) ** e;
  for (const [z, rx, ry, cx = 0] of rings) for (let k = 0; k <= seg; k++) { const a = from + (to - from) * k / seg; pos.push(cx + rx * sq(Math.cos(a)), ry * sq(Math.sin(a)), z); }
  for (let r = 0; r < rings.length - 1; r++) for (let k = 0; k < seg; k++) { const a = r * n + k, b = a + n; idx.push(a, a + 1, b + 1, a, b + 1, b); }
  if (full) for (const [r, up] of [[0, false], [rings.length - 1, true]]) {
    const c = pos.length / 3, [z, , , cx = 0] = rings[r]; pos.push(cx, 0, z);
    for (let k = 0; k < seg; k++) up ? idx.push(c, r * n + k, r * n + k + 1) : idx.push(c, r * n + k + 1, r * n + k);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  if (full) { const m = g.attributes.normal, p = V(0, 0, 0), q = V(0, 0, 0);   // hide the seam
    for (let r = 0; r < rings.length; r++) { const a = r * n, b = a + seg; p.fromBufferAttribute(m, a).add(q.fromBufferAttribute(m, b)).normalize(); m.setXYZ(a, p.x, p.y, p.z); m.setXYZ(b, p.x, p.y, p.z); } }
  return g;
}
function slice(rings, z0, z1, grow) {   // the part of a loft between two heights, slightly inflated: vest, tape, glasses
  rings = [...rings].sort((a, b) => a[0] - b[0]);
  const at = z => { const i = Math.max(1, rings.findIndex(r => r[0] >= z)), a = rings[i - 1], b = rings[i], t = (z - a[0]) / (b[0] - a[0]); return [z, 1, 2, 3].map((_, k) => k ? (a[k] || 0) + ((b[k] || 0) - (a[k] || 0)) * t : z); };
  return [at(z0), ...rings.filter(r => r[0] > z0 && r[0] < z1), at(z1)].map(([z, x, y, c]) => [z, x + grow, y + grow, c]);
}
const TORSO = [[.93, .108, .155], [1.0, .115, .16], [1.12, .112, .154], [1.26, .126, .172], [1.36, .122, .184], [1.42, .10, .165], [1.46, .07, .105], [1.49, .055, .06]];
const HEAD = [[1.53, .03, .026, .034], [1.545, .056, .042, .026], [1.575, .075, .058, .014], [1.615, .087, .067, .006], [1.66, .093, .072, 0], [1.70, .094, .074, -.004], [1.74, .087, .07, -.006], [1.77, .064, .053, -.006], [1.785, .028, .024, -.006]];
const HIP = .95, SHOULDER = [0, .195, 1.395 - HIP], UPPER = .29, FORE = .26, PALM = .085, STEP = .72;

export function person({vest = 0xF0641E, helmet = 0xF2F2EE, skin = 0xC99273, hair = 0x2B211B} = {}) {
  const root = new THREE.Group(), body = new THREE.Group(), torso = new THREE.Group(); root.add(body); body.add(torso); torso.position.z = HIP;
  const M = {vest:std(vest, .75), shirt:std(0x27303F, .9), trousers:std(0x333A47, .92), boot:std(0x2A2320, .7), sole:std(0x121212, .9), skin:std(skin, .6),
             glove:std(0x3C4148, .8), tape:std(0xE4E7EA, .28, .35, {emissive:0xffffff, emissiveIntensity:.12}), helmet:std(helmet, .3), hair:std(hair, .95), glass:std(0x14181D, .08, .4)};
  const up = r => r.map(([z, ...q]) => [z - HIP, ...q]), part = (parent, rings, mat, ...a) => { const m = mesh(loft(rings, ...a), mat); parent.add(m); return m; };
  // torso, vest, reflective tape
  part(torso, up(TORSO), M.shirt); part(torso, up(slice(TORSO, .96, 1.452, .012)), M.vest);
  for (const z of [1.04, 1.19]) part(torso, up(slice(TORSO, z, z + .05, .0155)), M.tape);
  for (const a of [.42, -.72, PI - .72, PI + .42]) part(torso, up(slice(TORSO, 1.23, 1.44, .0155)), M.tape, a, a + .3, 6);
  torso.add(mesh(new THREE.BoxGeometry(.004, .008, .4), M.shirt, .134, 0, 1.18 - HIP));
  // head
  const head = new THREE.Group(); torso.add(head); head.position.z = -HIP;
  part(head, [[1.44, .058, .06], [1.56, .05, .052, .004]], M.skin); part(head, HEAD, M.skin);
  part(head, slice(HEAD, 1.60, 1.72, .004), M.hair, 1.95, 2 * PI - 1.95, 20); part(head, slice(HEAD, 1.645, 1.682, .009), M.glass, -1.25, 1.25, 20);
  const ball = new THREE.SphereGeometry(1, 20, 14), blob = (m, x, y, z, a, b, c, p = head) => { const o = mesh(ball, m, x, y, z); o.scale.set(a, b, c); p.add(o); return o; };
  blob(M.skin, .094, 0, 1.628, .017, .012, .02); for (const s of [-1, 1]) blob(M.skin, -.004, s * .073, 1.648, .016, .008, .028);
  blob(M.hair, .083, 0, 1.583, .006, .02, .003);
  const dome = new THREE.SphereGeometry(1, 36, 14, 0, 2 * PI, 0, PI / 2).rotateX(PI / 2);
  for (const [a, b, c] of [[.128, .102, .112], [.1305, .016, .118], [.122, .05, .116]]) { const d = mesh(dome, M.helmet, -.006, 0, 1.70); d.scale.set(a, b, c); head.add(d); }
  part(head, [[1.694, .137, .108, -.006], [1.704, .131, .104, -.006]], M.helmet); const peak = part(head, [[1.690, .175, .10, -.006], [1.70, .128, .10, -.006]], M.helmet, -1.1, 1.1, 20); peak.material = M.helmet.clone(); peak.material.side = THREE.DoubleSide;
  // legs
  part(body, [[.80, .098, .145], [.86, .112, .162], [.93, .113, .162], [1.0, .114, .16]], M.trousers);
  const legs = [1, -1].map(s => {
    const hip = new THREE.Group(), knee = new THREE.Group(), foot = new THREE.Group(); hip.position.set(0, s * .086, .90); knee.position.z = -.42; foot.position.z = -.40; body.add(hip); hip.add(knee); knee.add(foot);
    part(hip, [[.04, .08, .07], [0, .089, .082], [-.12, .085, .08], [-.30, .07, .067], [-.44, .061, .058]], M.trousers);
    const shin = [[.03, .06, .057], [-.1, .064, .058], [-.25, .057, .054], [-.375, .062, .06]]; part(knee, shin, M.trousers); part(knee, slice(shin, -.24, -.195, .003), M.tape);
    part(foot, [[-.066, .134, .048, .045], [-.045, .13, .05, .043], [-.015, .095, .047, .02], [.03, .062, .052], [.07, .056, .05]], M.boot); part(foot, [[-.08, .137, .05, .046], [-.064, .138, .051, .046]], M.sole);
    return {hip, knee, foot};
  });
  // arms: shoulder, elbow and wrist are solved every frame from a hand target
  const arms = [1, -1].map(s => {
    const upper = new THREE.Group(), fore = new THREE.Group(), hand = new THREE.Group(); torso.add(upper, fore, hand);
    blob(M.shirt, 0, 0, 0, .06, .058, .06, upper); part(upper, [[0, .057, .056], [-.15, .05, .048], [-UPPER - .01, .043, .043]], M.shirt);
    blob(M.shirt, 0, 0, 0, .043, .043, .043, fore); part(fore, [[0, .043, .043], [-.09, .043, .042], [-FORE + .01, .034, .036]], M.shirt);
    part(hand, [[.02, .027, .03], [-.02, .022, .034], [-.05, .018, .042], [-.095, .014, .041]], M.glove);
    const f = new THREE.CapsuleGeometry(.0095, .05, 4, 10).rotateX(PI / 2);
    for (let k = 0; k < 4; k++) { const m = mesh(f, M.glove, .004, -.031 + k * .0207, -.125 + .006 * Math.abs(k - 1.4)); m.rotation.y = .12; hand.add(m); }
    const th = mesh(f, M.glove, .004, -s * .052, -.06); th.rotation.x = s * -.6; hand.add(th);
    return {s, upper, fore, hand, at:V(SHOULDER[0], s * SHOULDER[1], SHOULDER[2])};
  });
  const u = V(0, 0, 0), pole = V(0, 0, 0), elbow = V(0, 0, 0), wrist = V(0, 0, 0), tmp = V(0, 0, 0);
  function reach(arm, target, dir) {
    wrist.copy(target).addScaledVector(dir, -PALM); u.subVectors(wrist, arm.at);
    const d = Math.min(Math.max(u.length(), .2), UPPER + FORE - .006); u.normalize(); wrist.copy(arm.at).addScaledVector(u, d);
    const c = (UPPER * UPPER + d * d - FORE * FORE) / (2 * UPPER * d);
    pole.set(-.5, arm.s * .35, -.8); pole.addScaledVector(u, -pole.dot(u)).normalize();
    elbow.copy(arm.at).addScaledVector(u, UPPER * c).addScaledVector(pole, UPPER * Math.sqrt(Math.max(0, 1 - c * c)));
    arm.upper.position.copy(arm.at); arm.upper.quaternion.setFromUnitVectors(DOWN, tmp.subVectors(elbow, arm.at).normalize());
    arm.fore.position.copy(elbow); arm.fore.quaternion.setFromUnitVectors(DOWN, tmp.subVectors(wrist, elbow).normalize());
    arm.hand.position.copy(wrist); arm.hand.quaternion.setFromUnitVectors(DOWN, dir);
  }
  let v = 0, phase = 0, last = null; const target = V(0, 0, 0), dir = V(0, 0, 0);
  /** New position from the simulation: only used to know how fast the person walks. */
  root.moved = (x, y, yaw, t) => {
    if (last && t > last.t) { const dx = x - last.x, dy = y - last.y, far = Math.hypot(dx, dy) > .5; v += ((far ? 0 : (dx * Math.cos(yaw) + dy * Math.sin(yaw)) / (t - last.t)) - v) * .4; }
    if (!last || t !== last.t) last = {x, y, t};
  };
  /** handWorld: world position of the working (right) palm, or null. */
  root.animate = (dt, handWorld) => {
    phase += v * dt * PI / STEP; const amp = Math.min(1, Math.abs(v) / .7);
    body.position.z = -.045 * amp * Math.sin(phase) ** 2;
    legs.forEach((l, i) => { const p = phase + i * PI, swing = .4 * amp * Math.sin(p), bend = amp * (.07 + .8 * Math.max(0, Math.cos(p)) ** 1.5);
      l.hip.rotation.y = -swing - bend * .25; l.knee.rotation.y = bend; l.foot.rotation.y = (swing - bend * .75) * .7; });
    let work = 0;
    if (handWorld) { root.updateWorldMatrix(true, false); target.copy(handWorld); root.worldToLocal(target); work = Math.min(1, Math.max(0, (Math.hypot(target.x, target.y) - .28) / .3)); }
    torso.rotation.set(0, .03 + work * .5, .07 * amp * Math.sin(phase)); head.rotation.y = work * .12; torso.updateMatrix();
    arms.forEach((a, i) => {
      const swing = amp * Math.sin(phase + (i + 1) * PI);
      if (handWorld && a.s < 0) { torso.updateWorldMatrix(true, false); target.copy(handWorld); torso.worldToLocal(target); dir.set(work, 0, -(1 - work) - work * .25).normalize(); }
      else { target.copy(a.at).add(tmp.set(.07 + .2 * swing - work * .12, a.s * .05, -.60 + .05 * Math.abs(swing))); dir.set(.15 + .25 * Math.max(0, swing), 0, -1).normalize(); }
      reach(a, target, dir);
    });
  };
  root.animate(0, null); return root;
}
