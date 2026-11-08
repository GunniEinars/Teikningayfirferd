(async () => {
  const p = window.__p6;
  const btn = [...document.querySelectorAll("button")].find(
    (b) => p.visible(b) && (b.innerText || "").trim() === "Flytja út samantekt",
  );
  if (!btn) throw new Error("export button not found");
  btn.click();
  await p.sleep(3000);
  return {
    bodyTail: document.body.innerText.slice(-1400),
    modals: [...document.querySelectorAll(".modal, [role=dialog]")].map((m) => m.innerText.slice(0, 500)),
  };
})()
