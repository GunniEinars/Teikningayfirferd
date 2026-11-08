(async () => {
  const { invoke } = window.__TAURI_INTERNALS__;
  const cap = await invoke("qualification_capability");
  const info = await invoke("app_info");
  const diag = await invoke("diagnostics");
  const projects = await invoke("list_projects");
  return {
    title: document.title,
    body: document.body.innerText.slice(0, 800),
    cap,
    info: { app_data_dir: info.app_data_dir, engine_data_root: info.engine_data_root },
    diag: { distribution: diag.distribution, installed: diag.installed, installed_pilot: diag.installed_pilot, installed_dev: diag.installed_dev, app_version: diag.app_version, app_data_dir: diag.app_data_dir, engine_data_root: diag.engine_data_root, engine_importable: diag.engine_importable, startup_ok: diag.startup_ok },
    projects: projects,
  };
})()
