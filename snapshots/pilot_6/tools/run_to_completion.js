(async () => {
  const p = window.__p6;
  p.clickText("button", "Hefja heildaryfirferð teikninga");
  await p.sleep(2000);
  const { invoke } = window.__TAURI_INTERNALS__;
  let last = null;
  for (let i = 0; i < 90; i += 1) {
    last = await invoke("run_status", { projectId: "prj-18e5f2437945af44" }).catch((e) => ({ error: String(e) }));
    if (last && ["completed", "failed", "stopped", "interrupted"].includes(last.status)) break;
    await p.sleep(2000);
  }
  return {
    status: last.status,
    run_id: last.run_id,
    completed_at: last.completed_at,
    v1: last.reconciliation && last.reconciliation.v1,
    visual: last.counts && last.counts.visual,
    bodyTail: document.body.innerText.slice(-1200),
  };
})()
