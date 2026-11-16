/** Stillingar — settings drawer. */

import { api, consumeLastErrorDetail, errorMessage } from "../api";
import { clear, h, icon } from "../dom";
import { formatBytes, formatNumber } from "../format";
import { t } from "../i18n.ts";
import { getLang, setLang } from "../lang.ts";
import { performLanguageSwitch, settingsDirty, stopBubbledDrawerClose } from "../language_switch";
import { emit, flushPendingReviewDraft, loadSettings, state, toast, saveSettings } from "../state";
import { nextRemoveState } from "../settings_remove";
import type { RemoveEvent } from "../settings_remove";
import type { AiSettings, ConnectionResult, Diagnostics, OrphanCandidate, OrphanScan, ServicesStatus } from "../types";
import { badge, openModal } from "./ui";

let overlay: HTMLElement | null = null;
// Local AI-settings state for the drawer. `null` means "not loaded yet".
let ai: AiSettings | null = null;
let aiResult: ConnectionResult | null = null;
// EV-15A-F: the current render's API-key field. It is read only to decide
// whether the drawer has unsaved input; its value is never stored or copied.
let apiKeyInput: HTMLInputElement | null = null;
// PHASE 1S: inline two-step removal. `window.confirm` is not usable in Tauri,
// so the first click only arms a confirm button. Any re-render disarms.
let removeArmed = false;
let removeTimer: ReturnType<typeof setTimeout> | null = null;

function disarmRemove(): void {
  if (removeTimer !== null) {
    clearTimeout(removeTimer);
    removeTimer = null;
  }
  removeArmed = false;
}

function removeDecision(armed: boolean, event: RemoveEvent): boolean {
  const next = nextRemoveState({ armed, shouldDelete: false }, event);
  removeArmed = next.armed;
  return next.shouldDelete;
}

export function openSettings(): void {
  if (overlay) return;
  ai = null;
  aiResult = null;
  // EV-15A-N-R: only a click on the dimmed backdrop itself closes the drawer. Until
  // now (0.9.7 included) every click that bubbled from a control inside the drawer,
  // an input field included, also reached this handler and closed it.
  overlay = h("div", {
    class: "drawer-overlay",
    on: { click: (event) => { if (event.target === overlay) closeSettings(); } },
  });
  document.body.appendChild(overlay);
  const drawer = h("div", { class: "drawer" });
  overlay.appendChild(drawer);
  render(drawer);
  document.addEventListener("keydown", onKey);
}

function onKey(e: KeyboardEvent): void {
  if (e.key === "Escape") closeSettings();
}

export function closeSettings(): void {
  disarmRemove();
  overlay?.remove();
  overlay = null;
  apiKeyInput = null;
  document.removeEventListener("keydown", onKey);
}

function render(drawer: HTMLElement): void {
  // A re-render is never an armed removal: cancel any pending confirmation.
  disarmRemove();
  clear(drawer);
  // The previous render's controls are detached; do not read a stale field.
  apiKeyInput = null;
  const settings = state.settings;
  const diag = state.diagnostics;

  const themeBtn = (value: "system" | "light" | "dark", labelKey: string, iconName: string) =>
    h(
      "button",
      {
        class: settings?.theme === value ? "active" : "",
        on: {
          click: async () => {
            await saveSettings({ theme: value });
            applyTheme(value);
            render(drawer);
          },
        },
      },
      icon(iconName, 14),
      t(labelKey),
    );

  const pythonInput = h("input", { class: "input mono", attrs: { placeholder: "C:\\…\\python.exe", value: settings?.python_path ?? "" } }) as HTMLInputElement;
  const engineInput = h("input", { class: "input mono", attrs: { placeholder: "C:\\…\\bim_review_engine", value: settings?.engine_dir ?? "" } }) as HTMLInputElement;

  // EV-15A-F item 1: the switch reloads the window, so unsaved drawer input
  // would be lost. The guard is an in-place notice, never a browser dialog
  // (Tauri makes `window.confirm` async and always truthy). The API-key field
  // is read for dirtiness only and is never stored, copied or toasted.
  const langConflict = h("div", {
    class: "callout warning",
    style: { display: "none", marginTop: "8px" },
  });
  let pendingLang: "is" | "en" | null = null;

  const hideLangConflict = (): void => {
    pendingLang = null;
    langConflict.style.display = "none";
    clear(langConflict);
  };

  const drawerDirty = (): boolean =>
    settingsDirty({
      pythonPath: pythonInput.value,
      engineDir: engineInput.value,
      apiKey: apiKeyInput?.value ?? "",
      savedPythonPath: state.settings?.python_path ?? null,
      savedEngineDir: state.settings?.engine_dir ?? null,
    });

  // EV-15A-F item 2: the review-draft flush runs BEFORE the locale save, so a
  // failed flush leaves nothing written and no language applied: no restore is
  // needed and the persisted locale cannot be half-changed.
  const applyLanguageSwitch = async (value: "is" | "en"): Promise<void> => {
    const outcome = await performLanguageSwitch({
      value,
      flushPendingReviewDraft,
      saveLocale: (locale) => saveSettings({ locale }),
      persistedLocale: () => state.settings?.locale,
      applyLanguage: (locale) => setLang(locale),
      reload: () => window.location.reload(),
    });
    if (outcome === "draft_not_saved") {
      hideLangConflict();
      toast(t("settings.language.draftNotSaved"), "error");
    } else if (outcome === "save_failed") {
      // `saveSettings` already showed the storage error; nothing was applied.
      render(drawer);
    }
  };

  const showLangConflict = (value: "is" | "en"): void => {
    pendingLang = value;
    clear(langConflict);
    langConflict.append(
      icon("alert", 15),
      h(
        "div",
        {},
        h("div", { text: t("settings.language.unsavedNotice") }),
        h(
          "div",
          { class: "row", style: { gap: "8px", marginTop: "8px" } },
          h("button", {
            class: "btn ghost sm",
            attrs: { type: "button" },
            text: t("settings.language.cancel"),
            on: {
              click: (event) => {
                stopBubbledDrawerClose(event);
                hideLangConflict();
              },
            },
          }),
          h("button", {
            class: "btn primary sm",
            attrs: { type: "button" },
            text: t("settings.language.switchAnyway"),
            on: {
              click: (event) => {
                stopBubbledDrawerClose(event);
                const target = pendingLang;
                hideLangConflict();
                if (target) void applyLanguageSwitch(target);
              },
            },
          }),
        ),
      ),
    );
    langConflict.style.display = "";
  };

  // EV-15A: the language control. The two options are always shown in their own
  // language ("Íslenska" / "English") and are never translated. The stored
  // `locale` field is the only persistence; the switch applies immediately
  // once the safety checks above have passed.
  const langBtn = (value: "is" | "en", label: string) =>
    h(
      "button",
      {
        class: getLang() === value ? "active" : "",
        attrs: {
          type: "button",
          lang: value,
          "aria-pressed": getLang() === value ? "true" : "false",
        },
        on: {
          click: (event) => {
            stopBubbledDrawerClose(event);
            if (getLang() === value) return;
            if (drawerDirty()) {
              // The click does not switch; the operator decides in the drawer.
              showLangConflict(value);
              return;
            }
            void applyLanguageSwitch(value);
          },
        },
      },
      label,
    );

  drawer.appendChild(
    h(
      "div",
      { class: "drawer-head" },
      h("h2", { text: t("settings.title") }),
      h("button", { class: "btn ghost icon-only", title: t("common.close"), on: { click: () => closeSettings() } }, icon("close")),
    ),
  );

  const body = h(
    "div",
    { class: "drawer-body" },
    h(
      "div",
      { class: "drawer-section" },
      h("h3", { text: t("settings.appearance") }),
      h(
        "div",
        { class: "field" },
        h("label", { text: t("settings.theme") }),
        h(
          "div",
          { class: "segmented" },
          themeBtn("system", "settings.theme.system", "monitor"),
          themeBtn("light", "settings.theme.light", "sun"),
          themeBtn("dark", "settings.theme.dark", "moon"),
        ),
      ),
      h(
        "div",
        { class: "field", style: { marginTop: "12px" } },
        h("label", { text: t("settings.language") }),
        h(
          "div",
          { class: "segmented" },
          langBtn("is", t("settings.language.icelandic")),
          langBtn("en", t("settings.language.english")),
        ),
        h("div", { class: "help", text: t("settings.language.notice") }),
        langConflict,
      ),
    ),
    h(
      "div",
      { class: "drawer-section" },
      h("h3", { text: t("settings.integration") }),
      h("div", { class: "field" }, h("label", { text: t("settings.pythonPath") }), pythonInput, h("div", { class: "help", text: t("settings.pythonPathHelp") })),
      h("div", { class: "field", style: { marginTop: "10px" } }, h("label", { text: t("settings.engineDir") }), engineInput, h("div", { class: "help", text: t("settings.engineDirHelp") })),
      h(
        "button",
        {
          class: "btn primary",
          style: { marginTop: "12px" },
          on: {
            click: async () => {
              await saveSettings({
                python_path: pythonInput.value.trim() || null,
                engine_dir: engineInput.value.trim() || null,
              });
              try {
                state.diagnostics = await api.diagnostics();
              } catch {
                /* ignore */
              }
              toast(t("settings.savedToast"), "success");
              render(drawer);
            },
          },
        },
        icon("check", 15),
        t("common.save"),
      ),
      h("div", { class: "help", style: { marginTop: "6px" }, text: t("settings.restartHint") }),
    ),
    aiSection(drawer),
    h(
      "div",
      { class: "drawer-section" },
      h("h3", { text: t("settings.diagnostics") }),
      diagnosticsList(diag),
    ),
    orphanCleanupSection(),
  );
  drawer.appendChild(body);
  if (!ai) {
    void api
      .getAiSettings()
      .then((loaded) => {
        ai = loaded;
        render(drawer);
      })
      .catch((e) => toast(errorMessage(e), "error"));
  }
}

// ---------------------------------------------------------------------------
// AI settings section
// ---------------------------------------------------------------------------

function labeledField(label: string, control: HTMLElement, extra?: HTMLElement | null): HTMLElement {
  return h(
    "div",
    { class: "field", style: { marginTop: "10px" } },
    h("label", { text: label }),
    control,
    extra ?? null,
  );
}

function disabledInput(value: string): HTMLInputElement {
  return h("input", {
    class: "input",
    attrs: { value, disabled: "disabled" },
  }) as HTMLInputElement;
}

function aiStatusBlock(): HTMLElement {
  const wrap = h("div", { class: "field", style: { marginTop: "10px" } });
  wrap.appendChild(h("label", { text: t("settings.ai.status") }));

  let ok: boolean | null = null;
  let text: string;
  if (aiResult) {
    ok = aiResult.ok;
    text = aiResult.status_is ?? t(`settings.ai.status.${aiResult.status}`);
  } else if (ai?.connection_status) {
    ok = ai.connection_status === "ok";
    text = t(`settings.ai.status.${ai.connection_status}`);
  } else {
    text = t("settings.ai.status.none");
  }
  const row = h("div", { class: "row", style: { gap: "8px", alignItems: "center" } });
  if (ok !== null) row.appendChild(h("span", { class: `dot ${ok ? "ok" : "bad"}` }));
  row.appendChild(h("span", { text }));
  wrap.appendChild(row);

  if (aiResult?.checks?.length) {
    const checks = h("div", { class: "kv-list", style: { marginTop: "8px" } });
    checks.appendChild(h("div", { class: "help", text: t("settings.ai.checks") }));
    for (const c of aiResult.checks) {
      checks.appendChild(
        h(
          "div",
          { class: "row", style: { gap: "8px", alignItems: "center" } },
          h("span", { class: `dot ${c.ok ? "ok" : "bad"}` }),
          h("span", { text: `${c.key}: ${c.detail_is}` }),
        ),
      );
    }
    wrap.appendChild(checks);
  }

  const verifiedAt = aiResult?.verified_at ?? ai?.last_verified_at;
  if (verifiedAt) {
    let shown = verifiedAt;
    try {
      shown = new Date(verifiedAt).toLocaleString(getLang() === "en" ? "en-GB" : "is-IS");
    } catch {
      /* keep raw ISO */
    }
    wrap.appendChild(
      h("div", { class: "help", text: `${t("settings.ai.verifiedAt")}: ${shown}` }),
    );
  }
  return wrap;
}

function aiSection(drawer: HTMLElement): HTMLElement {
  const section = h("div", { class: "drawer-section" }, h("h3", { text: t("settings.ai") }));
  if (!ai) {
    section.appendChild(
      h(
        "div",
        { class: "row" },
        h("span", { class: "spinner" }),
        h("span", { class: "hint", text: t("common.loading") }),
      ),
    );
    return section;
  }

  section.appendChild(labeledField(t("settings.ai.provider"), disabledInput(t("settings.ai.provider.deepseek"))));
  section.appendChild(
    labeledField(
      t("settings.ai.model"),
      disabledInput(ai.model_label),
    ),
  );
  section.appendChild(
    h(
      "div",
      { class: "kv" },
      h("span", { class: "k", text: t("settings.ai.source") }),
      h("span", { class: "v", text: t(`settings.ai.source.${ai.source}`) }),
    ),
  );

  const keyInput = h("input", {
    class: "input mono",
    attrs: {
      type: "password",
      autocomplete: "off",
      spellcheck: "false",
      placeholder: ai.has_stored_key
        ? t("settings.ai.keySavedPlaceholder")
        : t("settings.ai.keyPlaceholder"),
    },
  }) as HTMLInputElement;
  // EV-15A-F: registered for the unsaved-input guard only; its value is never
  // read by any other code path and is cleared after a successful save.
  apiKeyInput = keyInput;
  section.appendChild(labeledField(t("settings.ai.apiKey"), keyInput));

  const saveBtn = h(
    "button",
    {
      class: "btn primary",
      on: {
        click: async () => {
          const value = keyInput.value.trim();
          if (!value) {
            toast(t("settings.ai.noKey"), "error");
            return;
          }
          try {
            ai = await api.saveAiKey(value);
            aiResult = null;
            keyInput.value = "";
            toast(t("settings.ai.saved"), "success");
            emit("ai");
            render(drawer);
          } catch (e) {
            toast(errorMessage(e), "error");
          }
        },
      },
    },
    icon("check", 15),
    t("settings.ai.saveKey"),
  );

  const testBtn = h(
    "button",
    {
      class: "btn",
      on: {
        click: async () => {
          testBtn.disabled = true;
          clear(testBtn);
          testBtn.append(h("span", { class: "spinner" }), t("settings.ai.testing"));
          try {
            aiResult = await api.testAiConnection();
            ai = await api.getAiSettings();
          } catch (e) {
            toast(errorMessage(e), "error");
          } finally {
            render(drawer);
          }
        },
      },
    },
    icon("target", 15),
    t("settings.ai.test"),
  );

  const replaceBtn = h(
    "button",
    {
      class: "btn",
      on: {
        click: () => {
          keyInput.value = "";
          keyInput.focus();
          toast(t("settings.ai.replaceHint"), "info");
        },
      },
    },
    icon("refresh", 15),
    t("settings.ai.replace"),
  );

  // EV-14G F4: the first click only arms. The destructive step is a separate
  // control: the arming button is hidden while armed and the confirm control
  // stays disabled for 600 ms after arming, so a double-click on the same screen
  // position can never reach it.
  const REMOVE_CONFIRM_GUARD_MS = 600;
  let removeConfirmReadyAt = 0;
  let removeConfirmTimer: ReturnType<typeof setTimeout> | null = null;

  const removeBtn = h(
    "button",
    {
      class: "btn ghost",
      on: {
        click: (event: Event) => {
          // Never destructive: the confirming control is a different element.
          if (removeArmed) return;
          // Keep the drawer open and render the confirmation in place; the
          // overlay's click handler would otherwise close it on this bubbled
          // click.
          event.stopPropagation();
          removeDecision(removeArmed, "click-remove");
          removeConfirmReadyAt = Date.now() + REMOVE_CONFIRM_GUARD_MS;
          syncRemoveUi();
          if (removeTimer !== null) clearTimeout(removeTimer);
          removeTimer = setTimeout(() => {
            removeTimer = null;
            removeDecision(removeArmed, "timeout");
            syncRemoveUi();
          }, 8000);
        },
      },
    },
    icon("trash", 15),
    t("settings.ai.remove"),
  );

  const cancelRemoveBtn = h(
    "button",
    {
      class: "btn ghost",
      style: { display: "none" },
      on: {
        click: (event: Event) => {
          event.stopPropagation();
          removeDecision(removeArmed, "cancel");
          disarmRemove();
          syncRemoveUi();
        },
      },
    },
    t("settings.ai.removeCancel"),
  );

  const confirmRemoveBtn = h(
    "button",
    {
      class: "btn danger",
      style: { display: "none" },
      on: {
        click: async (event: Event) => {
          event.stopPropagation();
          // Ignore a click that lands during the arming guard window.
          if (!removeArmed || Date.now() < removeConfirmReadyAt) return;
          if (removeTimer !== null) {
            clearTimeout(removeTimer);
            removeTimer = null;
          }
          const shouldDelete = removeDecision(removeArmed, "click-confirm");
          if (!shouldDelete) return;
          confirmRemoveBtn.setAttribute("disabled", "disabled");
          try {
            ai = await api.deleteAiKey();
            aiResult = null;
            toast(t("settings.ai.removed"), "success");
            emit("ai");
            render(drawer);
          } catch (e) {
            toast(errorMessage(e), "error");
            syncRemoveUi();
          }
        },
      },
    },
    icon("trash", 15),
    t("settings.ai.removeConfirmButton"),
  );

  const removeHint = h("div", {
    class: "help",
    style: { display: "none", alignSelf: "center" },
    text: t("settings.ai.removeConfirm"),
  });

  const syncRemoveUi = (): void => {
    const canRemove = !!ai?.has_stored_key;
    if (removeArmed) {
      // The arming control leaves the layout so a second click cannot land on it.
      removeBtn.style.display = "none";
      removeBtn.className = "btn ghost";
      clear(removeBtn);
      removeBtn.append(icon("trash", 15), t("settings.ai.remove"));
      removeBtn.setAttribute("disabled", "disabled");
      const ready = Date.now() >= removeConfirmReadyAt;
      confirmRemoveBtn.style.display = "";
      if (ready) confirmRemoveBtn.removeAttribute("disabled");
      else confirmRemoveBtn.setAttribute("disabled", "disabled");
      cancelRemoveBtn.style.display = "";
      removeHint.style.display = "";
      if (!ready) {
        if (removeConfirmTimer !== null) clearTimeout(removeConfirmTimer);
        removeConfirmTimer = setTimeout(() => {
          removeConfirmTimer = null;
          syncRemoveUi();
        }, Math.max(1, removeConfirmReadyAt - Date.now()));
      }
    } else {
      if (removeConfirmTimer !== null) {
        clearTimeout(removeConfirmTimer);
        removeConfirmTimer = null;
      }
      removeBtn.style.display = "";
      removeBtn.className = "btn ghost";
      clear(removeBtn);
      removeBtn.append(icon("trash", 15), t("settings.ai.remove"));
      if (canRemove) removeBtn.removeAttribute("disabled");
      else removeBtn.setAttribute("disabled", "disabled");
      confirmRemoveBtn.style.display = "none";
      confirmRemoveBtn.setAttribute("disabled", "disabled");
      cancelRemoveBtn.style.display = "none";
      removeHint.style.display = "none";
    }
  };
  syncRemoveUi();

  // Escape inside the AI section cancels only the armed removal; when no
  // removal is armed the same Escape still closes the drawer as before.
  section.addEventListener("keydown", (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !removeArmed) return;
    event.stopPropagation();
    removeDecision(removeArmed, "cancel");
    disarmRemove();
    syncRemoveUi();
  });

  section.appendChild(
    h(
      "div",
      { class: "row", style: { gap: "8px", flexWrap: "wrap", marginTop: "10px" } },
      saveBtn,
      testBtn,
      replaceBtn,
      removeBtn,
      confirmRemoveBtn,
      cancelRemoveBtn,
      removeHint,
    ),
  );

  section.appendChild(aiStatusBlock());
  section.appendChild(h("div", { class: "help", text: t("settings.ai.storageNote") }));
  return section;
}

function diagRow(label: string, value: string, ok?: boolean): HTMLElement {
  return h(
    "div",
    { class: "kv" },
    h("span", { class: "k", text: label }),
    h(
      "span",
      { class: "v", style: { display: "flex", gap: "8px", alignItems: "center" } },
      ok === undefined ? null : h("span", { class: `dot ${ok ? "ok" : "bad"}` }),
      h("span", { class: "mono", text: value }),
    ),
  );
}

let servicesInfo: ServicesStatus | null = null;
let servicesError: string | null = null;
let servicesLoading = false;

/** Load the analysis-services report once per application session. */
function ensureServices(): void {
  if (servicesInfo || servicesError || servicesLoading) return;
  servicesLoading = true;
  api
    .servicesStatus(state.selectedProjectId ?? null)
    .then((info) => {
      servicesInfo = info;
    })
    .catch((err) => {
      servicesError = errorMessage(err);
    })
    .finally(() => {
      servicesLoading = false;
      emit("settings");
    });
}

/**
 * Every local analysis service, from real probes. The role says when a service is used:
 * an "as needed" service that a particular set did not need is still available. The
 * external AI model is a separate, optional addition and is not needed for any of these.
 */
function servicesBlock(): HTMLElement {
  ensureServices();
  const block = h("div", { class: "kv-list" });
  block.appendChild(h("div", { class: "hint", style: { marginTop: "10px" }, text: t("settings.services.intro") }));
  if (servicesError) {
    block.appendChild(h("div", { class: "callout danger" }, icon("alert", 15), h("span", { text: servicesError })));
    return block;
  }
  if (!servicesInfo) {
    block.appendChild(h("div", { class: "row" }, h("span", { class: "spinner" }), h("span", { class: "hint", text: t("settings.diagnostics.loading") })));
    return block;
  }
  for (const service of servicesInfo.services) {
    const roleText = t(`settings.services.role.${service.role}`);
    const value = service.available
      ? `${t("settings.services.available")}${service.version ? ` \u00b7 ${service.version}` : ""}`
      : service.role === "optional"
        ? // An optional service that is simply not switched on is "off", never "not available".
          t("settings.services.off")
        : `${t("settings.services.unavailable")}: ${service.reason ?? "?"}`;
    // An optional service that is not enabled is not a fault, so it gets no red dot.
    const ok = service.available ? true : service.role === "optional" ? undefined : false;
    block.appendChild(diagRow(`${t(`settings.services.${service.key}`)} (${roleText})`, value, ok));
  }
  block.appendChild(h("div", { class: "hint", text: t("settings.services.aiNote") }));
  return block;
}

function diagnosticsList(diag: Diagnostics | null): HTMLElement {
  const list = h("div", { class: "kv-list" });
  if (!diag) {
    list.appendChild(h("div", { class: "row" }, h("span", { class: "spinner" }), h("span", { class: "hint", text: t("settings.diagnostics.loading") })));
    return list;
  }
  list.appendChild(diagRow(t("settings.diag.appVersion"), diag.app_version));
  list.appendChild(diagRow(t("settings.diag.buildTarget"), diag.build_target, diag.is_windows_gnu));
  list.appendChild(diagRow(t("settings.diag.windowsGnu"), diag.is_windows_gnu ? t("settings.diag.ok") : t("settings.diag.problem"), diag.is_windows_gnu));
  list.appendChild(diagRow(t("settings.diag.webviewLoader"), diag.webview2_loader_filename, true));
  list.appendChild(diagRow(t("settings.diag.python"), diag.python_path ?? "–", !!diag.python_path));
  list.appendChild(diagRow(t("settings.diag.engineDir"), diag.engine_dir ?? "–", !!diag.engine_dir));
  list.appendChild(diagRow(t("settings.diag.engineImportable"), diag.engine_importable ? t("settings.diag.ok") : t("settings.diag.problem"), diag.engine_importable));
  list.appendChild(diagRow(t("settings.diag.pymupdf"), diag.pymupdf_version ?? "–", !!diag.pymupdf_version));
  list.appendChild(diagRow(t("settings.diag.shapely"), diag.shapely_version ?? "–", !!diag.shapely_version && diag.spatial_engine_importable));
  list.appendChild(servicesBlock());
  list.appendChild(diagRow(t("settings.diag.appData"), diag.app_data_dir));
  list.appendChild(diagRow(t("settings.diag.engineDataRoot"), diag.engine_data_root));
  if (diag.remote_debug_enabled) {
    list.appendChild(diagRow(t("settings.diag.remoteDebug"), t("settings.diag.ok"), true));
  }
  if (!diag.startup_ok) {
    list.appendChild(h("div", { class: "callout danger" }, icon("alert", 15), h("span", { text: diag.startup_message_is })));
  }
  if (diag.engine_error) {
    list.appendChild(h("div", { class: "callout danger" }, icon("alert", 15), h("span", { text: diag.engine_error })));
  }
  const lastDetail = consumeLastErrorDetail();
  if (lastDetail) {
    list.appendChild(
      h(
        "details",
        { class: "hint" },
        h("summary", { text: t("error.detail") }),
        h("div", { class: "mono", style: { whiteSpace: "pre-wrap", marginTop: "6px" }, text: lastDetail }),
      ),
    );
  }
  list.appendChild(
    h(
      "button",
      {
        class: "btn ghost sm",
        style: { marginTop: "8px" },
        on: { click: () => api.revealFolder(diag.app_data_dir).catch((e) => toast(errorMessage(e), "error")) },
      },
      icon("folder", 14),
      t("common.revealInExplorer"),
    ),
  );
  return list;
}

// ---------------------------------------------------------------------------
// Orphaned project data cleanup (Phase 10 addition)
// ---------------------------------------------------------------------------

function orphanCleanupSection(): HTMLElement {
  return h(
    "div",
    { class: "drawer-section" },
    h("h3", { text: t("projects.orphan.entry") }),
    h("div", { class: "help", text: t("projects.orphan.entryHint") }),
    h(
      "button",
      { class: "btn", style: { marginTop: "10px" }, on: { click: () => openOrphanCleanup() } },
      icon("trash", 15),
      t("projects.orphan.entry"),
    ),
  );
}

function orphanRow(
  c: OrphanCandidate,
  selection: Map<string, OrphanCandidate>,
  onChange: () => void,
): HTMLElement {
  const checkbox = h("input", { attrs: { type: "checkbox" } }) as HTMLInputElement;
  checkbox.checked = selection.has(c.directory_name);
  checkbox.disabled = !c.deletable;
  checkbox.addEventListener("change", () => {
    if (checkbox.checked) selection.set(c.directory_name, c);
    else selection.delete(c.directory_name);
    onChange();
  });
  const title = c.recoverable_name || c.project_id || t("projects.orphan.unknownName");
  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "row", style: { justifyContent: "space-between", gap: "10px", alignItems: "center" } },
      h("div", { class: "row", style: { gap: "8px", alignItems: "center" } }, checkbox, h("strong", { text: title })),
      badge(
        t(`projects.orphan.status.${c.status}`),
        c.status === "orphaned" ? "sev-warning" : "plain",
      ),
    ),
    h("div", { class: "cell-sub", text: `${t("projects.orphan.name")}: ${c.recoverable_name ?? "–"}` }),
    h("div", { class: "cell-sub", text: `${t("projects.orphan.id")}: ${c.project_id ?? "–"}` }),
    h(
      "div",
      { class: "li-meta" },
      badge(
        `${t("projects.orphan.usage")}: ${formatBytes(c.bytes)} · ${t("projects.orphan.files", { n: formatNumber(c.files) })}`,
        "plain",
      ),
    ),
    h("div", { class: "hint", text: c.reason_is }),
  );
}

function openOrphanCleanup(): void {
  const listHost = h("div", { class: "stack" });
  const selection = new Map<string, OrphanCandidate>();
  const phrase = t("projects.orphan.confirmPhrase");
  const confirmInput = h("input", {
    class: "input",
    attrs: { autocomplete: "off", spellcheck: "false" },
  }) as HTMLInputElement;
  const confirmBtn = h("button", {
    class: "btn danger",
    text: t("projects.orphan.confirm"),
    attrs: { disabled: "disabled" },
  }) as HTMLButtonElement;
  let busy = false;

  const syncConfirm = () => {
    const ok = !busy && selection.size > 0 && confirmInput.value.trim().toLowerCase() === phrase;
    if (ok) confirmBtn.removeAttribute("disabled");
    else confirmBtn.setAttribute("disabled", "disabled");
  };

  const renderList = (scan: OrphanScan) => {
    clear(listHost);
    listHost.appendChild(
      h("div", { class: "hint", text: `${t("projects.orphan.root")}: ${scan.engine_data_root}` }),
    );
    if (scan.candidates.length === 0) {
      listHost.appendChild(h("div", { class: "hint", text: t("projects.orphan.none") }));
      return;
    }
    listHost.appendChild(
      h(
        "div",
        { class: "callout danger" },
        icon("alert", 15),
        h("span", { text: t("projects.orphan.warning") }),
      ),
    );
    const rows = h("div", { class: "stack" });
    for (const c of scan.candidates) rows.appendChild(orphanRow(c, selection, syncConfirm));
    listHost.appendChild(rows);
    if (!scan.candidates.some((c) => c.deletable)) {
      listHost.appendChild(h("div", { class: "hint", text: t("projects.orphan.noneDeletable") }));
    }
    listHost.appendChild(h("div", { class: "help", text: t("projects.orphan.keepRegistered") }));
  };

  const rescan = async () => {
    clear(listHost);
    listHost.appendChild(
      h(
        "div",
        { class: "row" },
        h("span", { class: "spinner" }),
        h("span", { class: "hint", text: t("projects.orphan.scanning") }),
      ),
    );
    try {
      const scan = await api.scanOrphanedProjects();
      renderList(scan);
    } catch (err) {
      clear(listHost);
      listHost.appendChild(
        h("div", { class: "callout danger" }, icon("alert", 15), h("span", { text: errorMessage(err) })),
      );
    }
    syncConfirm();
  };

  confirmInput.addEventListener("input", syncConfirm);
  confirmBtn.addEventListener("click", async () => {
    if (busy || selection.size === 0 || confirmInput.value.trim().toLowerCase() !== phrase) return;
    busy = true;
    confirmBtn.setAttribute("disabled", "disabled");
    clear(confirmBtn);
    confirmBtn.append(h("span", { class: "spinner" }), t("projects.orphan.cleaning"));

    const names = Array.from(selection.keys()).sort();
    let okCount = 0;
    const failures: string[] = [];
    const warnings: string[] = [];
    for (const name of names) {
      try {
        const res = await api.deleteOrphanedProjectData(name);
        // Only a genuinely removed directory counts as cleaned; a server
        // response of `deleted: false` (for example the directory was already
        // gone) must not be reported as a success.
        if (res.deleted) okCount++;
        else warnings.push((res.warnings && res.warnings[0]) || name);
      } catch (err) {
        failures.push(errorMessage(err));
      }
    }
    busy = false;
    selection.clear();
    confirmInput.value = "";
    clear(confirmBtn);
    confirmBtn.append(t("projects.orphan.confirm"));
    if (failures.length === 0 && warnings.length === 0) {
      toast(t("projects.orphan.done", { ok: okCount }), "success");
    } else if (okCount > 0) {
      toast(t("projects.orphan.partial", { ok: okCount, failed: failures.length + warnings.length }), "error");
    } else {
      toast(t("projects.orphan.failed", { detail: failures[0] ?? warnings[0] ?? "" }), "error");
    }
    await rescan();
  });

  const body = h(
    "div",
    { class: "stack" },
    h("p", { class: "hint", text: t("projects.orphan.subtitle") }),
    listHost,
    h(
      "div",
      { class: "field" },
      h("label", { text: t("projects.orphan.typePrompt", { phrase }) }),
      confirmInput,
    ),
  );

  const footer = h(
    "div",
    { class: "row" },
    h("button", { class: "btn", text: t("common.close"), on: { click: () => close() } }),
    h("button", { class: "btn", text: t("projects.orphan.rescan"), on: { click: () => void rescan() } }),
    confirmBtn,
  );

  const close = openModal({ title: t("projects.orphan.title"), body, footer, wide: true });
  void rescan();
}

export function applyTheme(theme: string): void {
  const root = document.documentElement;
  if (theme === "system") {
    const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "dark" : "light";
  } else {
    root.dataset.theme = theme;
  }
}

export function initThemeWatcher(): void {
  const mq = window.matchMedia("(prefers-color-scheme: dark)");
  mq.addEventListener("change", () => {
    if ((state.settings?.theme ?? "system") === "system") applyTheme("system");
  });
}

export async function refreshSettingsState(): Promise<void> {
  await loadSettings();
  applyTheme(state.settings?.theme ?? "system");
}
