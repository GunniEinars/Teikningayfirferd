(async () => {
  const p = window.__p6;
  const row = document.querySelector(".comparison-row[data-comparison-id]");
  if (!row) throw new Error("no comparison row");
  row.click();
  await p.sleep(3000);
  const modal = document.querySelector(".modal, [role=dialog]");
  const canvases = [...document.querySelectorAll("canvas")].map((c) => ({
    width: c.width,
    height: c.height,
    cls: c.className,
  }));
  return {
    modalText: modal ? modal.innerText.slice(0, 3000) : null,
    canvases,
    bodyTail: document.body.innerText.slice(-3000),
  };
})()
