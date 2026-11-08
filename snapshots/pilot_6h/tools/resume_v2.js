(async () => {
  const { invoke } = window.__TAURI_INTERNALS__;
  const projectId = "prj-18e6029635fd911c";
  const pre = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
  const vsPre = await invoke("visual_status", { projectId }).catch((e) => ({ error: String(e) }));
  const start = await invoke("start_analysis", {
    req: {
      project_id: projectId,
      level: "heild",
      analysis_mode: "v2_engineering",
      offline_full_review: true,
      ocr: false,
      resume: true,
    },
  });
  const trace = [];
  let last = "";
  for (let i = 0; i < 900; i += 1) {
    const job = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
    let vs = null;
    if (job && (job.step === "visual" || job.active === false)) {
      vs = await invoke("visual_status", { projectId }).catch((e) => ({ error: String(e) }));
    }
    const overall = vs && vs.progress && vs.progress.overall;
    const key = `${job && job.active}|${job && job.step}|${vs && vs.status}|${overall && overall.completed}/${overall && overall.total}|${overall && overall.running}|${overall && overall.pending}|${overall && overall.failed}|${overall && overall.uncertain}`;
    if (key !== last) {
      trace.push({
        t: Date.now(),
        active: job && job.active,
        phase: job && job.phase,
        step: job && job.step,
        completed_steps: job && job.completed_steps,
        paused: job && job.paused,
        visual_incomplete: job && job.visual_incomplete,
        error: job && job.error,
        v2Status: vs && vs.status,
        overall: overall || null,
        task_states: (vs && vs.task_states) || null,
      });
      last = key;
    }
    if (job && job.active === false) break;
    await new Promise((r) => setTimeout(r, 500));
  }
  await new Promise((r) => setTimeout(r, 1500));
  const post = await invoke("run_status", { projectId }).catch((e) => ({ error: String(e) }));
  const vsPost = await invoke("visual_status", { projectId }).catch((e) => ({ error: String(e) }));
  const jobPost = await invoke("analysis_job", { projectId }).catch((e) => ({ error: String(e) }));
  return {
    pre: { run_id: pre.run_id, status: pre.status, completed_at: pre.completed_at },
    vsPre: { status: vsPre.status, durable_status: vsPre.durable_status, task_states: vsPre.task_states, progress: vsPre.progress },
    start: { active: start.active, phase: start.phase, analysis_mode: start.analysis_mode },
    trace,
    post: {
      run_id: post.run_id,
      status: post.status,
      completed_at: post.completed_at,
      reconciliation: post.reconciliation,
      counts: post.counts,
    },
    vsPost: {
      status: vsPost.status,
      durable_status: vsPost.durable_status,
      analysis_mode: vsPost.analysis_mode,
      progress: vsPost.progress,
      task_states: vsPost.task_states,
      last_activity_at: vsPost.last_activity_at,
    },
    jobPost: jobPost ? {
      active: jobPost.active,
      phase: jobPost.phase,
      step: jobPost.step,
      completed_steps: jobPost.completed_steps,
      paused: jobPost.paused,
      visual_incomplete: jobPost.visual_incomplete,
      error: jobPost.error,
      analysis_mode: jobPost.analysis_mode,
    } : null,
    bodyTail: document.body.innerText.slice(-1200),
  };
})()
