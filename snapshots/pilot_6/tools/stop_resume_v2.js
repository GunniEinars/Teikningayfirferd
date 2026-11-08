(async () => {
  const p = window.__p6;
  const { invoke } = window.__TAURI_INTERNALS__;
  const projectId = "prj-18e5f2437945af44";
  p.clickText("button", "Hefja heildaryfirferð teikninga");
  await p.waitFor(() => Boolean(p.byText("button", "Stöðva greiningu")), 15000, "stop control");
  await p.sleep(1800);
  p.clickText("button", "Stöðva greiningu");
  await p.sleep(4500);
  const jobAfterStop = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
  const runAfterStop = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
  const resume = p.byText("button", "Halda greiningu áfram");
  const resumeEnabled = Boolean(resume && !resume.disabled);
  let resumed = false;
  if (resumeEnabled) {
    resume.click();
    resumed = true;
    for (let i = 0; i < 90; i += 1) {
      const job = await invoke("analysis_job", { projectId }).catch(() => null);
      if (job && job.active === false) break;
      await p.sleep(2000);
    }
  }
  await p.sleep(1500);
  const finalJob = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
  const finalRun = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
  return {
    jobAfterStop: {
      active: jobAfterStop.active,
      phase: jobAfterStop.phase,
      visual_incomplete: jobAfterStop.visual_incomplete,
      paused: jobAfterStop.paused,
      error: jobAfterStop.error,
    },
    runAfterStop: { status: runAfterStop.status, run_id: runAfterStop.run_id },
    resumeEnabled,
    resumed,
    finalJob: {
      active: finalJob.active,
      phase: finalJob.phase,
      visual_incomplete: finalJob.visual_incomplete,
      completed_steps: finalJob.completed_steps,
      error: finalJob.error,
    },
    finalRun: { status: finalRun.status, run_id: finalRun.run_id, visual: finalRun.counts && finalRun.counts.visual },
    bodyTail: document.body.innerText.slice(-700),
  };
})()
