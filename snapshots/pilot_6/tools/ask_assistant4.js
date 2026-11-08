(async () => {
  const p = window.__p6;
  const setValue = (el, value) => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    setter.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const answer = () => {
    const boxes = [...document.querySelectorAll(".callout.info")].filter((c) =>
      (c.innerText || "").includes("Svar"),
    );
    return boxes.length ? boxes[boxes.length - 1].innerText : null;
  };
  const ask = async (question) => {
    const input = document.querySelector('input[placeholder="Skrifaðu spurningu…"]');
    if (!input) throw new Error("assistant input not found");
    setValue(input, question);
    await p.sleep(400);
    await p.waitFor(() => {
      const b = p.byText("button", "Spyrja");
      return Boolean(b && !b.disabled);
    }, 15000, "Spyrja enabled");
    const before = answer();
    p.clickText("button", "Spyrja");
    await p.waitFor(() => {
      const a = answer();
      return Boolean(a && a !== before);
    }, 30000, question);
    await p.sleep(600);
    return answer();
  };
  const a2 = await ask("Hvað fannst í yfirferðinni?");
  const a3 = await ask("Hvaða teikningatilvísanir eru óleystar og hvers vegna?");
  return { a2, a3 };
})()
