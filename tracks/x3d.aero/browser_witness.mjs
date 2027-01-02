// Opens the wind scenes in X_ITE in headless Chrome, clicks every key, drags the slice, and writes what happened.
// node browser_witness.mjs X_ITE_DIST SCENES_DIR OUT.json [chrome]     (run from a folder whose node_modules has playwright; WebGL runs in software, so speeds here say nothing about a graphics card)
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const { chromium } = createRequire(path.join(process.cwd(), "noop.js"))("playwright");
const [dist, scenes, out, chrome = "/usr/bin/google-chrome"] = process.argv.slice(2), W = 960, H = 600;
const server = http.createServer((q, r) => {
  const u = q.url; if (u === "/") { r.writeHead(200, { "Content-Type": "text/html" }); return r.end(`<link rel="icon" href="data:,"><script src="/x/x_ite.min.js"></script><style>body{margin:0}x3d-canvas{width:${W}px;height:${H}px;display:block}</style><x3d-canvas id=c contextMenu=false splashScreen=false notifications=false></x3d-canvas>`); }
  fs.readFile(u.startsWith("/x/") ? dist + u.slice(2) : scenes + u, (e, b) => { r.writeHead(e ? 404 : 200, { "Content-Type": /js$/.test(u) ? "text/javascript" : "model/x3d+xml" }); r.end(e ? "" : b); });
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const b = await chromium.launch({ executablePath: chrome, args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] }), result = { browser: "headless Chrome, SwiftShader", scenes: {} };
// where a point of the scene lands on screen, from the viewpoint's own numbers
const project = (p, v) => { const [x, y, z, a] = v.orientation, d = p.map((c, i) => c - v.position[i]), s = Math.sin(-a), c = Math.cos(-a), k = x * d[0] + y * d[1] + z * d[2], cr = [y * d[2] - z * d[1], z * d[0] - x * d[2], x * d[1] - y * d[0]], q = d.map((e, i) => e * c + cr[i] * s + [x, y, z][i] * k * (1 - c)), f = H / 2 / Math.tan(v.fov / 2); return [W / 2 + q[0] / -q[2] * f, H / 2 - q[1] / -q[2] * f]; };
const SHAPES = [0, 1, 2, 3, 4], X = i => -3.2 + 1.6 * i;
for (const [file, script, readout, row] of [["wind-tunnel", "Tunnel", "Numbers", 3.0], ["wind-forces", "Forces", "CarShape", 3.0], ["wind-wake", "Wake", "Wakes", 3.0]]) {
  const p = await b.newPage({ viewport: { width: W, height: H } }), errors = [], rec = { clicks: {}, errors }; p.setDefaultTimeout(60000);
  p.on("console", m => ["error", "warning"].includes(m.type()) && !/GL Driver|GPU stall/.test(m.text()) && errors.push(m.text().slice(0, 200))); p.on("pageerror", e => errors.push(String(e).slice(0, 200)));
  await p.goto(`http://127.0.0.1:${server.address().port}/`);
  await p.evaluate(async f => { window.B = document.getElementById("c").browser; window.N = n => B.currentScene.getNamedNode(n); await B.loadURL(new X3D.MFString("/" + f + ".x3d")); B.viewpointTransition = "TELEPORT"; }, file);
  const name = file === "wind-tunnel" ? "V3" : file === "wind-wake" ? "V2" : "V1", v = await p.evaluate(n => { const q = N(n); q.set_bind = true; return { position: [...Array(3).keys()].map(i => q.position[i]), orientation: [...Array(4).keys()].map(i => q.orientation[i]), fov: q.fieldOfView }; }, name);
  await p.waitForTimeout(1500);
  const click = async at => { await p.mouse.move(...project(at, v)); await p.waitForTimeout(400); await p.mouse.down(); await p.waitForTimeout(250); await p.mouse.up(); await p.waitForTimeout(700); };
  for (const i of [4, 3, 2, 1, 0]) { await click([X(i), 0.04, row]); rec.clicks["shape " + i] = (await p.evaluate(n => N(n).whichChoice, readout)) === i; }
  if (script === "Tunnel") {
    const on = () => p.evaluate(() => [N("BodyLook").whichChoice === 0, N("Streams").whichChoice >= 0, N("Slices").whichChoice >= 0]);
    for (const i of SHAPES.slice(0, 3)) { const was = (await on())[i]; await click([-1.6 + 1.6 * i, 0.04, 3.55]); rec.clicks["layer " + i] = (await on())[i] !== was; }
    const at = await p.evaluate(() => N("Handle").translation.x), z = 2.5, a = project([at, 0.16, z], v), e = project([-3, 0.16, z], v), from = await p.evaluate(() => N("Slices").whichChoice);
    await p.mouse.move(...a); await p.waitForTimeout(400); await p.mouse.down(); for (let i = 1; i <= 8; i++) { await p.mouse.move(a[0] + (e[0] - a[0]) * i / 8, a[1]); await p.waitForTimeout(150); } await p.mouse.up(); await p.waitForTimeout(600);
    const [x, slice] = await p.evaluate(() => [N("Handle").translation.x, N("Slices").whichChoice]); rec.drag = { handle_x: x, wanted_x: -3, slice_before: from, slice_after: slice, ok: Math.abs(x + 3) < 0.15 && slice - from === Math.round((2.6 - x) / 0.2) };
  }
  if (script === "Wake") { await click([-4.8, 0.04, row]); rec.clicks["live swirls"] = (await p.evaluate(() => N("Live").whichChoice)) === 0; const seen = new Set(); for (let i = 0; i < 8; i++) { seen.add(await p.evaluate(() => N("Frames").whichChoice)); await p.waitForTimeout(260); } rec.moments_seen_in_2s = seen.size; }
  rec.ok = Object.values(rec.clicks).every(Boolean) && !errors.length && (rec.drag?.ok ?? true) && (rec.moments_seen_in_2s ?? 9) > 3; result.scenes[file] = rec; await p.close();
}
result.ok = Object.values(result.scenes).every(s => s.ok); fs.writeFileSync(out, JSON.stringify(result, null, 1) + "\n"); console.log(JSON.stringify(result)); await b.close(); server.close(); process.exit(result.ok ? 0 : 1);
