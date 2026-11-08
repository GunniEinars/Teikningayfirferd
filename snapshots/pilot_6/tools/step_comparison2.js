(async () => {
  const p = window.__p6;
  const close = document.querySelector('.modal button[title="Loka"]');
  if (close) close.click();
  await p.sleep(700);
  const rows = [...document.querySelectorAll(".comparison-row[data-comparison-id]")];
  if (rows.length < 2) throw new Error("expected at least two comparison rows");
  rows[1].click();
  await p.sleep(2500);
  const modal = document.querySelector(".modal, [role=dialog]");
  if (!modal) throw new Error("comparison modal did not open");
  const next = modal.querySelector('button[title="Næsta staðsetning"]');
  let markerStepOk = false;
  if (next) {
    next.click();
    await p.sleep(700);
    markerStepOk = true;
  }
  const cls = new Set();
  modal.querySelectorAll("*").forEach((el) => {
    if (typeof el.className === "string") {
      el.className.split(/\s+/).forEach((c) => {
        if (c.startsWith("pdf-")) cls.add(c);
      });
    }
  });
  return {
    title: (modal.querySelector("h2") || {}).innerText || null,
    tail: modal.innerText.slice(-900),
    markerStepOk,
    pdfClasses: [...cls].sort(),
    canvases: [...modal.querySelectorAll("canvas")].map((c) => ({ w: c.width, h: c.height })),
  };
})()
