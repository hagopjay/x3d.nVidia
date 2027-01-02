// Click every pin of radio-street-canyon.x3d in X_ITE and report which map each click shows. node click_masts.mjs SCENE OUT_DIR (run from a folder whose node_modules has playwright and x_ite)
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const { chromium } = createRequire(path.join(process.cwd(), "noop.js"))("playwright"), scene = path.resolve(process.argv[2]), out = path.resolve(process.argv[3]);
const s=http.createServer((q,r)=>{const u=q.url; if(u=="/"){r.writeHead(200,{"Content-Type":"text/html"});return r.end('<link rel="icon" href="data:,"><script src="/x/x_ite.min.js"></script><style>body{margin:0}x3d-canvas{width:960px;height:600px;display:block}</style><x3d-canvas id=c contextMenu=false splashScreen=false notifications=false></x3d-canvas>')} const f=u.startsWith("/x/")?path.join("node_modules/x_ite/dist",path.normalize(u.slice(2))):scene; fs.readFile(f,(e,b)=>{r.writeHead(e?404:200,{"Content-Type":/js$/.test(u)?"text/javascript":"model/x3d+xml"});r.end(e?"":b)})});
await new Promise(r=>s.listen(0,r)); const b=await chromium.launch({executablePath:process.env.CHROME||"/usr/bin/google-chrome",args:["--use-angle=swiftshader","--enable-unsafe-swiftshader"]});
const p=await b.newPage({viewport:{width:960,height:600}}), errs=[]; p.on("console",m=>{if(m.type()!="info"&&m.type()!="log"&&!/GL Driver|GPU stall/.test(m.text()))errs.push(m.text().slice(0,300))}); p.on("pageerror",e=>errs.push(String(e)));
await p.goto("http://127.0.0.1:"+s.address().port+"/");
await p.evaluate(async()=>{window.B=document.getElementById("c").browser; await B.loadURL(new X3D.MFString("/radio-street-canyon.x3d"))}); await p.waitForTimeout(2500);
await p.screenshot({path:path.join(out,"r0.png")});
const which=()=>p.evaluate(()=>B.currentScene.getNamedNode("Maps").whichChoice), seen={};
// where each mast's head is on screen: fixed by the first viewpoint, so scan for it
const pts=[[168,151],[300,151],[480,151],[573,151],[667,151],[390,151]]; for(const [x,y] of pts){ await p.mouse.move(x,y); await p.waitForTimeout(150); await p.mouse.down(); await p.waitForTimeout(100); await p.mouse.up(); await p.waitForTimeout(150); const w=await which(); (seen[w]??=[x,y]); }
console.log(JSON.stringify({xite:await p.evaluate(()=>B.version),chrome:b.version(),clicks:pts.length,maps_shown:Object.keys(seen).length,errors:errs}));
if(seen[0]){await p.mouse.move(...seen[0]);await p.mouse.down();await p.mouse.up();await p.waitForTimeout(600);await p.screenshot({path:path.join(out,"r1.png")});}
await p.evaluate(()=>{B.changeViewpoint("Standing in the street")}).catch(()=>{}); await p.evaluate(()=>{B.nextViewpoint()}); await p.waitForTimeout(2500); await p.screenshot({path:path.join(out,"r2.png")});
await b.close(); s.close();
