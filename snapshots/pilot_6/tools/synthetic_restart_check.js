(async () => {
  const p = window.__p6;
  p.clickText("button", "Þátttökumat");
  await p.sleep(3000);
  const q3 = [...document.querySelectorAll(".pilot-card")].find((c) => c.innerText.includes("G5-Q3 ·"));
  const q2 = [...document.querySelectorAll(".pilot-card")].find((c) => c.innerText.includes("G5-Q2 ·"));
  const t1 = [...document.querySelectorAll(".pilot-card")].find((c) => c.innerText.includes("G5-T1"));
  const q3Values = q3 ? [...q3.querySelectorAll("textarea")].map((t) => t.value) : [];
  return {
    q3HasDraft: q3 ? q3.innerText.includes("Drög") : false,
    q3DraftTextSurvived: q3Values.some((v) => v.includes("must survive an application restart")),
    q2CorrectionSurvived: q2 ? q2.innerText.includes("Ákvörðun skráð: Rangt") : false,
    t1TrialSurvived: t1 ? t1.innerText.includes("Mæling skráð") : false,
    syntheticBadge: document.body.innerText.includes("Synthetic/test hamur"),
  };
})()
