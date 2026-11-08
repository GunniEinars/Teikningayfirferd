(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const visible = (el) => !!(el && el.offsetParent !== null);
  const text = (el) => (el && (el.innerText || el.textContent || "")).trim();
  const out = [];
  for (let n = 1; n <= 6; n += 1) {
    const id = `G5-Q${n}`;
    const cards = [...document.querySelectorAll(".card")].filter((c) => visible(c) && text(c).startsWith(id));
    if (cards.length !== 1) { out.push({ id, error: `cards=${cards.length}` }); continue; }
    const card = cards[0];
    const btn = [...card.querySelectorAll("button")].find((b) => visible(b) && text(b).includes("Opna gögn"));
    if (!btn) { out.push({ id, error: "no evidence button" }); continue; }
    btn.click();
    await sleep(600);
    const modal = document.querySelector(".modal, [role=dialog]");
    if (!modal) { out.push({ id, error: "no modal" }); continue; }
    // Wait until the source pane has finished rendering (stage width set) or 8 s.
    let waited = 0;
    while (waited < 8000) {
      const stages = [...modal.querySelectorAll(".pdf-stage")].map((s) => s.style.width);
      if (stages.some((w) => w && w !== "0px")) break;
      await sleep(250);
      waited += 250;
    }
    await sleep(700);
    const overlays = [...modal.querySelectorAll(".pdf-overlay")].map((o) => ({
      children: o.childElementCount,
      boxes: [...o.querySelectorAll(".evidence-box")].map((b) => ({ left: b.style.left, top: b.style.top, width: b.style.width, height: b.style.height })),
      markers: [...o.querySelectorAll(".evidence-marker")].length,
    }));
    const canvases = [...modal.querySelectorAll("canvas")].map((c) => `${c.width}x${c.height}`);
    const paneTitles = [...modal.querySelectorAll(".pdf-toolbar")].map((p) => text(p).split("\n")[0]);
    out.push({ id, canvases, paneTitles, overlays, waited });
    const close = modal.querySelector('button[title="Loka"]');
    if (close) close.click();
    await sleep(600);
  }
  return out;
})()
