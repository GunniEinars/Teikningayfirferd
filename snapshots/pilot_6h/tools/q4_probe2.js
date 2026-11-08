(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const visible = (el) => !!(el && el.offsetParent !== null);
  const text = (el) => (el && (el.innerText || el.textContent || "")).trim();

  const cards = [...document.querySelectorAll(".card")].filter((c) => visible(c) && /^G5-Q[1-6]/.test(text(c)));
  const summary = cards.map((c) => ({ head: text(c).slice(0, 120), hasButton: [...c.querySelectorAll("button")].some((b) => text(b).includes("Opna gögn")) }));
  const q4 = cards.find((c) => text(c).startsWith("G5-Q4"));
  if (!q4) throw new Error("Q4 card not found; cards=" + JSON.stringify(summary));
  const btn = [...q4.querySelectorAll("button")].find((b) => visible(b) && text(b).includes("Opna gögn"));
  if (!btn) throw new Error("Q4 evidence button not found");
  const cardText = text(q4).slice(0, 1200);
  btn.click();
  await sleep(500);
  const modal = document.querySelector(".modal, [role=dialog]");
  if (!modal) throw new Error("modal did not open");
  await sleep(4500);
  const overlays = [...modal.querySelectorAll(".pdf-overlay")].map((o) => ({
    children: o.childElementCount,
    boxes: [...o.querySelectorAll(".evidence-box")].map((b) => ({ left: b.style.left, top: b.style.top, width: b.style.width, height: b.style.height })),
    markers: [...o.querySelectorAll(".evidence-marker")].map((m) => ({ left: m.style.left, top: m.style.top })),
  }));
  const canvases = [...modal.querySelectorAll("canvas")].map((c) => ({ w: c.width, h: c.height }));
  const panes = [...modal.querySelectorAll(".pdf-viewer")].map((p) => ({
    title: text(p.querySelector(".pdf-toolbar")),
    placeholderHidden: p.querySelector(".pdf-placeholder")?.hasAttribute("hidden"),
  }));
  const modalText = text(modal).slice(0, 1500);
  const close = modal.querySelector('button[title="Loka"]');
  if (close) close.click();
  await sleep(500);
  return { cards: summary, cardText, modalText, canvases, panes, overlays };
})()
