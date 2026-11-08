(async () => {
  const p = window.__p6;
  p.clickText("button", "Hætta við");
  await p.sleep(900);
  const text = document.body.innerText;
  return {
    stillAccepted: text.includes("Núverandi ákvörðun\nSamþykkt") || text.includes("Samþykkt\nYfirferðarmaður"),
    hasHistoryV1: text.includes("Útgáfa yfirferðar: 1"),
    modalGone: !document.querySelector(".modal"),
    tail: text.slice(-900),
  };
})()
