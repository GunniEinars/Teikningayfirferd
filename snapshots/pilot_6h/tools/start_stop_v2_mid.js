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
  let stopAt = null;
  let stopResult = null;
  let lastV2 = null;
  for (let i = 0; i < 1500; i += 1) {
    const job = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
    let vs = null;
    if (job && job.step === "visual") {
      vs = await invoke("visual_status", { projectId }).catch((e) => ({ error: String(e) }));
    }
    const overall = vs && vs.progress && vs.progress.overall;
    const taskStates = vs && vs.task_states;
    const activeV2 = Boolean(
      vs &&
      vs.analysis_mode === "v2_engineering" &&
      overall &&
      overall.total > 0 &&
      ((taskStates && (taskStates.running > 0 || taskStates.pending > 0)) ||
        overall.running > 0 || overall.pending > 0),
    );
    if (activeV2) {
      lastV2 = {
        status: vs.status,
        durable_status: vs.durable_status,
        overall,
        task_states: taskStates,
        last_activity_at: vs.last_activity_at,
      };
    }
    trace.push({
      t: Date.now(),
      active: job && job.active,
      phase: job && job.phase,
      step: job && job.step,
      completed: job && job.completed_steps,
      v2Status: vs && vs.status,
      v2Overall: overall || null,
      v2Tasks: taskStates || null,
    });
    if (activeV2 && stopAt === null) {
      stopAt = Date.now();
      stopResult = await invoke("stop_analysis", { projectId }).catch((e) => ({ error: String(e) }));
      break;
    }
    if (job && job.active === false) break;
    await new Promise((r) => setTimeout(r, 200));
  }
  let afterStop = null;
  for (let i = 0; i < 80; i += 1) {
    afterStop = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
    if (afterStop && afterStop.active === false) break;
    await new Promise((r) => setTimeout(r, 250));
  }
  const vsAfter = await invoke("visual_status", { projectId }).catch((e) => ({ error: String(e) }));
  const runAfter = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
  return {
    start: { active: start.active, phase: start.phase, analysis_mode: start.analysis_mode },
    stopAt,
    stopResult,
    lastV2,
    trace,
    afterStop: {
      active: afterStop && afterStop.active,
      phase: afterStop && afterStop.phase,
      step: afterStop && afterStop.step,
      completed_steps: afterStop && afterStop.completed_steps,
      paused: afterStop && afterStop.paused,
      visual_incomplete: afterStop && afterStop.visual_incomplete,
      error: afterStop && afterStop.error,
    },
    v2After: {
      status: vsAfter.status,
      durable_status: vsAfter.durable_status,
      analysis_mode: vsAfter.analysis_mode,
      progress: vsAfter.progress,
      task_states: vsAfter.task_states,
      last_activity_at: vsAfter.last_activity_at,
    },
    runAfter: {
      run_id: runAfter.run_id,
      status: runAfter.status,
      completed_at: runAfter.completed_at,
      reconciliation: {
        v1_complete: runAfter.reconciliation && runAfter.reconciliation.v1_complete,
        v2_complete: runAfter.reconciliation && runAfter.reconciliation.v2_complete,
        engineering_complete: runAfter.reconciliation && runAfter.reconciliation.engineering_complete,
        complete: runAfter.reconciliation && runAfter.reconciliation.complete,
      },
      counts: runAfter.counts,
    },
  };
})()
