(async () => {
  const p = window.__p6;
  const projectId = "prj-18e5f32412d1e46c";
  const selects = [...document.querySelectorAll("select")].filter(p.visible);
  const projectSelect = selects.find((s) =>
    [...s.options].some((o) => (o.textContent || "").includes("PILOT-6 OCR check")),
  );
  if (!projectSelect) throw new Error("OCR project option not found");
  projectSelect.value = projectId;
  projectSelect.dispatchEvent(new Event("change", { bubbles: true }));
  await p.sleep(2500);
  p.clickText("button", "Hefja heildaryfirferð teikninga");
  const { invoke } = window.__TAURI_INTERNALS__;
  let job = null;
  for (let i = 0; i < 150; i += 1) {
    job = await invoke("analysis_job", { projectId }).catch(() => null);
    if (job && job.active === false) break;
    await p.sleep(2000);
  }
  await p.sleep(1500);
  const run = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
  const contract = await invoke("read_review_contract", { projectId }).catch((e) => ({ error: String(e) }));
  return {
    job: job
      ? {
          active: job.active,
          phase: job.phase,
          error: job.error,
          completed_steps: job.completed_steps,
          visual_incomplete: job.visual_incomplete,
        }
      : null,
    run: {
      status: run.status,
      run_id: run.run_id,
      completed_at: run.completed_at,
      reconciliation: run.reconciliation
        ? {
            pages_analyzed_natively: run.reconciliation.pages_analyzed_natively,
            pages_requiring_ocr: run.reconciliation.pages_requiring_ocr,
            pages_ocr_completed: run.reconciliation.pages_ocr_completed,
            pages_ocr_incomplete: run.reconciliation.pages_ocr_incomplete,
            v1: run.reconciliation.v1,
          }
        : null,
      errors: run.errors,
    },
    contract: contract.error
      ? contract
      : {
          coverage: contract.coverage,
          provider_accounting: contract.provider_accounting,
          analysis_coverage: contract.analysis_coverage,
        },
    bodyTail: document.body.innerText.slice(-1200),
  };
})()
