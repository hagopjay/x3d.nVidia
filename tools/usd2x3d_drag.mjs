// Drag the joints of usd2x3d documents in X_ITE with a real pointer, and report what moved.
//   node tools/usd2x3d_drag.mjs --xite node_modules/x_ite/dist --out frames a.x3d b.x3d ...
// The view is held still (navigation off, demo clock off). For each scene: load it, find where each drag sensor's geometry is on screen by probing a grid of points with a press and a
// short drag, and read the joints back. One JSON line per scene. Run from a folder whose node_modules has playwright.
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const { chromium } = createRequire(path.join(process.cwd(), "noop.js"))("playwright");
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args.splice(i, 2)[1] : d; };
const xite = path.resolve(opt("--xite", "node_modules/x_ite/dist")), out = path.resolve(opt("--out", "frames")), grid = +opt("--grid", "7");
fs.mkdirSync(out, { recursive: true });
const W = 480, H = 340, types = { ".js": "text/javascript", ".mjs": "text/javascript", ".x3d": "model/x3d+xml", ".png": "image/png", ".css": "text/css", ".jpg": "image/jpeg", ".wasm": "application/wasm" };
let dir = ".";
const server = http.createServer((q, r) => {
  const u = decodeURIComponent(new URL(q.url, "http://x").pathname);
  if (u === "/") { r.writeHead(200, { "Content-Type": "text/html" }); return r.end(`<!doctype html><html><head><link rel="icon" href="data:,"><script src="/x_ite/x_ite.min.js"></script>
<style>html,body{margin:0;background:#000;overflow:hidden}x3d-canvas{width:${W}px;height:${H}px;display:block}</style></head>
<body><x3d-canvas id="c" contextMenu="false" notifications="false" timings="false" splashScreen="false" antialiased="false"></x3d-canvas></body></html>`); }
  const f = u.startsWith("/x_ite/") ? path.join(xite, u.slice(7)) : path.join(dir, path.basename(path.dirname(u)) + "/" + path.basename(u));
  fs.readFile(fs.existsSync(f) ? f : path.join(dir, path.basename(u)), (e, b) => { r.writeHead(e ? 404 : 200, { "Content-Type": types[path.extname(u)] || "application/octet-stream" }); r.end(e ? "" : /\.x3d$/.test(u) ? String(b).replace(/&quot;EXAMINE&quot; &quot;ANY&quot;/, "&quot;NONE&quot;").replace(/<TimeSensor DEF="DemoClock"/, '<TimeSensor DEF="DemoClock" enabled="false"') : b); });
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const b = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
for (const scene of args) {
  dir = path.dirname(path.resolve(scene));
  const page = await b.newPage({ viewport: { width: W, height: H } }), errors = [];
  page.on("pageerror", (e) => errors.push(String(e))); page.on("console", (m) => { if (["error", "warning"].includes(m.type())) errors.push(m.text().slice(0, 200)); });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const joints = await page.evaluate(async (u) => {
    const B = document.getElementById("c").browser; await B.loadURL(new X3D.MFString(u)); window.B = B;
    window.read = () => Object.fromEntries([...B.currentScene.namedNodes].filter((n) => /^J_/.test(n.getNodeName())).map((n) => [n.getNodeName(), [(a => a > Math.PI ? a - 2 * Math.PI : a < -Math.PI ? a + 2 * Math.PI : a)(n.rotation.angle * Math.sign(n.rotation.y || 1)), n.translation.x]]));
    return window.read();
  }, "/" + path.basename(scene));
  await page.waitForTimeout(1200);
  const name = path.basename(scene, ".x3d");
  await page.screenshot({ path: path.join(out, name + "-rest.png") });
  const moved = {};
  for (let i = 1; i < grid; i++) for (let k = 1; k < grid; k++) for (const d of [1, -1]) {
    const x = (W * i) / grid, y = (H * k) / grid, was = await page.evaluate(() => read());
    await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + 14 * d, y + 9 * d); await page.mouse.move(x + 32 * d, y + 24 * d);
    await page.waitForTimeout(40);
    const now = await page.evaluate(() => read()); await page.mouse.up();
    for (const n in now) for (const c of [0, 1]) if (Math.abs(now[n][c] - was[n][c]) > 1e-4) (moved[n] ??= []).push(+now[n][c].toFixed(5));
  }
  await page.waitForTimeout(200);
  await page.screenshot({ path: path.join(out, name + "-dragged.png") });
  const version = await page.evaluate(() => B.version);
  console.log(JSON.stringify({ scene: name, xite: version, joints: Object.keys(joints).length, moved: Object.fromEntries(Object.entries(moved).map(([n, v]) => [n, [Math.min(...v), Math.max(...v)]])), errors: [...new Set(errors)].filter((e) => !/GPU stall|GL Driver/.test(e)) }));
  await page.close();
}
await b.close(); server.close();
