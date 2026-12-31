"use strict";
/* This file only shows things. The image of the slice comes from the Python code, through src/server.py.

   Directions in the UI: X = the left side of the body, Y = up, Z = to the front.
   In the files x goes to the back, y goes down and z goes to the right side,
   so a point (X, Y, Z) is the voxel (-Z, -Y, -X), measured from the center. */

const $ = (id) => document.getElementById(id);
const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const mix = (a, b, t) => add(a, add(b, a, -1), t);
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const wrap = (deg) => ((deg + 540) % 360) - 180;
const RAD = Math.PI / 180;
const LEFT = "#2f7fe0", RIGHT = "#e8782a", PIXEL = "#ff4fa0", ROW = "#ffe14d";
const FOV = Math.tan(14 * RAD);

const OBJECTS = {
  head: { name: "the head", color: [0.55, 0.78, 0.92], iso: 0.16, glass: 1 },
  croissant: { name: "the croissant", color: [0.95, 0.68, 0.34], iso: 0.3 },
  cake: { name: "the cake", color: [0.80, 0.58, 0.42], iso: 0.25 },
  custom: { name: "the object", color: [0.80, 0.82, 0.80], iso: 0.2 },
};
const SHAPES = { square: { top: 1, size: 1 }, trapezoid: { top: 0.5, size: 1.2 }, triangle: { top: 0, size: 1.35 } };

const volumes = {};
const state = { device: "auto", mode: "free", planes: [], plane: 0, object: "head", shape: "square", turn: 90, tilt: 0, depth: 0.5, built: 1, camTurn: 38, camTilt: 16, hover: null };
let vol = null, frame = null, slice = null, animation = 0, dirty = false;

/* ---------- volumes ---------- */

window.registerVolume = (name, meta, base64) => { volumes[name] = { ...meta, base64 }; };

async function loadVolume(name) {
  if (!volumes[name]) {
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = `volumes/${name}.js`;
      script.onload = resolve;
      script.onerror = reject;
      document.head.append(script);
    });
  }
  const v = volumes[name];
  if (!v.data) {
    const zipped = Uint8Array.from(atob(v.base64), (c) => c.charCodeAt(0));
    const stream = new Blob([zipped]).stream().pipeThrough(new DecompressionStream("gzip"));
    v.data = new Uint8Array(await new Response(stream).arrayBuffer());
    delete v.base64;
    measure(v);
  }
  return v;
}

/* Finds the box around the object, so that it always fills the view. */
function measure(v) {
  const [sx, sy, sz] = v.size, lo = [sx, sy, sz], hi = [0, 0, 0];
  for (let z = 0; z < sz; z += 2) for (let y = 0; y < sy; y += 2) for (let x = 0, i = sx * (y + sy * z); x < sx; x += 2, i += 2) {
    if (v.data[i] < 40) continue;
    if (x < lo[0]) lo[0] = x; if (x > hi[0]) hi[0] = x;
    if (y < lo[1]) lo[1] = y; if (y > hi[1]) hi[1] = y;
    if (z < lo[2]) lo[2] = z; if (z > hi[2]) hi[2] = z;
  }
  const mid = (a) => (lo[a] + hi[a]) / 2, half = (a) => (hi[a] - lo[a]) / 2 + 1;
  v.mid = [mid(0), mid(1), mid(2)];                 // voxel at the point (0, 0, 0)
  v.extent = [half(2), half(1), half(0)];           // half size along X, Y, Z
  v.size2 = 2 * Math.max(...v.extent);
}

/* From a point in the UI to a voxel in the NRRD file, and back. */
const toFile = (p) => [2, 1, 0].map((axis, i) => (vol.mid[i] - p[axis]) * vol.ratio[i] + (vol.ratio[i] - 1) / 2);
const fromFile = (v) => [2, 1, 0].map((i) => vol.mid[i] - (v[i] - (vol.ratio[i] - 1) / 2) / vol.ratio[i]);

/* ---------- the frame, and its image from the server ---------- */

/* The frame has the corners a1, a2 (top) and b, c (bottom); a triangle has a1 = a2. */
function makeFrame() {
  const t = state.turn * RAD, e = state.tilt * RAD, s = SHAPES[state.shape];
  const normal = [Math.sin(t) * Math.cos(e), Math.sin(e), Math.cos(t) * Math.cos(e)];
  const right = [Math.cos(t), 0, -Math.sin(t)], across90 = cross(right, normal);
  // the sides must have the same length in voxels, and the voxels of the file may not be cubes
  const inVoxels = (p) => p.map((n, axis) => n * vol.ratio[2 - axis]);
  const r = inVoxels(right), down = add(across90, right, -dot(inVoxels(across90), r) / dot(r, r));
  const reach = (dir) => dir.reduce((sum, n, i) => sum + Math.abs(n) * vol.extent[i], 0);   // half size of the object
  const across = Math.min(Math.max(reach(right), reach(down)) * 2, vol.size2);
  const offset = (state.depth * 2 - 1) * reach(normal), size = Math.round(across * 1.08 * s.size);
  const center = normal.map((n) => n * offset), half = size / 2;
  const at = (x, y) => add(add(center, right, x), down, y);
  return {
    normal, right, down, offset, size,
    points: s.top ? 4 : 3,
    a1: at(-half * s.top, -half), a2: at(half * s.top, -half), b: at(-half, half), c: at(half, half),
  };
}

/* The frame of a plane from the CSV file: a, b, c or a1, b, a2, c, in voxels of the NRRD file. */
function frameOf({ points: plane }) {
  const p = plane.map(fromFile), [a1, b, a2, c] = p.length === 4 ? p : [p[0], p[1], p[0], p[2]];
  const n = cross(add(b, a1, -1), add(c, b, -1)), length = Math.hypot(...n) || 1;
  const normal = n.map((v) => v / length);
  return { normal, offset: dot(normal, a1), size: state.reach, points: p.length, plane, a1, a2, b, c };
}

let asking = false, askAgain = false;

/* Sends the points of the frame, in the order of the CSV. While one request runs, only the last change waits. */
async function askForSlice() {
  if (asking) { askAgain = true; return; }
  asking = true;
  const asked = frame, name = state.object, device = state.device;
  const { a1, a2, b, c } = frame;
  const points = frame.plane || (frame.points === 4 ? [a1, b, a2, c] : [a1, b, c]).map(toFile);
  try {
    const response = await fetch("/api/slice", { method: "POST", body: JSON.stringify({ volume: name, points, device }) });
    const answer = await response.json();
    if (!response.ok) throw new Error(answer.error);
    const image = new Image();
    image.src = "data:image/png;base64," + answer.image;
    await image.decode();
    if (device === state.device) showDevice(answer.device);
    if (name === state.object && frame) showSlice(asked, answer, image);
  } catch (error) {
    console.error(error);
    slice = null;
    $("source").textContent = "";
    $("problem").hidden = false;
  }
  asking = false;
  if (askAgain) { askAgain = false; askForSlice(); }
  refresh();
}

function showSlice(asked, answer, image) {
  const canvas = document.createElement("canvas");
  canvas.width = image.width; canvas.height = image.height;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(image, 0, 0);
  const origin = fromFile(answer.origin);
  const arrow = (v) => add(fromFile(add(answer.origin, v)), origin, -1);
  slice = { file: answer, frame: asked, canvas, pixels: ctx.getImageData(0, 0, image.width, image.height).data, origin, right: arrow(answer.right), down: arrow(answer.down) };
  $("problem").hidden = true;
  $("source").innerHTML = `${answer.algorithm}, <bdi dir="ltr">${answer.milliseconds.toFixed(1)} ms</bdi>`;
}

/* The line that says where the code runs now. It shows what the server really used, and not what was asked for. */
function showDevice(name) {
  const cpu = name === "CPU", noGpu = cpu && state.device === "auto";
  const line = `Running on: <b>${cpu ? "CPU" : `GPU, <bdi>${name}</bdi>`}</b>${noGpu ? ". No GPU that can be used was found." : ""}`;
  if ($("device").dataset.line === line) return;
  $("device").dataset.line = $("device").innerHTML = line;
  $("device").className = cpu ? "cpu" : "gpu";
  $("devices").hidden = noGpu;
}

/* A plane that is not valid has no frame. The image is its error frame, as in the video. */
async function showErrorFrame(plane) {
  frame = slice = null;
  $("source").textContent = ""; $("problem").hidden = true;
  const image = new Image();
  image.src = "data:image/png;base64," + plane.image;
  await image.decode();
  if (state.planes[state.plane] !== plane || state.mode !== "files") return;    // another plane was chosen meanwhile
  slice = { frame: null, canvas: image };
  refresh();
}

/* A place in the image (0 to 1 to the right and down) to a point in the body, and back. */
const pointAt = (u, v) => add(add(slice.origin, slice.right, u), slice.down, v);
function placeOf(p) {
  const q = add(p, slice.origin, -1), { right: a, down: b } = slice;
  const aa = dot(a, a), bb = dot(b, b), ab = dot(a, b), k = aa * bb - ab * ab;
  return [(dot(q, a) * bb - dot(q, b) * ab) / k, (dot(q, b) * aa - dot(q, a) * ab) / k];
}

/* ---------- 3D view ---------- */

const VERTEX = `#version 300 es
void main() { gl_Position = vec4(vec2(gl_VertexID % 2, gl_VertexID / 2) * 4. - 1., 0., 1.); }`;
const FRAGMENT = `#version 300 es
precision highp float; precision highp sampler3D;
uniform sampler3D volume;
uniform vec3 size, mid, eye, camF, camR, camU, normal, tint, corners[4];
uniform vec2 screen; uniform float iso, offset, glass;             // glass: 1 for a head like an x-ray, without a real face
out vec4 color;
float at(vec3 p) { return texture(volume, (mid - p.zyx + .5) / size).r; }
void main() {
  vec2 uv = (gl_FragCoord.xy * 2. - screen) / min(screen.x, screen.y) * ${FOV.toFixed(6)};
  vec3 ray = normalize(camF + camR * uv.x + camU * uv.y);
  color = vec4(.047, .078, .133, 1.);              // the color of the sheet in style.css
  vec3 lo = (mid - size + .5).zyx, hi = (mid + .5).zyx;
  vec3 ta = (lo - eye) / ray, tb = (hi - eye) / ray, tn = min(ta, tb), tf = max(ta, tb);
  float t = max(max(tn.x, tn.y), max(tn.z, 0.)), end = min(tf.x, min(tf.y, tf.z));
  if (t >= end) return;
  float side = dot(eye, normal) - offset, slope = dot(ray, normal);
  if (side + slope * t > 0.) {                       // the part in front of the knife is removed
    t = -side / slope;
    if (slope >= 0. || t > end) return;
    vec3 p = eye + ray * t;
    float v = at(p);
    if (v > .035) {
      bool inside = true;
      for (int k = 0; k < 4; k++)
        inside = inside && dot(cross(corners[(k + 1) % 4] - corners[k], p - corners[k]), normal) >= -.01;
      color.rgb = inside ? vec3(v) : v * tint * .45 + .03;
      return;
    }
  } else if (slope > 0.) end = min(end, -side / slope);
  for (int i = 0; i < 520 && t < end; i++, t += 1.1) {
    if (at(eye + ray * t) < iso) continue;
    float a = t - 1.1, b = t;
    for (int k = 0; k < 5; k++) { float m = (a + b) * .5; if (at(eye + ray * m) < iso) a = m; else b = m; }
    vec3 p = eye + ray * b, g = vec3(0.);
    if (glass > 0.) {                                // only the outer shape, from far around, so that the face is soft
      for (int k = 0; k < 26; k++) {
        int m = k < 13 ? k : k + 1;
        vec3 d = normalize(vec3(m % 3, m / 3 % 3, m / 9) - 1.);
        for (float r = 4.; r < 17.; r += 4.) g -= d * min(at(p + d * r), iso);
      }
    } else for (int k = 0; k < 3; k++) { vec3 d = vec3(0.); d[k] = 1.8; g[k] = at(p - d) - at(p + d); }
    vec3 n = normalize(g + 1e-5);
    float light = max(dot(n, normalize(camU * .7 - camR * .5 - camF)), 0.);
    vec3 solid = tint * (.16 + .84 * light) + pow(light, 24.) * .10;
    float rim = pow(1. - abs(dot(n, ray)), 1.6);
    color.rgb = mix(solid, color.rgb + tint * (.10 + .14 * light + .75 * rim), glass);
    return;
  }
}`;

const gl = $("gl").getContext("webgl2", { antialias: false, preserveDrawingBuffer: true });
const uniforms = {};
let texture = null;

function setupGL() {
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  gl.useProgram(program);
  for (const n of ["size", "mid", "eye", "camF", "camR", "camU", "normal", "corners", "tint", "screen", "offset", "iso", "glass"])
    uniforms[n] = gl.getUniformLocation(program, n);
}

function uploadVolume() {
  if (!gl) return;
  if (texture) gl.deleteTexture(texture);
  texture = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_3D, texture);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  gl.texImage3D(gl.TEXTURE_3D, 0, gl.R8, ...vol.size, 0, gl.RED, gl.UNSIGNED_BYTE, vol.data);
  for (const p of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_3D, p, gl.LINEAR);
  for (const p of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(gl.TEXTURE_3D, p, gl.CLAMP_TO_EDGE);
}

function camera() {
  const t = state.camTurn * RAD, e = state.camTilt * RAD;
  const back = [Math.sin(t) * Math.cos(e), Math.sin(e), Math.cos(t) * Math.cos(e)];
  const right = [Math.cos(t), 0, -Math.sin(t)];
  return { eye: back.map((v) => v * 3 * Math.max(vol.size2, frame ? frame.size : 0)), forward: back.map((v) => -v), right, up: cross(back, right) };
}

/* Without a plane, the knife is far away and the whole body is shown. */
const WHOLE = { normal: [0, 0, 1], offset: 1e5, a1: [0, 0, 0], a2: [0, 0, 0], b: [0, 0, 0], c: [0, 0, 0] };

function drawBody(cam, frame) {
  const canvas = $("gl");
  gl.viewport(0, 0, canvas.width, canvas.height);
  const o = OBJECTS[state.object];
  const set3 = { size: vol.size, mid: vol.mid, eye: cam.eye, camF: cam.forward, camR: cam.right, camU: cam.up, normal: frame.normal, tint: o.color, corners: [frame.a1, frame.b, frame.c, frame.a2].flat() };
  for (const [name, value] of Object.entries(set3)) gl.uniform3fv(uniforms[name], value);
  gl.uniform2f(uniforms.screen, canvas.width, canvas.height);
  gl.uniform1f(uniforms.offset, frame.offset);
  gl.uniform1f(uniforms.iso, o.iso);
  gl.uniform1f(uniforms.glass, o.glass || 0);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}

/* ---------- drawing ---------- */

function fit(canvas) {
  const scale = window.devicePixelRatio || 1;
  const w = Math.round(canvas.clientWidth * scale), h = Math.round(canvas.clientHeight * scale);
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  return scale;
}

/* Draws the frame and the row that is built now, the same way in both views. */
function drawFrame(ctx, scale, shown, place) {
  const line = (p, q, color, width) => {
    ctx.beginPath(); ctx.moveTo(...place(p)); ctx.lineTo(...place(q));
    ctx.strokeStyle = color; ctx.lineWidth = width * scale; ctx.stroke();
  };
  const point = (p, color, r) => {
    ctx.beginPath(); ctx.arc(...place(p), r * scale, 0, 7);
    ctx.fillStyle = color; ctx.fill();
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 2 * scale; ctx.stroke();
  };
  const { a1, a2, b, c } = shown;
  ctx.lineCap = "round";
  line(a1, a2, "#ffffff90", 1.5); line(b, c, "#ffffff90", 1.5);
  line(a1, b, LEFT, 3); line(a2, c, RIGHT, 3);
  if (slice && state.built < 1) {                    // the row goes down between the two sides of the frame
    const top = placeOf(a1)[1], t = clamp((state.built - top) / (placeOf(b)[1] - top), 0, 1);
    line(mix(a1, b, t), mix(a2, c, t), ROW, 3);
  }
  if (state.hover) point(state.hover.point, PIXEL, 6);
}

function sliceLayout() {
  const canvas = $("slice"), pad = 16 * (window.devicePixelRatio || 1);
  const k = Math.min((canvas.width - 2 * pad) / slice.canvas.width, (canvas.height - 2 * pad) / slice.canvas.height);
  const w = slice.canvas.width * k, h = slice.canvas.height * k;
  return { x: (canvas.width - w) / 2, y: (canvas.height - h) / 2, w, h };
}

function render() {
  dirty = false;
  if (!vol) return;
  const cam = camera();
  if (gl) { fit($("gl")); drawBody(cam, frame || WHOLE); }

  const over = $("overlay"), s1 = fit(over), c1 = over.getContext("2d");
  c1.clearRect(0, 0, over.width, over.height);
  const zoom = Math.min(over.width, over.height) / 2 / FOV;
  const inBody = (p) => {
    const v = add(p, cam.eye, -1), z = dot(v, cam.forward);
    return [over.width / 2 + dot(v, cam.right) / z * zoom, over.height / 2 - dot(v, cam.up) / z * zoom];
  };
  if (frame) drawFrame(c1, s1, frame, inBody);
  if (lesson) {
    lesson.pixel = describePixel(lesson.index);
    drawLesson(c1, s1, (u, v) => inBody(pointAt(u, v)), false);
  }

  const canvas = $("slice"), s2 = fit(canvas), c2 = canvas.getContext("2d");
  c2.clearRect(0, 0, canvas.width, canvas.height);
  if (slice) {
    const L = sliceLayout(), rows = Math.max(1, Math.round(state.built * slice.canvas.height));
    c2.imageSmoothingQuality = "high";
    if (lesson) drawLessonImage(c2, s2, L);
    else c2.drawImage(slice.canvas, 0, 0, slice.canvas.width, rows, L.x, L.y, L.w, rows / slice.canvas.height * L.h);
    c2.save();                                       // a part of the frame may be outside the image
    c2.beginPath(); c2.rect(L.x - 8 * s2, L.y - 8 * s2, L.w + 16 * s2, L.h + 16 * s2); c2.clip();
    if (slice.frame) drawFrame(c2, s2, slice.frame, (p) => { const [u, v] = placeOf(p); return [L.x + u * L.w, L.y + v * L.h]; });
    c2.restore();
    drawBeam(inBody, L);
  }
  if (lesson) showLesson();
  tellStory();
}
function refresh() { if (!dirty) { dirty = true; requestAnimationFrame(render); } }

function tellStory() {
  const name = OBJECTS[state.object].name, h = state.hover, story = $("story");
  if (lesson) { story.textContent = lessonStory(); return; }
  if (!frame) {
    const bad = state.planes[state.plane];
    story.textContent = bad ? `Line ${bad.line} of the csv file is not a valid plane, so frame ${state.plane + 1} of the video is an error frame. The other planes continue as usual.` : "Choose a csv file with the planes of this object.";
    return;
  }
  if (h) {
    const voxel = toFile(h.point).map(Math.round).join(", ");
    story.innerHTML = `<i class="swatch" style="background:rgb(${h.value},${h.value},${h.value})"></i><span>The pink point is the same place in both views. In the file it is at <bdi>(${voxel})</bdi>, and this is its color.</span>`;
  } else if (state.built < 1) {
    story.textContent = "The yellow line is the row that is built now. The 3D view shows where in the object it comes from.";
  } else if (state.mode === "files") {
    story.textContent = `Each line of the csv file is one plane, and each plane is one frame of the video. This is plane ${state.plane + 1} of ${state.planes.length}.`;
  } else {
    story.textContent = `The frame is the knife. The part of ${name} in front of it is removed, and everything inside the frame becomes the image.`;
  }
}

/* ---------- controls ---------- */

function sync() {
  for (const b of document.querySelectorAll("[data-object]")) b.setAttribute("aria-pressed", b.dataset.object === state.object);
  for (const b of document.querySelectorAll("[data-shape]")) b.setAttribute("aria-pressed", b.dataset.shape === state.shape);
  for (const b of document.querySelectorAll("[data-turn]")) b.setAttribute("aria-pressed", +b.dataset.turn === Math.round(state.turn) && +b.dataset.tilt === Math.round(state.tilt));
  $("depth").value = state.depth; $("depthOut").textContent = Math.round(state.depth * 100) + "%";
  $("turn").value = state.turn; $("turnOut").textContent = Math.round(state.turn) + "°";
  $("tilt").value = state.tilt; $("tiltOut").textContent = Math.round(state.tilt) + "°";
  for (const b of document.querySelectorAll("[data-mode]")) b.setAttribute("aria-pressed", b.dataset.mode === state.mode);
  for (const b of document.querySelectorAll("[data-device]")) { b.setAttribute("aria-pressed", b.dataset.device === state.device); b.disabled = creating; }
  const comparing = state.mode === "compare";
  $("free").hidden = state.mode !== "free"; $("files").hidden = state.mode !== "files"; $("compare").hidden = !comparing;
  for (const part of document.querySelectorAll(".views, #story, .device")) part.hidden = comparing;
  const planes = state.planes.length;
  $("plane").max = Math.max(planes - 1, 0); $("plane").value = state.plane; $("planeOut").textContent = planes ? `${state.plane + 1} / ${planes}` : "";
  $("plane").disabled = $("browse").disabled = !planes;
  $("createVideo").disabled = !planes || creating;
  $("row").value = state.built; $("rowOut").textContent = Math.round(state.built * 100) + "%";
}

/* Changes the knife. The camera follows only when the cut would turn away from the viewer. */
function cut(change) {
  Object.assign(state, change, { hover: null });
  followKnife(state.turn, state.tilt);
  frame = makeFrame();
  askForSlice();
  sync(); refresh();
}

/* Keeps the camera on the side of the knife from which the cut is visible. */
function followKnife(turn, tilt) {
  if (Math.abs(tilt) < 70) state.camTurn = turn + clamp(wrap(state.camTurn - turn), -58, 58);
  state.camTilt = clamp(state.camTilt, tilt - 50, tilt + 50);
}

function showPlane(index) {
  state.plane = index; state.hover = null; state.built = 1;
  const plane = state.planes[index];
  frame = plane && plane.points ? frameOf(plane) : null;
  if (plane && plane.error) showErrorFrame(plane);
  else if (frame) {
    const n = frame.normal;
    followKnife(Math.atan2(n[0], n[2]) / RAD, Math.asin(clamp(n[1], -1, 1)) / RAD);
    askForSlice();
  } else { slice = null; $("source").textContent = ""; }
  sync(); refresh();
}

function stop() { closeLesson(); cancelAnimationFrame(animation); animation = 0; $("play").textContent = "Slice from end to end"; $("browse").textContent = "Go through the planes"; }

function animate(ms, step, button) {
  stop();
  if (button) button.textContent = "Stop";
  const start = performance.now();
  const tick = (now) => {
    const t = clamp((now - start) / ms, 0, 1);
    step(t);
    if (t < 1) animation = requestAnimationFrame(tick); else stop();
  };
  animation = requestAnimationFrame(tick);
}

function goTo(turn, tilt) {
  const from = { ...state }, dTurn = wrap(turn - from.turn);
  const camTurn = turn + (tilt > 70 ? 0 : -52), camTilt = tilt > 70 ? 48 : tilt * 0.5 + 16, dCam = wrap(camTurn - from.camTurn);
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  animate(still ? 1 : 600, (t) => {
    const k = t * t * (3 - 2 * t);
    state.camTurn = from.camTurn + dCam * k;
    state.camTilt = from.camTilt + (camTilt - from.camTilt) * k;
    cut({ turn: t === 1 ? turn : wrap(from.turn + dTurn * k), tilt: from.tilt + (tilt - from.tilt) * k, depth: from.depth + (0.5 - from.depth) * k });
  });
}

async function choose(name) {
  stop();
  state.object = name;
  $("loading").hidden = false;
  $("loading").textContent = "Loading…";
  for (const b of document.querySelectorAll("[data-object]")) b.setAttribute("aria-pressed", b.dataset.object === name);
  try {
    const loaded = await loadVolume(name);
    if (state.object !== name) return;             // another object was chosen meanwhile
    vol = loaded; slice = null;
    uploadVolume();
    if (state.mode === "files") await usePlanes(await api(`planes/${name}`)); else cut({ depth: 0.5 });
    if (state.mode === "compare") showComparison();
    $("loading").hidden = true;
  } catch (error) {
    console.error(error);
    $("loading").textContent = "The object did not load. Make sure that the server runs: python -m src.server";
  }
}

for (const b of document.querySelectorAll("[data-object]")) b.onclick = () => choose(b.dataset.object);
for (const b of document.querySelectorAll("[data-shape]")) b.onclick = () => { if (vol) { stop(); cut({ shape: b.dataset.shape }); } };
for (const b of document.querySelectorAll("[data-turn]")) b.onclick = () => { if (vol) goTo(+b.dataset.turn, +b.dataset.tilt); };
for (const id of ["depth", "turn", "tilt"]) $(id).oninput = (e) => { if (vol) { stop(); cut({ [id]: +e.target.value }); } };
$("row").oninput = (e) => { if (vol) { stop(); state.built = +e.target.value; state.hover = null; sync(); refresh(); } };
$("play").onclick = () => {
  if (!vol) return;
  if ($("play").textContent === "Stop") return stop();
  state.built = 1;
  animate(7000, (t) => cut({ depth: t < 0.96 ? 1 - t / 0.96 * 0.94 : 0.06 }), $("play"));
};

/* ---------- how the image is built, pixel by pixel ---------- */

/* The same steps as project_plane_to_2d in src/Projection.py, on a grid of 16×16 pixels.
   255 / 15 is a whole number, so each of these pixels is also a pixel of the real image, and has its real color. */
const GRID = 16, PIXELS = GRID * GRID, MIDDLE_GRID = 52;
let lesson = null, lessonFrame = 0;

/* Like np.rint: a half goes to the even number. */
const rint = (n) => { const r = Math.round(n); return Math.abs(n % 1) === 0.5 && r % 2 ? r - 1 : r; };
const inPlace = (numbers, digits) => `(${numbers.map((n) => n.toFixed(digits)).join(", ")})`;

function brightnessAt(row, column, grid = GRID) {
  const { width, height } = slice.canvas;
  return slice.pixels[4 * (Math.round(row / (grid - 1) * (height - 1)) * width + Math.round(column / (grid - 1) * (width - 1)))];
}

/* Everything that the algorithm finds for one pixel. */
function describePixel(index) {
  const row = Math.floor(index / GRID), column = index % GRID, u = column / (GRID - 1), v = row / (GRID - 1);
  const place = add(add(slice.file.origin, slice.file.down, v), slice.file.right, u), voxel = place.map(rint);
  const [a1, a2, b, c] = ["a1", "a2", "b", "c"].map((name) => placeOf(slice.frame[name]));
  const t = (v - a1[1]) / (b[1] - a1[1]), side = (p, q) => p[0] + (q[0] - p[0]) * t, tiny = 1e-6;
  const inFrame = t >= -tiny && t <= 1 + tiny && u >= side(a1, b) - tiny && u <= side(a2, c) + tiny;
  const inVolume = voxel.every((n, i) => n >= 0 && n < vol.size[i] * vol.ratio[i]);
  return { row, column, u, v, place, voxel, inFrame, inVolume, value: brightnessAt(row, column) };
}

async function startLesson() {
  if (!vol) return;
  stop();
  while (asking) await new Promise((resolve) => setTimeout(resolve, 30));      // the image of the last change
  if (!slice || !slice.frame || state.mode !== "free") return;
  state.built = 1; state.hover = null;
  // the first pixel and the first one with a color are shown slowly
  let bright = 1;
  while (bright < PIXELS - 1 && brightnessAt(Math.floor(bright / GRID), bright % GRID) < 60) bright++;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  lesson = { phase: still ? "pixels" : "square", t: 0, index: still ? bright : 0, bright, seen: new Uint8Array(PIXELS), playing: true, single: still, resume: null, last: performance.now() };
  $("lesson").hidden = false;
  sync();
  document.querySelector(".views").scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" });
  runLesson();
}

/* One loop at a time, also when it is stopped and continued quickly. */
function runLesson() { cancelAnimationFrame(lessonFrame); lessonFrame = requestAnimationFrame(lessonTick); }

function closeLesson() {
  if (!lesson) return;
  lesson = null;
  $("lesson").hidden = true;
  refresh();
}

function pixelTime() {
  const { index, bright, single } = lesson;
  if (single) return 2400;
  if (index === 0 || index === bright) return 5200;
  return index > bright && index <= bright + 3 ? 1300 : 28;
}

function lessonTick(now) {
  if (!lesson) return;
  let left = Math.min(now - lesson.last, 100);
  lesson.last = now;
  while (lesson.playing && left > 0) {
    const time = { square: 3600, grid: 4200, pixels: pixelTime(), more: 5000 }[lesson.phase], used = Math.min(left, (1 - lesson.t) * time);
    left -= used;
    lesson.t = left > 0 || used === 0 ? 1 : lesson.t + used / time;
    if (lesson.t < 1) break;
    if (lesson.phase === "pixels") lesson.seen[lesson.index] = 1;
    if (lesson.single) { lesson.single = lesson.playing = false; } else nextPart();
  }
  refresh();
  if (lesson.playing) runLesson();
}

function nextPart() {
  if (lesson.phase === "pixels") {
    lesson.index = lesson.resume ?? lesson.index + 1;                  // after a chosen pixel, back to the one it interrupted
    lesson.resume = null;
    if (lesson.index >= PIXELS) { lesson.index = PIXELS - 1; lesson.phase = "more"; }
  } else lesson.phase = { square: "grid", grid: "pixels", more: "done" }[lesson.phase];
  lesson.t = 0;
  if (lesson.phase === "done") lesson.playing = false;
}

function playLesson(change = {}) {
  const waiting = !lesson.playing;
  Object.assign(lesson, change, { playing: true });
  if (waiting) { lesson.last = performance.now(); runLesson(); }
}

$("scan").onclick = startLesson;
$("lessonAgain").onclick = startLesson;
$("lessonClose").onclick = closeLesson;
$("lessonPlay").onclick = () => { if (lesson.playing) { lesson.playing = false; refresh(); } else playLesson({ single: false }); };
$("lessonNext").onclick = () => {
  if (lesson.phase !== "pixels") Object.assign(lesson, { phase: "pixels", index: 0, t: 0 });
  else { lesson.seen[lesson.index] = 1; nextPart(); }
  if (lesson.phase === "pixels") playLesson({ single: true }); else playLesson();
};

function choosePixel(u, v) {
  const at = (n) => clamp(Math.floor(n * GRID), 0, GRID - 1), done = lesson.phase === "more" || lesson.phase === "done";
  if (done) lesson.seen.fill(1);
  const resume = lesson.resume ?? (done ? PIXELS : lesson.phase === "pixels" ? lesson.index : 0);
  playLesson({ phase: "pixels", index: at(v) * GRID + at(u), t: 0, single: true, resume });
}

/* How many of the four steps of a pixel are shown now. A quick pixel shows all of them. */
const stageNow = () => pixelTime() < 100 ? 4 : Math.min(4, 1 + Math.floor(lesson.t * 4));

function drawArrow(ctx, scale, from, to, color) {
  const angle = Math.atan2(to[1] - from[1], to[0] - from[0]), head = 9 * scale;
  ctx.strokeStyle = ctx.fillStyle = color; ctx.lineWidth = 3 * scale; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(...from); ctx.lineTo(...to); ctx.stroke();
  if (Math.hypot(to[0] - from[0], to[1] - from[1]) < head) return;
  ctx.beginPath(); ctx.moveTo(...to);
  for (const turn of [2.6, -2.6]) ctx.lineTo(to[0] + head * Math.cos(angle + turn), to[1] + head * Math.sin(angle + turn));
  ctx.fill();
}

/* In both views: the square and its two directions, then the grid, then the way to the current pixel.
   In the body the lines meet at the places of the pixels, and in the image they are the borders of the pixels. */
function drawLesson(ctx, scale, place, borders) {
  const { phase, t } = lesson, ease = (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
  if (phase === "more" || phase === "done") return;
  const line = (p, q) => { ctx.beginPath(); ctx.moveTo(...place(...p)); ctx.lineTo(...place(...q)); ctx.stroke(); };
  ctx.strokeStyle = "#ffffff70"; ctx.lineWidth = scale;
  const rows = phase === "square" ? 0 : phase === "grid" ? ease(t * 2.2) : 1, columns = phase === "square" ? 0 : phase === "grid" ? ease(t * 2.2 - 1.1) : 1;
  const count = borders ? GRID : GRID - 1;
  for (let k = 0; k <= count; k++) {
    if (rows) line([0, k / count * rows], [1, k / count * rows]);
    if (columns) line([k / count * columns, 0], [k / count * columns, 1]);
  }
  if (phase !== "pixels") {
    const right = phase === "square" ? ease(t * 3 - 0.3) : 1, down = phase === "square" ? ease(t * 3 - 1.4) : 1;
    if (right) drawArrow(ctx, scale, place(0, 0), place(right, 0), ROW);
    if (down) drawArrow(ctx, scale, place(0, 0), place(0, down), ROW);
    const [x, y] = place(0, 0);
    ctx.beginPath(); ctx.arc(x, y, 5 * scale, 0, 7); ctx.fillStyle = "#fff"; ctx.fill();
    return;
  }
  const pixel = lesson.pixel, slow = pixelTime() > 100, walk = slow ? ease(t * 7) : 1, walk2 = slow ? ease(t * 7 - 0.8) : 1;
  const half = borders ? 0.5 / GRID : 0, u = borders ? pixel.column / GRID + half : pixel.u, v = borders ? pixel.row / GRID + half : pixel.v;
  drawArrow(ctx, scale, place(half, half), place(half, half + (v - half) * walk), ROW);
  if (walk2) drawArrow(ctx, scale, place(half, v), place(half + (u - half) * walk2, v), ROW);
}

function drawLessonImage(ctx, scale, L) {
  const { phase, t } = lesson;
  ctx.fillStyle = "#000"; ctx.fillRect(L.x, L.y, L.w, L.h);
  if (phase === "done" || (phase === "more" && t > 0.6)) return ctx.drawImage(slice.canvas, L.x, L.y, L.w, L.h);
  const grid = phase === "more" && t > 0.25 ? MIDDLE_GRID : GRID, x = (k) => Math.round(L.x + k / grid * L.w), y = (k) => Math.round(L.y + k / grid * L.h);
  for (let row = 0; row < grid; row++) for (let column = 0; column < grid; column++) {
    if (phase !== "more" && !lesson.seen[row * grid + column]) continue;
    const value = brightnessAt(row, column, grid);
    ctx.fillStyle = `rgb(${value},${value},${value})`;
    ctx.fillRect(x(column), y(row), x(column + 1) - x(column), y(row + 1) - y(row));
  }
  drawLesson(ctx, scale, (u, v) => [L.x + u * L.w, L.y + v * L.h], true);
  if (phase !== "pixels") return;
  const { row, column } = lesson.pixel;
  ctx.strokeStyle = PIXEL; ctx.lineWidth = 3 * scale;
  ctx.strokeRect(x(column), y(row), x(column + 1) - x(column), y(row + 1) - y(row));
}

/* The color moves from its place in the body to its pixel in the image, above both views. */
function drawBeam(bodyPlace, L) {
  const canvas = $("beam"), scale = fit(canvas), ctx = canvas.getContext("2d"), base = canvas.getBoundingClientRect();
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!lesson || lesson.phase !== "pixels") return;
  const { u, v, row, column, value } = lesson.pixel, stage = stageNow();
  const inside = (view, [x, y]) => { const box = view.getBoundingClientRect(); return [x + (box.left - base.left) * scale, y + (box.top - base.top) * scale]; };
  const from = inside($("overlay"), bodyPlace(pointAt(u, v))), to = inside($("slice"), [L.x + (column + 0.5) / GRID * L.w, L.y + (row + 0.5) / GRID * L.h]);
  ctx.beginPath(); ctx.arc(...from, 6 * scale, 0, 7); ctx.fillStyle = PIXEL; ctx.fill();
  ctx.strokeStyle = "#fff"; ctx.lineWidth = 2 * scale; ctx.stroke();
  if (stage < 4) return;
  const t = pixelTime() < 100 || !lesson.playing ? 1 : clamp((lesson.t - 0.75) * 5, 0, 1), k = t * t * (3 - 2 * t), size = 22 * scale;
  ctx.setLineDash([2 * scale, 6 * scale]); ctx.strokeStyle = PIXEL;
  ctx.beginPath(); ctx.moveTo(...from); ctx.lineTo(...to); ctx.stroke(); ctx.setLineDash([]);
  if (t === 1) return;
  const x = from[0] + (to[0] - from[0]) * k, y = from[1] + (to[1] - from[1]) * k;
  ctx.fillStyle = `rgb(${value},${value},${value})`; ctx.fillRect(x - size / 2, y - size / 2, size, size);
  ctx.strokeRect(x - size / 2, y - size / 2, size, size);
}

/* The voxels around the place, on the two axes that the image follows most. The colors around come from the 3D model. */
function drawZoom({ place, voxel, value, inVolume }, chosen) {
  const canvas = $("lessonZoom"), ctx = canvas.getContext("2d"), cells = 5, w = canvas.width / cells;
  const normal = cross(slice.file.right, slice.file.down).map(Math.abs), skip = normal.indexOf(Math.max(...normal));
  const [across, along] = [2, 1, 0].filter((axis) => axis !== skip);
  ctx.fillStyle = "#0c1422"; ctx.fillRect(0, 0, canvas.width, canvas.height);
  for (let j = 0; j < cells; j++) for (let i = 0; i < cells; i++) {
    const near = [...voxel];
    near[across] += i - 2; near[along] += j - 2;
    const p = near.map((n, axis) => Math.round((n - (vol.ratio[axis] - 1) / 2) / vol.ratio[axis]));
    if (p.some((n, axis) => n < 0 || n >= vol.size[axis])) continue;
    const shade = i === 2 && j === 2 && inVolume && lesson.pixel.inFrame ? value : vol.data[p[0] + vol.size[0] * (p[1] + vol.size[1] * p[2])];
    ctx.fillStyle = `rgb(${shade},${shade},${shade})`;
    ctx.fillRect(i * w + 1, j * w + 1, w - 2, w - 2);
  }
  if (chosen) { ctx.strokeStyle = PIXEL; ctx.lineWidth = 5; ctx.strokeRect(2 * w, 2 * w, w, w); }
  ctx.beginPath(); ctx.arc((2.5 + place[across] - voxel[across]) * w, (2.5 + place[along] - voxel[along]) * w, 6, 0, 7);
  ctx.fillStyle = ROW; ctx.fill(); ctx.strokeStyle = "#000"; ctx.lineWidth = 2; ctx.stroke();
}

function showLesson() {
  const { phase, playing, pixel } = lesson, on = phase === "pixels", stage = on ? stageNow() : 0;
  $("lessonPlay").textContent = playing ? "Pause" : "Continue"; $("lessonPlay").disabled = phase === "done";
  $("lessonNext").disabled = phase === "more" || phase === "done";
  $("lessonCount").textContent = on ? `Pixel ${lesson.index + 1} of ${PIXELS}` : "";
  $("stages").className = on ? "" : "idle";
  [...$("stages").children].forEach((item, i) => { item.className = i < stage ? "on" : ""; });
  if (!on) return;
  const { row, column, place, voxel, inFrame, inVolume, value } = pixel, visible = inFrame && inVolume;
  $("lessonSteps").textContent = `The corner, then ${row} down and ${column} to the right`;
  $("lessonPlace").textContent = inPlace(place, 1);
  $("lessonVoxel").textContent = inPlace(voxel, 0);
  drawZoom(pixel, stage > 1);
  $("lessonFrame").textContent = inFrame ? "✓ Inside the frame" : "✗ Outside the frame";
  $("lessonVolume").textContent = inVolume ? "✓ Inside the volume" : "✗ Outside the volume";
  $("lessonColor").style.background = `rgb(${value},${value},${value})`;
  $("lessonValue").textContent = visible ? `Brightness ${value} of 255` : "Stays black";
}

function lessonStory() {
  return {
    square: "First, find the square around the frame: one corner, one direction to the right and one direction down.",
    grid: "Lay a grid on it. Each point of the grid is one pixel of the image. Here there are only 16×16 points, so that you can see them. The code uses 256×256.",
    pixels: "Every pixel takes the same four steps. Click any pixel in the image to see where it comes from.",
    more: "Exactly the same steps, with more points: 52×52, and then 256×256.",
    done: "This is the full image. We went pixel by pixel to understand it, but NumPy and the GPU compute all the pixels together, without a loop.",
  }[lesson.phase];
}

/* ---------- from files to a video ---------- */

let creating = false;

async function api(path, body, fileName = "") {
  const response = await fetch(`/api/${path}`, body === undefined ? {} : { method: "POST", body, headers: { "X-File-Name": encodeURIComponent(fileName) } });
  const answer = await response.json();
  if (!response.ok) throw new Error(answer.error);
  return answer;
}

function showError(text) { $("fileError").textContent = text; $("fileError").hidden = !text; }

function usePlanes({ name, planes }) {
  state.planes = planes;
  const reach = Math.max(vol.size2, ...planes.flatMap((plane) => plane.points || []).map((p) => 1.37 * Math.hypot(...fromFile(p))));
  state.reach = Math.min(reach, 2.2 * vol.size2);        // one camera distance for the whole video
  $("nrrdName").textContent = state.object === "custom" ? $("custom").textContent : { head: "MRHead_1.nrrd", croissant: "croissant.nrrd", cake: "biscuit_cake.nrrd" }[state.object];
  $("csvName").textContent = name || "No file chosen";
  if (!creating) { $("result").hidden = $("download").hidden = true; describeVideo(); }
  showPlane(0);
}

function describeVideo() {
  const n = state.planes.length;
  $("videoText").hidden = false;
  $("videoText").textContent = n ? `The code will compute ${n} frames, write them to an mp4 file and measure how long it took.` : "A csv file is needed first.";
}

async function openFile(input, action) {
  const file = input.files[0];
  input.value = "";                                      // the same file can be opened again
  if (!file) return;
  stop(); showError(""); race = null;                    // the last comparison was of other files
  try { await action(file); } catch (error) { showError(`${file.name}: ${error.message}`); }
  $("loading").hidden = true;
}

$("openNrrd").onclick = () => $("nrrdFile").click();
$("openCsv").onclick = () => $("csvFile").click();
$("nrrdFile").onchange = (e) => openFile(e.target, async (file) => {
  $("loading").textContent = "Reading the file and preparing the view…"; $("loading").hidden = false;
  volumes.custom = await api("nrrd", file);
  $("custom").textContent = file.name; $("custom").hidden = false;
  await choose("custom");
});
$("csvFile").onchange = (e) => openFile(e.target, async (file) => usePlanes(await api(`csv/${state.object}`, file, file.name)));

$("plane").oninput = (e) => { stop(); showPlane(+e.target.value); };
$("browse").onclick = () => {
  if ($("browse").textContent === "Stop") return stop();
  const last = state.planes.length - 1;
  animate(last / 30 * 1000, (t) => showPlane(Math.round(t * last)), $("browse"));
};

$("createVideo").onclick = async () => {
  stop(); showError("");
  creating = true; sync();
  $("result").hidden = $("download").hidden = true;
  $("progress").hidden = false; $("progress").value = 0; $("videoText").hidden = false;
  try {
    let video = await api(`video/${state.object}`, state.device);
    while (video.state === "running") {
      $("progress").value = video.done / video.total;
      $("videoText").textContent = `Frame ${video.done} of ${video.total}`;
      await new Promise((resolve) => setTimeout(resolve, 250));
      video = await api("video");
    }
    if (video.state !== "done") throw new Error(video.error);
    showResult(video);
  } catch (error) { showError(error.message); describeVideo(); }
  $("progress").hidden = true;
  creating = false; sync();
};

function showResult(video) {
  const parts = [["Computing the slices", video.projection], ["Brightness", video.normalization], ["Writing the video", video.writing]];
  $("videoText").hidden = true; $("result").hidden = $("download").hidden = false;
  $("fps").textContent = Math.round(video.fps);
  $("summary").textContent = `${video.frames} frames in ${video.seconds.toFixed(2)} seconds, on the ${video.device === "CPU" ? "CPU" : "GPU"}. The assignment requires 30, and 100 is desired.` + (video.blank ? ` Black frames, because their plane misses the object: ${video.blank}.` : "") + (video.errors ? ` Error frames, of planes that are not valid: ${video.errors}.` : "");
  [...$("parts").children].forEach((bar, i) => { bar.style.flexGrow = parts[i][1]; });
  $("legend").innerHTML = parts.map(([name, time]) => `<li>${name}: ${Math.round(time / video.seconds * 100)}%</li>`).join("");
}

for (const b of document.querySelectorAll("[data-device]")) b.onclick = () => {
  if (b.dataset.device === state.device) return;
  stop();
  state.device = b.dataset.device;
  sync();
  if (frame) askForSlice();
};

for (const b of document.querySelectorAll("[data-mode]")) b.onclick = async () => {
  if (!vol || b.dataset.mode === state.mode) return;
  stop();
  state.mode = b.dataset.mode;
  sync();
  if (state.mode === "free") return cut({});
  if (state.mode === "compare") return showComparison();
  try { usePlanes(await api(`planes/${state.object}`)); } catch (error) { showError(error.message); }
};

/* ---------- the CPU and the GPU side by side ---------- */

let race = null, measuring = false, slow = 5, size = 256;    // race: the measured times of both, and the image with all the frames

function lockComparison(locked) {
  for (const b of [$("measure"), ...document.querySelectorAll("[data-size]")]) b.disabled = locked;
}

function resetComparison() {
  if (measuring) return;
  $("verdict").textContent = "Exactly the same slices are computed twice: once on the CPU and once on the GPU.";
  $("compareText").textContent = "Each side runs 3 times as a separate program, one after the other, so that they do not disturb each other. They are shown together only after the measurement."
    + { 256: "", 512: " At this size the measurement takes about half a minute to a minute.", 1024: " At this size the measurement takes about a minute, and uses up to 100 planes from the whole file." }[size];
  $("replay").hidden = $("speeds").hidden = $("noGpu").hidden = true;
  $("gpuName").textContent = ""; $("compareError").hidden = true;
  for (const side of ["cpu", "gpu"]) {
    $(side + "Frame").getContext("2d").clearRect(0, 0, 256, 256);
    $(side + "Bar").style.width = 0; $(side + "Count").textContent = ""; $(side + "Finish").hidden = true;
  }
}

$("measure").onclick = async () => {
  if (measuring) return;
  stop(); resetComparison(); race = null;
  measuring = true; lockComparison(true);
  $("loader").hidden = false; $("compareProgress").value = 0;
  try {
    let answer = await api(`compare/${state.object}`, String(size));
    while (answer.state === "running") {
      $("compareProgress").value = answer.done / answer.total;
      const line = `Measuring the ${answer.device === "cpu" ? "CPU" : "GPU"}: run ${answer.done + 1} of ${answer.total}`;
      if ($("verdict").textContent !== line) $("verdict").textContent = line;
      await new Promise((resolve) => setTimeout(resolve, 250));
      answer = await api("compare");
    }
    if (answer.state !== "done") throw new Error(answer.error);
    const image = new Image();
    image.src = "/api/compare.jpg?" + Date.now();
    await image.decode();
    measuring = false; $("loader").hidden = true;
    race = { ...answer, image };
    if (state.mode === "compare") showComparison();
  } catch (error) {
    measuring = false; resetComparison();
    $("compareError").textContent = error.message; $("compareError").hidden = false;
  }
  lockComparison(false); $("loader").hidden = true;
};

/* Shows the last measurement if it is of this object, and otherwise an empty screen. */
function showComparison() {
  for (const b of document.querySelectorAll("[data-size]")) b.setAttribute("aria-pressed", +b.dataset.size === size);
  if (measuring) return;
  if (race && race.volume === state.object && race.size === size) { describeRace(); playRace(); } else resetComparison();
}

function describeRace() {
  const { cpu, gpu } = race;
  const runs = (side) => `<bdi dir="ltr">${side.all_fps.join(", ")}</bdi>`;
  $("compareText").innerHTML = `<bdi>${race.csv}</bdi>, ${cpu.times.length} frames of ${race.size}×${race.size}. The time includes computing, brightness and writing the video. The middle run is shown.`
    + ` Frames per second in all the runs: CPU ${runs(cpu)}` + (gpu ? `; GPU ${runs(gpu)}. Not included: preparing the GPU once, ${gpu.setup.toFixed(1)} seconds.` : ".");
  $("gpuName").textContent = gpu ? gpu.device : "";
  $("noGpu").hidden = Boolean(gpu);
  $("noGpu").textContent = gpu ? "" : "No GPU that can be used was found, so only the CPU was measured.";
  $("replay").hidden = $("speeds").hidden = false;
}

/* The last number of frames that were ready at this second. */
function readyAt(times, second) {
  let low = 0, high = times.length;
  while (low < high) { const middle = (low + high) >> 1; if (times[middle] <= second) low = middle + 1; else high = middle; }
  return low;
}

/* The strip of a side: slices from the whole video, in order. The bar uncovers it from the left to the right. */
function drawStrips() {
  if (!race || state.mode !== "compare") return;
  const { columns, size } = race.sheet, scale = window.devicePixelRatio || 1;
  for (const side of ["cpu", "gpu"]) {
    if (!race[side]) continue;
    const canvas = $(side + "Strip"), { clientWidth, clientHeight } = canvas.closest(".track"), n = race[side].times.length;
    canvas.style.width = clientWidth + "px";
    canvas.width = Math.round(clientWidth * scale); canvas.height = Math.round(clientHeight * scale);
    const ctx = canvas.getContext("2d"), count = Math.max(1, Math.round(clientWidth / clientHeight)), wide = canvas.width / count;
    ctx.imageSmoothingQuality = "high";
    for (let k = 0; k < count; k++) {
      const i = Math.floor((k + 0.5) / count * n);
      ctx.drawImage(race.image, (i % columns) * size, Math.floor(i / columns) * size, size, size, k * wide, 0, wide - scale, canvas.height);
    }
  }
}

/* The photo finish: when one side is done, a line stays where the other side was at that moment. */
function showFinish(second) {
  if (!race.gpu) return;
  const end = (side) => race[side].times.at(-1), first = end("gpu") <= end("cpu") ? "gpu" : "cpu", other = first === "gpu" ? "cpu" : "gpu";
  const { times } = race[other], done = readyAt(times, end(first)), place = done / times.length, mark = $(other + "Finish");
  $(first + "Finish").hidden = true;
  mark.hidden = false;                               // it takes its place from the start, so that nothing jumps
  mark.style.visibility = second < end(first) ? "hidden" : "visible";
  mark.style.setProperty("--place", place * 100 + "%");
  mark.classList.toggle("late", place > 0.5);
  const text = other === "cpu" ? `When the GPU finished, the CPU was here: ${done} of ${times.length}` : `When the CPU finished, the GPU was here: ${done} of ${times.length}`;
  if (mark.textContent !== text) mark.textContent = text;
}

function showRace(second) {
  const { columns, size } = race.sheet;
  for (const side of ["cpu", "gpu"]) {
    if (!race[side]) continue;
    const { times, fps } = race[side], n = times.length, done = readyAt(times, second), ctx = $(side + "Frame").getContext("2d");
    if (done) ctx.drawImage(race.image, ((done - 1) % columns) * size, Math.floor((done - 1) / columns) * size, size, size, 0, 0, 256, 256);
    else ctx.clearRect(0, 0, 256, 256);
    $(side + "Bar").style.width = done / n * 100 + "%";
    $(side + "Count").innerHTML = done === n ? `<b>Finished in ${times[n - 1].toFixed(2)} seconds</b>, ${Math.round(fps)} frames per second`
      : `${done} of ${n} slices, ${second.toFixed(2)} seconds`;
  }
  showFinish(second);
}

function playRace() {
  if (!race) return;
  for (const b of document.querySelectorAll("[data-speed]")) b.setAttribute("aria-pressed", +b.dataset.speed === slow);
  drawStrips();
  const last = Math.max(...["cpu", "gpu"].map((side) => race[side] ? race[side].times.at(-1) : 0));
  $("verdict").textContent = slow === 1 ? "Shown in real time." : `Shown ${slow}× slower. The seconds on the screen are the real ones.`;
  animate(last * slow * 1000, (t) => { showRace(t * last); if (t === 1) showVerdict(); });
}

function showVerdict() {
  if (!race.gpu) { $("verdict").textContent = `The CPU reaches ${Math.round(race.cpu.fps)} frames per second.`; return; }
  const ratio = race.cpu.seconds / race.gpu.seconds;
  $("verdict").innerHTML = `<b>The ${ratio >= 1 ? "GPU" : "CPU"} was ${Math.max(ratio, 1 / ratio).toFixed(1)}× faster.</b> ${race.same_video ? "The two videos are identical." : "Note: the videos are not identical."}`;
}

$("replay").onclick = playRace;
for (const b of document.querySelectorAll("[data-size]")) b.onclick = () => {
  if (+b.dataset.size === size) return;
  stop();
  size = +b.dataset.size;
  slow = size === 256 ? 5 : 1;                           // a large image takes long enough to be seen in real time
  showComparison();
};
for (const b of document.querySelectorAll("[data-speed]")) b.onclick = () => { slow = +b.dataset.speed; playRace(); };

let drag = null;
$("overlay").onpointerdown = (e) => { drag = [e.clientX, e.clientY]; $("overlay").setPointerCapture(e.pointerId); $("hint").style.opacity = 0; };
$("overlay").onpointermove = (e) => {
  if (!drag) return;
  state.camTurn = wrap(state.camTurn - (e.clientX - drag[0]) * 0.5);
  state.camTilt = clamp(state.camTilt + (e.clientY - drag[1]) * 0.5, -89, 89);
  drag = [e.clientX, e.clientY];
  refresh();
};
$("overlay").onpointerup = $("overlay").onpointercancel = () => { drag = null; };

$("slice").onpointermove = $("slice").onpointerdown = (e) => {
  if (!slice || !slice.frame || animation) return;
  const scale = window.devicePixelRatio || 1, L = sliceLayout(), { width, height } = slice.canvas;
  const u = (e.offsetX * scale - L.x) / L.w, v = (e.offsetY * scale - L.y) / L.h;
  if (lesson) {
    if (e.type === "pointerdown" && u >= 0 && u <= 1 && v >= 0 && v <= 1) choosePixel(u, v);
    return;
  }
  state.hover = null;
  if (u >= 0 && u <= 1 && v >= 0 && v <= state.built) {
    const pixel = Math.round(v * (height - 1)) * width + Math.round(u * (width - 1));
    state.hover = { point: pointAt(u, v), value: slice.pixels[4 * pixel] };
  }
  refresh();
};
$("slice").onpointerleave = () => { state.hover = null; refresh(); };
new ResizeObserver(refresh).observe($("bodyView"));
new ResizeObserver(drawStrips).observe($("cpuStrip").closest(".track"));

if (gl) setupGL(); else $("hint").textContent = "This browser does not support the 3D view. The slice still works.";
choose("head");
