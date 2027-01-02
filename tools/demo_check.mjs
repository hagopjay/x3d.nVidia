// Opens the gallery and every demo the way GitHub Pages serves them (under /x3d.nVidia/), clicks a little, notes errors and missing files.
// node tools/demo_check.mjs [OUT.json] [--pictures]     run from a folder whose node_modules has playwright. --pictures also renews demos/pictures/
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module"; import { fileURLToPath } from "node:url";
const { chromium } = createRequire(path.join(process.cwd(), "noop.js"))("playwright"), root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), base = "/x3d.nVidia/";
const out = process.argv.slice(2).find(a => !a.startsWith("--")), pictures = process.argv.includes("--pictures"), only = process.env.ONLY?.split(",");
const list = JSON.parse(fs.readFileSync(path.join(root, "demos/demos.json"))).demos, type = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".wasm": "application/wasm", ".x3d": "model/x3d+xml" };
const server = http.createServer((q, r) => { let u = decodeURIComponent(q.url.split("?")[0]); if (!u.startsWith(base)) { r.writeHead(404); return r.end(); } u = path.normalize(u.slice(base.length)) || "index.html"; if (u === "." || u.endsWith("/")) u = path.join(u, "index.html");
  fs.readFile(path.join(root, u), (e, b) => { r.writeHead(e ? 404 : 200, { "Content-Type": type[path.extname(u)] || "application/octet-stream" }); r.end(e ? "" : b); }); });
await new Promise(r => server.listen(0, "127.0.0.1", r)); const site = `http://127.0.0.1:${server.address().port}${base}`;
const b = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] }), result = { what: "every demo opened as GitHub Pages serves it", browser: "Chrome " + b.version() + ", SwiftShader", pages: {} };
async function visit(name, url, work) {
  const p = await b.newPage({ viewport: { width: 1280, height: 900 } }), errors = [], rec = { errors }; p.setDefaultTimeout(60000);
  p.on("response", r => r.status() >= 400 && errors.push(r.status() + " " + r.url().replace(site, ""))); p.on("pageerror", e => errors.push(String(e).slice(0, 200)));
  p.on("console", m => m.type() === "error" && !/fonts\.g|Failed to load resource/.test(m.text() + m.location().url) && errors.push(m.text().slice(0, 200)));
  try { await p.goto(site + url); await work(p, rec); } catch (e) { errors.push(String(e).slice(0, 300)); } rec.ok = !errors.length && Object.values(rec).every(v => v !== false); result.pages[name] = rec; await p.close();
}
const ready = p => p.waitForFunction(() => document.getElementById("note").textContent === "", null, { timeout: 60000 });
for (const d of list) if (!only || only.includes(d.id)) await visit(d.id, d.page || "demos/view.html?d=" + d.id, async (p, rec) => {
  await ready(p); await p.waitForTimeout(d.id === "beads" ? 9000 : 2500);
  const shot = p.locator(".stage"); if (pictures) { await shot.screenshot({ path: path.join(root, d.picture), type: "jpeg", quality: 82 }); }
  rec.back_link = await p.evaluate(() => new URL(document.querySelector(".back").href).pathname) === base;
  rec.nodes = await p.evaluate(() => document.getElementById("view").browser.currentScene.rootNodes.length);
  const more = d.page ? [] : await p.locator("#scene:not([hidden]) button").all(); for (const m of more.slice(1)) { await m.click(); await ready(p); } rec.scenes_opened = d.page ? 1 : Math.max(1, more.length);
  if (d.parts) { const s = await shot.boundingBox(); await p.mouse.move(s.x + s.width * .5, s.y + s.height * .52); await p.waitForTimeout(500); await p.mouse.down(); await p.waitForTimeout(250); await p.mouse.up(); await p.waitForTimeout(600); rec.clicked_part = (await p.locator("#card").innerText()).replace(/\s+/g, " "); rec.part_named = /Part /.test(rec.clicked_part); }
});
if (!only || only.includes("gallery")) await visit("gallery", "", async (p, rec) => { await p.waitForSelector("#rest .demo"); rec.cards = await p.locator(".demo").count(); rec.all_listed = rec.cards === list.length; rec.links_work = (await Promise.all((await p.locator(".demo").evaluateAll(a => a.map(e => e.href))).map(async h => (await fetch(h)).ok))).every(Boolean);
  rec.pictures = await p.evaluate(async () => { const i = [...document.images]; i.forEach(x => x.loading = "eager"); await Promise.all(i.map(x => x.decode().catch(() => 0))); return i.every(x => x.naturalWidth > 0); });
  if (process.env.SHOT) { await p.screenshot({ path: process.env.SHOT, fullPage: true }); await p.setViewportSize({ width: 390, height: 844 }); await p.screenshot({ path: process.env.SHOT.replace(".png", "-phone.png"), fullPage: true }); rec.phone_fits = await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth); } });
result.ok = Object.values(result.pages).every(r => r.ok); if (out) fs.writeFileSync(out, JSON.stringify(result, null, 1) + "\n"); console.log(JSON.stringify(result, null, 1)); await b.close(); server.close(); process.exit(result.ok ? 0 : 1);
