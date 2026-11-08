(async () => {
  const p = window.__p6;
  const setValue = (el, value) => {
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
    setter.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const card = (prefix) =>
    [...document.querySelectorAll(".pilot-card")].find((c) => (c.innerText || "").includes(prefix));
  const btn = (scope, text) =>
    [...scope.querySelectorAll("button")].find((b) => (b.innerText || "").trim() === text);

  // Reviewer identity: explicitly self-declared, synthetic harness.
  setValue(document.querySelector('input[placeholder="Hlutverk"]'), "Synthetic harness");
  setValue(document.querySelector('input[placeholder="Nafn eða auðkenni"]'), "PILOT-6 automated acceptance");
  setValue(document.querySelector('input[placeholder="Lotuheiti (valfrjálst)"]'), "pilot6-synthetic");
  await p.sleep(400);

  const log = [];

  // Q1: save a draft (partial work must remain recoverable).
  {
    const c = card("G5-Q1 ·");
    const tas = [...c.querySelectorAll("textarea")];
    setValue(tas[0], "Synthetic draft: source callout and target view relationship needs qualified review.");
    setValue(tas[1], "Synthetic rationale for draft recovery verification.");
    setValue(tas[2], "Synthetic note about missing evidence.");
    await p.sleep(200);
    btn(card("G5-Q1 ·"), "Vista drög").click();
    await p.sleep(2500);
    log.push({ step: "Q1 draft", text: card("G5-Q1 ·").innerText.slice(0, 260) });
  }

  // Q2: record a decision, then correct it with an explicit supersession reason.
  {
    const c = card("G5-Q2 ·");
    const tas = [...c.querySelectorAll("textarea")];
    setValue(tas[0], "Synthetic interpretation: U1 marks a printed element dimension, not a confirmed physical instance.");
    setValue(tas[1], "Synthetic rationale for the initial valid decision.");
    setValue(tas[2], "Synthetic missing-evidence note.");
    await p.sleep(200);
    btn(c, "Rétt").click();
    await p.sleep(500);
    btn(card("G5-Q2 ·"), "Vista ákvörðun").click();
    await p.sleep(2500);
    log.push({ step: "Q2 decision", text: card("G5-Q2 ·").innerText.slice(0, 320) });
  }
  {
    const c = card("G5-Q2 ·");
    const correct = btn(c, "Leiðrétta fyrri ákvörðun");
    if (correct) {
      correct.click();
      await p.sleep(500);
    }
    const c2 = card("G5-Q2 ·");
    const tas = [...c2.querySelectorAll("textarea")];
    // A correction reason field is added first when correcting.
    setValue(tas[0], "Synthetic correction: the first decision was recorded by the test harness and is now superseded.");
    const interpretation = tas.find((t) => (t.placeholder || "").includes("Raunveruleg"));
    if (interpretation) {
      setValue(interpretation, "Synthetic corrected interpretation: evidence supports a type-level orientation value only.");
    }
    const rationale = tas.find((t) => (t.placeholder || "").includes("Röksemd"));
    if (rationale) setValue(rationale, "Synthetic corrected rationale with a different engineering conclusion.");
    btn(card("G5-Q2 ·"), "Rangt").click();
    await p.sleep(500);
    btn(card("G5-Q2 ·"), "Vista ákvörðun").click();
    await p.sleep(2500);
    log.push({ step: "Q2 correction", text: card("G5-Q2 ·").innerText.slice(0, 700) });
  }

  // Q3: another draft that must survive an application restart.
  {
    const c = card("G5-Q3 ·");
    const tas = [...c.querySelectorAll("textarea")];
    setValue(tas[0], "Synthetic Q3 draft text that must survive an application restart.");
    setValue(tas[1], "Synthetic Q3 draft rationale that must survive a restart.");
    setValue(tas[2], "Synthetic Q3 missing evidence.");
    await p.sleep(200);
    btn(card("G5-Q3 ·"), "Vista drög").click();
    await p.sleep(2500);
    log.push({ step: "Q3 draft", text: card("G5-Q3 ·").innerText.slice(0, 260) });
  }

  return {
    log,
    progress: document.body.innerText.slice(
      document.body.innerText.indexOf("Framvinda"),
      document.body.innerText.indexOf("Framvinda") + 500,
    ),
  };
})()
