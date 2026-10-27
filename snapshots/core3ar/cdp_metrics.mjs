// Set a CSS viewport on the real Tauri/WebView2 page, evaluate, screenshot.
// usage: node cdp_metrics.mjs <port> <width> <height> "<expression>" <screenshot.png>
const port = process.argv[2] || "9333";
const width = Number(process.argv[3] || 1180);
const height = Number(process.argv[4] || 720);
const expr = process.argv[5] || "document.body.innerText";
const shotPath = process.argv[6] || null;

const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
const target = list.find((t) => t.type === "page") || list[0];
if (!target) {
  console.error("no CDP page target");
  process.exit(2);
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0;
const pending = new Map();
ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
};
await new Promise((resolve, reject) => {
  ws.onopen = resolve;
  ws.onerror = reject;
});
function send(method, params = {}) {
  const requestId = ++id;
  return new Promise((resolve) => {
    pending.set(requestId, resolve);
    ws.send(JSON.stringify({ id: requestId, method, params }));
  });
}
await send("Emulation.setDeviceMetricsOverride", {
  width,
  height,
  deviceScaleFactor: 1,
  mobile: false,
});
await new Promise((r) => setTimeout(r, 700));
const evaluated = await send("Runtime.evaluate", {
  expression: expr,
  awaitPromise: true,
  returnByValue: true,
  userGesture: true,
});
if (evaluated.result?.exceptionDetails) {
  console.error(JSON.stringify(evaluated.result.exceptionDetails));
  process.exit(3);
}
const result = evaluated.result?.result?.value;
if (shotPath) {
  await new Promise((r) => setTimeout(r, 500));
  const shot = await send("Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: false,
  });
  if (!shot.result?.data) {
    console.error(JSON.stringify(shot));
    process.exit(4);
  }
  const fs = await import("node:fs");
  fs.writeFileSync(shotPath, Buffer.from(shot.result.data, "base64"));
}
await send("Emulation.clearDeviceMetricsOverride", {});
console.log(JSON.stringify({ result, viewport: { width, height } }));
ws.close();
