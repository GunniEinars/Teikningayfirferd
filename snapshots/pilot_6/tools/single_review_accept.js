(async () => {
  const p = window.__p6;
  p.clickText("button", "Staðfesta sem raunverulega athugasemd");
  await p.sleep(400);
  const ta = [...document.querySelectorAll("textarea")].find((t) => t.offsetParent !== null);
  if (ta) {
    const setter = Object.getOwnPropertyDescriptor(
      window.HTMLTextAreaElement.prototype,
      "value",
    ).set;
    setter.call(ta, "PILOT-6 frozen-app acceptance: deterministic R-H1 inquiry accepted for workflow verification.");
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }
  await p.sleep(200);
  p.clickText("button", "Vista yfirferð");
  await p.waitFor(
    () => !document.body.innerText.includes("Engin yfirferð hefur verið skráð fyrir þessa athugasemd."),
    15000,
    "review save",
  );
  await p.sleep(800);
  return {
    tail: document.body.innerText.slice(-1600),
    hasAccepted: document.body.innerText.includes("Samþykkt") || document.body.innerText.includes("Staðfest"),
  };
})()
