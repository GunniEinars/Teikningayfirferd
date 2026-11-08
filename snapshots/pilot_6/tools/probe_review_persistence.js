(async () => {
  const { invoke } = window.__TAURI_INTERNALS__;
  const projectId = "prj-g4h000000000001";
  const contract = await invoke("read_review_contract", { projectId });
  const findings = contract.findings || [];
  const finding = findings[0] || null;
  let history = null;
  if (finding) {
    history = await invoke("review_history", {
      projectId,
      kind: finding.kind || "phase3_finding",
      findingId: finding.id,
    });
  }
  return {
    runId: contract.run ? contract.run.run_id : null,
    findingCount: findings.length,
    finding: finding
      ? {
          id: finding.id,
          kind: finding.kind,
          review_status: finding.review_status,
          review_version: finding.review_version,
          reviewer: finding.reviewer,
          review_note: finding.review_note,
        }
      : null,
    history,
  };
})()
