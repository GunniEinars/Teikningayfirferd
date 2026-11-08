(async () => {
  const p = window.__p6;
  const setValue = (el, value) => {
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
    setter.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const card = () => [...document.querySelectorAll(".pilot-card")].find((c) => c.innerText.includes("G5-Q2 ·"));
  const btn = (scope, text) =>
    [...scope.querySelectorAll("button")].find((b) => (b.innerText || "").trim() === text);

  let c = card();
  let tas = [...c.querySelectorAll("textarea")];
  setValue(tas[0], "Synthetic correction: the initial harness decision is superseded by a corrected engineering judgement.");
  setValue(tas[1], "Synthetic corrected interpretation: evidence supports a type-level orientation value only, not a physical instance.");
  setValue(tas[2], "Synthetic corrected rationale with a different engineering conclusion.");
  await p.sleep(300);
  btn(card(), "Rangt").click();
  await p.sleep(600);
  const save = btn(card(), "Vista leiðréttingu");
  if (!save) throw new Error("correction save button not found");
  save.click();
  await p.waitFor(
    () => (card() || {}).innerText.includes("Ákvörðun skráð: Rangt"),
    20000,
    "Q2 correction save",
  );
  await p.sleep(800);
  return {
    cardText: card().innerText.slice(-1200),
    hasSupersedeText: card().innerText.includes("Leysir af hólmi") || card().innerText.includes("Rangt"),
  };
})()
