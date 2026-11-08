(async () => {
  const p = window.__p6;
  const card = () => [...document.querySelectorAll(".pilot-card")].find((c) => c.innerText.includes("Mæling handvirk — G5-T1"));
  const btn = (scope, text) =>
    [...scope.querySelectorAll("button")].find((b) => (b.innerText || "").trim() === text);
  const setValue = (el, value) => {
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype
      : el.tagName === "SELECT" ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
    setter.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };

  let c = card();
  const ack = c.querySelector('input[type="checkbox"]');
  if (ack && !ack.checked) ack.click();
  await p.sleep(200);
  btn(card(), "Byrja mælingu").click();
  await p.sleep(2800);
  const stop = btn(card(), "Stöðva mælingu");
  if (!stop) throw new Error("timer did not start");
  stop.click();
  await p.sleep(600);

  c = card();
  const nums = [...c.querySelectorAll('input[type="number"]')];
  setValue(nums[0], "12");
  setValue(nums[1], "5");
  setValue(nums[2], "3");
  const sels = [...c.querySelectorAll("select")];
  setValue(sels[0], "valid");
  setValue(sels[1], "correct");
  setValue(sels[2], "yes");
  const comments = c.querySelector("textarea");
  setValue(comments, "Synthetic timed trial recorded by the PILOT-6 acceptance harness.");
  await p.sleep(400);
  btn(card(), "Vista mælingu").click();
  await p.waitFor(
    () => (card() || {}).innerText.includes("Mæling skráð") || (card() || {}).innerText.includes("Mæling vistuð"),
    20000,
    "trial save",
  );
  await p.sleep(800);
  return { cardText: card().innerText.slice(-1100) };
})()
