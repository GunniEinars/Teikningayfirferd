(async () => {
  const p = window.__p6;
  const selects = [...document.querySelectorAll("select")].filter((s) => s.offsetParent !== null);
  const projectSelect = selects.find((s) =>
    [...s.options].some((o) => (o.textContent || "").includes("G4H Isolation Control")),
  );
  if (!projectSelect) throw new Error("project selector not found");
  const set = (value) => {
    projectSelect.value = value;
    projectSelect.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const a = [...projectSelect.options].find((o) => (o.textContent || "").includes("G4H Authority Audit")).value;
  const b = [...projectSelect.options].find((o) => (o.textContent || "").includes("G4H Isolation Control")).value;
  set(b);
  await p.sleep(1800);
  const bText = document.body.innerText;
  set(a);
  await p.sleep(1800);
  const aText = document.body.innerText;
  return {
    switchedToControl: bText.includes("Verkefni: G4H Isolation Control"),
    controlHasNoRun: bText.includes("Engin greining") || bText.includes("Hefja heildaryfirferð"),
    switchedBack: aText.includes("Verkefni: G4H Authority Audit"),
    reviewVersionStill2: aText.includes("Útgáfa yfirferðar: 2"),
  };
})()
