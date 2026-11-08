(async () => {
  const p = window.__p6;
  const setValue = (el, value) => {
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
    setter.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const card = () => [...document.querySelectorAll(".pilot-card")].find((c) => c.innerText.includes("G5-Q3 ·"));
  const tas = [...card().querySelectorAll("textarea")];
  setValue(tas[0], "Synthetic Q3 draft text that must survive an application restart.");
  setValue(tas[1], "Synthetic Q3 draft rationale that must survive a restart.");
  setValue(tas[2], "Synthetic Q3 missing evidence.");
  await p.sleep(300);
  [...card().querySelectorAll("button")].find((b) => (b.innerText || "").trim() === "Vista drög").click();
  await p.sleep(2800);
  return { cardText: card().innerText.slice(0, 500) };
})()
