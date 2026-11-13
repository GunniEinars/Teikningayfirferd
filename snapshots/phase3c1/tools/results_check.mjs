import { createRequire } from "node:module";
import { writeFileSync } from "node:fs";
const require = createRequire("file:///C:/Users/goe/Build/Formatting/Yfirfer%C3%B0%20teikninga%20n%C3%BAmera%20sni%C3%B0a/desktop/package.json");
const pw = require("C:/Users/goe/AppData/Local/Programs/Antigravity/resources/app/node_modules/playwright-core");
const endpoint = "http://127.0.0.1:9351";
const outPath = process.argv[2];
const browser = await pw.chromium.connectOverCDP(endpoint);
const page = browser.contexts().flatMap(c=>c.pages()).find(p=>p.url().startsWith("http://127.0.0.1:1420")||p.url().startsWith("http://tauri.localhost"));
if(!page) throw new Error("app target not found");
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));
await page.evaluate(() => {
  const b=[...document.querySelectorAll(".nav-item")].find(el=>(el.textContent||"").trim().includes("Niðurstöður"));
  if(b) b.click();
});
await page.waitForSelector("#findings-section", { timeout: 60000 });
await sleep(800);
await page.evaluate(() => {
  const b=[...document.querySelectorAll("#findings-section button")].find(el=>(el.textContent||"").includes("Sýna öll tilvik"));
  if(b) b.click();
});
await sleep(800);
const info = await page.evaluate(() => {
  const rows=[...document.querySelectorAll("#findings-section tr[data-finding-key]")];
  return {
    view: location.href,
    keys: rows.map(r=>r.dataset.findingKey),
    rows: rows.map(r=>({key:r.dataset.findingKey, badges:[...r.querySelectorAll(".badge")].map(b=>(b.textContent||"").trim()), text:(r.textContent||"").trim().slice(0,200)})),
  };
});
writeFileSync(outPath, JSON.stringify(info,null,2),"utf8");
console.log(JSON.stringify({keys:info.keys, accepted:info.rows.find(r=>r.key==="phase3_finding:5"), deferred:info.rows.find(r=>r.key==="phase3_finding:6")},null,2));
await browser.close();
