(async () => {
  const { invoke } = window.__TAURI_INTERNALS__;
  const projectId = "prj-18e6029635fd911c";
  const start = await invoke("start_analysis", {
    req: {
      project_id: projectId,
      level: "heild",
      analysis_mode: "v2_engineering",
      offline_full_review: true,
      ocr: false,
      resume: false,
    },
  });
  const trace = [];
  let stopInvokedAt = null;
  let stopResult = null;
  for (let i = 0; i < 1200; i += 1) {
    const job = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
    const run = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
    trace.push({
      t: Date.now(),
      active: job && job.active,
      phase: job && job.phase,
      step: job && job.step,
      completed: job && job.completed_steps,
      paused: job && job.paused,
      visual_incomplete: job && job.visual_incomplete,
      error: job && job.error,
      status: run && run.status,
      counts: run && run.counts,
    });
    if (job && job.active && job.step === "visual" && stopInvokedAt === null) {
      stopInvokedAt = Date.now();
      stopResult = await invoke("stop_analysis", { projectId }).catch((e) => ({ error: String(e) }));
      break;
    }
    if (job && job.active === false) break;
    await new Promise((r) => setTimeout(r, 250));
  }
  // Wait for the stop to settle.
  let afterStop = null;
  for (let i = 0; i < 60; i += 1) {
    afterStop = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
    if (afterStop && afterStop.active === false) break;
    await new Promise((r) => setTimeout(r, 500));
  }
  const runAfter = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
  return { start, stopInvokedAt, stopResult, trace, afterStop, runAfter };
})()
