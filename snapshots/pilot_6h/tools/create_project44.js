(async () => {
  const { invoke } = window.__TAURI_INTERNALS__;
  const project = await invoke("create_project", {
    req: {
      name: "PILOT-6H V2 44 stop/resume",
      description: "Disposable isolated pilot V2 lifecycle acceptance on the authorized 44-sheet collection",
      folder: "C:\\Users\\goe\\AppData\\Local\\Temp\\kilo\\g4g_44src",
    },
  });
  return project;
})()
