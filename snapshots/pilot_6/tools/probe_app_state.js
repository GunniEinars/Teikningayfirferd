(async () => {
  const { invoke } = window.__TAURI_INTERNALS__;
  const cap = await invoke("qualification_capability");
  const info = await invoke("app_info");
  const diag = await invoke("diagnostics");
  return {
    cap,
    info,
    diag: {
      distribution: diag.distribution,
      installed: diag.installed,
      installed_dev: diag.installed_dev,
      installed_pilot: diag.installed_pilot,
      app_version: diag.app_version,
      app_data_dir: diag.app_data_dir,
      engine_data_root: diag.engine_data_root,
      engine_importable: diag.engine_importable,
      startup_ok: diag.startup_ok,
      startup_message_is: diag.startup_message_is,
      debug_build: diag.debug_build
    },
    title: document.title,
    body: document.body.innerText.slice(0, 900)
  };
})()
