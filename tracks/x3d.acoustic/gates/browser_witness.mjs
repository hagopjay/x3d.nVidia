// AC-04, browser half: play each scene in X_ITE and write what reached the speakers as raw float32 stereo, interleaved.
//   node browser_witness.mjs --xite node_modules/x_ite/dist --out DIR a.x3d b.x3d ...
// Run from a folder whose node_modules has playwright. The recorder is an AudioWorklet fed by every connection into AudioContext.destination. One JSON line per scene.
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const { chromium } = createRequire(path.join(process.cwd(), "noop.js"))("playwright");
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args.splice(i, 2)[1] : d; };
const xite = path.resolve(opt("--xite", "node_modules/x_ite/dist")), out = path.resolve(opt("--out", "recordings")), secs = +opt("--seconds", "4"), fs_ = 48000;
fs.mkdirSync(out, { recursive: true });
const types = { ".js": "text/javascript", ".x3d": "model/x3d+xml", ".css": "text/css", ".png": "image/png" };
let dir = ".";
const server = http.createServer((q, r) => {
  const u = decodeURIComponent(new URL(q.url, "http://x").pathname);
  if (u === "/") { r.writeHead(200, { "Content-Type": "text/html" }); return r.end(`<!doctype html><html><head><link rel="icon" href="data:,"></head><body></body></html>`); }
  const f = u.startsWith("/x_ite/") ? path.join(xite, path.normalize(u.slice(6))) : path.join(dir, path.basename(u));
  fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { "Content-Type": types[path.extname(u)] || "application/octet-stream" }); r.end(e ? "" : b); });
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const b = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--autoplay-policy=no-user-gesture-required"] });
for (const scene of args) {
  dir = path.dirname(path.resolve(scene));
  const page = await b.newPage({ viewport: { width: 200, height: 150 } }), log = [];
  page.on("pageerror", (e) => log.push(String(e))); page.on("console", (m) => { if (["error", "warning"].includes(m.type())) log.push(m.text().slice(0, 200)); });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const r = await page.evaluate(async ({ url, secs, rate }) => {
    const Real = window.AudioContext, ctx = new Real({ sampleRate: rate });
    const code = `registerProcessor("tape", class extends AudioWorkletProcessor { process (i) { const c = i [0]; this .port .postMessage (c .length ? [c [0] .slice (), (c [1] ?? c [0]) .slice ()] : null); return true; } })`;
    await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([code], { type: "text/javascript" })));
    const tape = new AudioWorkletNode(ctx, "tape", { numberOfOutputs: 1, channelCount: 2, channelCountMode: "explicit" }), blocks = [];
    tape.port.onmessage = (e) => blocks.push(e.data);
    const connect = AudioNode.prototype.connect;
    connect.call(tape, ctx.destination);                       // keeps the worklet pulled; it writes silence
    AudioNode.prototype.connect = function (to, ...rest) { if (to === ctx.destination) connect.call(this, tape); return connect.call(this, to, ...rest); };
    window.AudioContext = function () { return ctx; };         // X_ITE makes its context itself: hand it this one
    await new Promise((ok, no) => { const s = document.createElement("script"); s.src = "/x_ite/x_ite.min.js"; s.onload = ok; s.onerror = no; document.head.append(s); });
    const c = document.createElement("x3d-canvas"); c.style.cssText = "width:200px;height:150px;display:block"; document.body.append(c);
    const B = c.browser; await B.loadURL(new X3D.MFString(url));
    await new Promise((ok) => setTimeout(ok, 3000));            // the 1 s response has filled and the panner has settled
    blocks.length = 0;
    while (blocks.length * 128 < secs * rate) await new Promise((ok) => setTimeout(ok, 50));
    const n = Math.floor(secs * rate / 128), a = new Float32Array(n * 256);
    for (let k = 0; k < n; k++) if (blocks[k]) for (let i = 0; i < 128; i++) { a[2 * (k * 128 + i)] = blocks[k][0][i]; a[2 * (k * 128 + i) + 1] = blocks[k][1][i]; }
    const u8 = new Uint8Array(a.buffer); let s = ""; for (let i = 0; i < u8.length; i += 32768) s += String.fromCharCode(...u8.subarray(i, i + 32768));
    return { xite: B.version, state: ctx.state, rate: ctx.sampleRate, peak: a.reduce((m, v) => Math.max(m, Math.abs(v)), 0), b64: btoa(s) };
  }, { url: "/" + path.basename(scene), secs, rate: fs_ });
  const name = path.basename(scene, ".x3d");
  fs.writeFileSync(path.join(out, name + ".f32"), Buffer.from(r.b64, "base64")); delete r.b64;
  console.log(JSON.stringify({ scene: name, ...r, chrome: b.version(), log: [...new Set(log)].filter((e) => !/GPU stall|GL Driver/.test(e)) }));
  await page.close();
}
await b.close(); server.close();
