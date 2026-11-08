(async () => {
  const p = window.__p6;
  const before = document.body.innerText;
  const btn = [...document.querySelectorAll("button")].find(
    (b) => p.visible(b) && (b.innerText || "").trim() === "Sýna túlkun kerfisins",
  );
  if (!btn) throw new Error("reveal button not found");
  btn.click();
  await p.sleep(3000);
  const after = document.body.innerText;
  const start = after.indexOf("Þetta er túlkun greiningarvélarinnar");
  return {
    warningBefore: before.includes("Þetta er túlkun greiningarvélarinnar"),
    warningAfter: start >= 0,
    section: start >= 0 ? after.slice(start, start + 1800) : after.slice(0, 1200),
  };
})()
