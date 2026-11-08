(async () => {
  const p = window.__p6;
  const buttons = [...document.querySelectorAll("button")].filter(
    (b) => p.visible(b) && (b.innerText || "").trim() === "Opna gögn",
  );
  if (buttons.length !== 6) throw new Error(`expected 6 evidence buttons, found ${buttons.length}`);
  const results = [];
  for (let i = 0; i < buttons.length; i += 1) {
    buttons[i].click();
    await p.sleep(2800);
    const modal = document.querySelector(".modal, [role=dialog]");
    if (!modal) {
      results.push({ index: i, error: "modal did not open" });
      continue;
    }
    const text = modal.innerText;
    const overlays = [...modal.querySelectorAll(".pdf-overlay")].map((o) => ({
      children: o.childElementCount,
      html: o.innerHTML.slice(0, 200),
    }));
    const canvases = [...modal.querySelectorAll("canvas")].map((c) => ({ w: c.width, h: c.height }));
    const reveal = [...modal.querySelectorAll("button")].find((b) =>
      (b.innerText || "").includes("Sýna túlkun kerfisins"),
    );
    const hasInterpretationWarning = text.includes("Þetta er túlkun greiningarvélarinnar");
    const record = {
      index: i,
      title: (modal.querySelector("h2") || {}).innerText || null,
      paneTitles: [...modal.querySelectorAll("*")]
        .filter((el) => /^(Uppruni|Mark):/.test((el.innerText || "").trim()))
        .map((el) => (el.innerText || "").trim())
        .slice(0, 4),
      evidenceAvailableText: text.includes("Gögn tiltæk"),
      hasRevealButton: Boolean(reveal),
      interpretationVisibleBeforeReveal: hasInterpretationWarning,
      canvases,
      overlays,
    };
    if (i === 0 && reveal) {
      reveal.click();
      await p.sleep(2500);
      record.afterRevealHasWarning = modal.innerText.includes("Þetta er túlkun greiningarvélarinnar");
      record.afterRevealText = modal.innerText.slice(-900);
    }
    const close = modal.querySelector('button[title="Loka"]');
    if (close) close.click();
    await p.sleep(700);
    results.push(record);
  }
  return { results, bodyTail: document.body.innerText.slice(-600) };
})()
