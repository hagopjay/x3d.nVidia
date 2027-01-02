// AC-05: how much faster than real time Chrome runs N parallel ConvolverNodes, by impulse-response length. node rtf.mjs --out receipt.json
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import { createRequire } from "node:module";
const { chromium } = createRequire(path.join(process.cwd(), "noop.js"))("playwright");
const i = process.argv.indexOf("--out"), out = i > 0 ? process.argv[i + 1] : null, SAFETY = 4;
const b = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome" }), page = await b.newPage();
const rows = [];
for (const ir of [0.5, 2, 6]) for (const nodes of [1, 2, 8]) {
  const runs = await page.evaluate(async ({ ir, nodes }) => {
    const fs = 48000, secs = 10, noise = () => Math.random() * 2 - 1, got = [];
    for (let k = 0; k < 3; k++) {
      const ctx = new OfflineAudioContext(2, fs * secs, fs), dry = ctx.createBuffer(1, fs * secs, fs), src = ctx.createBufferSource();
      dry.getChannelData(0).forEach((_, n, a) => { a[n] = noise(); }); src.buffer = dry;
      for (let n = 0; n < nodes; n++) {
        const h = ctx.createBuffer(1, ir * fs, fs), c = ctx.createConvolver();
        h.getChannelData(0).forEach((_, m, a) => { a[m] = noise() * Math.exp(-6.9078 * m / (0.6 * fs)); });
        c.normalize = false; c.buffer = h; src.connect(c); c.connect(ctx.destination);
      }
      src.start(); const t0 = performance.now(); await ctx.startRendering(); got.push(secs / ((performance.now() - t0) / 1000));
    }
    return got.sort((a, b) => a - b);
  }, { ir, nodes });
  rows.push({ ir_s: ir, convolvers: nodes, rtf_median: +runs[1].toFixed(1), rtf_min: +runs[0].toFixed(1), pass: runs[0] >= SAFETY });
}
const r = { what: "ConvolverNode real-time factor, OfflineAudioContext, 10 s of noise, 3 runs each", safety_factor: SAFETY, rows, chrome: b.version(), host: { cpu: os.cpus()[0].model, cores: os.cpus().length } };
console.log(JSON.stringify(r, null, 1)); if (out) fs.writeFileSync(out, JSON.stringify(r, null, 1));
await b.close();
