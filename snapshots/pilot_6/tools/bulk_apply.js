(async () => {
  const p = window.__p6;
  p.clickText("button", "Frekari rannsókn");
  await p.sleep(700);
  const modal = document.querySelector(".modal, [role=dialog]");
  if (!modal) throw new Error("bulk confirmation did not open");
  const ta = [...modal.querySelectorAll("textarea")].find((t) => t.offsetParent !== null);
  if (ta) {
    const setter = Object.getOwnPropertyDescriptor(
      window.HTMLTextAreaElement.prototype,
      "value",
    ).set;
    setter.call(ta, "PILOT-6 frozen-app bulk acceptance: deferred for further investigation.");
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }
  await p.sleep(200);
  p.clickText("button", "Framkvæma á 1");
  await p.waitFor(
    () => document.body.innerText.includes("Útgáfa yfirferðar: 2"),
    20000,
    "bulk review save (version 2)",
  );
  await p.sleep(900);
  const text = document.body.innerText;
  return {
    version2: text.includes("Útgáfa yfirferðar: 2"),
    deferred: text.includes("Þarfnast frekari rannsóknar"),
    bulkNote: text.includes("PILOT-6 frozen-app bulk acceptance"),
    tail: text.slice(-1200),
  };
})()
