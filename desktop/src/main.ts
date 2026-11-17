/** Application entry: shell, navigation, routing and bootstrap. */

import "./styles/theme.css";
import "./styles/layout.css";
import "./styles/components.css";
import "./styles/pdf.css";

import { api, inTauri } from "./api";
import { clear, h, icon } from "./dom";
import { t } from "./i18n.ts";
import { setLang } from "./lang.ts";
import {
  loadProjects,
  on,
  refreshJob,
  refreshOcrStatus,
  refreshRunStatus,
  refreshVisualStatus,
  saveSettings,
  selectProject,
  selectedProject,
  setView,
  state,
  toast,
  emit,
} from "./state";
import type { View } from "./state";
import type { ServicesStatus } from "./types";
import { mountToastHost } from "./components/ui";
import {
  applyTheme,
  initThemeWatcher,
  openSettings,
  refreshSettingsState,
} from "./components/settings";
import { installDemoMode } from "./demo";
import {
  hasViewport,
  rememberViewport,
  restoreViewport,
} from "./navigation";
import { mountVerkefni } from "./views/verkefni";
import { mountNidurstodur } from "./views/nidurstodur";
import { mountTeikningayfirferd } from "./views/teikningayfirferd";
import { mountV2Dev } from "./views/v2dev";
import { mountPilot } from "./views/pilot";

/** Local analysis services as probed at start-up; the sidebar footer names OCR from this. */
let footServices: ServicesStatus | null = null;

const BASE_NAV: { view: View; icon: string; labelKey: string }[] = [
  { view: "verkefni", icon: "projects", labelKey: "nav.projects" },
  { view: "nidurstodur", icon: "results", labelKey: "nav.results" },
  { view: "teikningayfirferd", icon: "review", labelKey: "nav.review" },
];

function buildShell(navItems: typeof BASE_NAV): { sidebar: HTMLElement; topbar: HTMLElement; host: HTMLElement } {
  const brand = h(
    "div",
    { class: "brand" },
    h("div", { class: "brand-mark", text: "TY" }),
    h(
      "div",
      {},
      h("div", { class: "brand-title", text: t("app.name") }),
      h("div", { class: "brand-sub", text: t("app.tagline") }),
    ),
  );

  const nav = h("div", { class: "nav" });
  nav.appendChild(h("div", { class: "nav-label", text: t("nav.section.workspace") }));
  const navButtons = new Map<View, HTMLElement>();
  for (const item of navItems) {
    const btn = h(
      "button",
      { class: "nav-item", on: { click: () => setView(item.view) } },
      icon(item.icon, 18),
      h("span", { text: t(item.labelKey) }),
    );
    navButtons.set(item.view, btn);
    nav.appendChild(btn);
  }

  const sidebarProject = h("div", { class: "sidebar-project" });
  const engineDot = h("span", { class: "dot" });
  const engineText = h("span", { text: t("app.engineCheck") });
  const sidebarFoot = h(
    "div",
    { class: "sidebar-foot" },
    sidebarProject,
    h("div", { class: "engine-status" }, engineDot, engineText),
  );

  const sidebar = h("aside", { class: "sidebar" }, brand, nav, sidebarFoot);

  const titleEl = h("h1");
  const subtitleEl = h("span");
  const projectSelect = h("select", {
    class: "select",
    style: { width: "260px" },
    on: {
      change: (e) => {
        const id = (e.target as HTMLSelectElement).value;
        if (id) void selectProject(id);
      },
    },
  }) as HTMLSelectElement;

  const themeBtn = h(
    "button",
    {
      class: "btn ghost icon-only",
      title: t("nav.theme"),
      on: {
        click: async () => {
          const order = ["system", "light", "dark"];
          const current = state.settings?.theme ?? "system";
          const next = order[(order.indexOf(current) + 1) % order.length] as
            | "system"
            | "light"
            | "dark";
          await saveSettings({ theme: next });
          applyTheme(next);
          updateThemeIcon(next);
        },
      },
    },
    icon("settings", 17),
  );

  const updateThemeIcon = (theme: string) => {
    clear(themeBtn);
    // The theme control must never render the settings gear: that icon belongs
    // solely to the one "Stillingar" entry. System theme uses a monitor icon so
    // the toolbar shows exactly one gear.
    themeBtn.appendChild(
      icon(theme === "dark" ? "moon" : theme === "light" ? "sun" : "monitor", 17),
    );
  };

  const settingsBtn = h(
    "button",
    { class: "btn ghost icon-only", title: t("nav.settings"), on: { click: () => openSettings() } },
    icon("settings", 17),
  );

  const topbar = h(
    "header",
    { class: "topbar" },
    h("div", { class: "topbar-title" }, titleEl, subtitleEl),
    h("div", { class: "topbar-spacer" }),
    projectSelect,
    themeBtn,
    settingsBtn,
  );

  const host = h("div", { class: "view-host" });
  const vProjects = h("div");
  const vResults = h("div");
  const vReview = h("div");
  const vV2Dev = h("div");
  const vPilot = h("div");
  // Mount the DEV panel ONLY when the backend confirms the V2 development
  // runtime is enabled (BIM_V2_DEV=1). Otherwise it is never mounted and stays
  // hidden, so it can never appear in a normal or installed process.
  const v2DevOn = navItems.some((item) => item.view === "v2dev");
  if (!v2DevOn) vV2Dev.style.display = "none";
  const pilotOn = navItems.some((item) => item.view === "pilot");
  if (!pilotOn) vPilot.style.display = "none";
  host.append(vProjects, vResults, vReview, vV2Dev, vPilot);
  mountVerkefni(vProjects);
  mountNidurstodur(vResults);
  mountTeikningayfirferd(vReview);
  if (v2DevOn) mountV2Dev(vV2Dev);
  if (pilotOn) mountPilot(vPilot);

  const views: Record<View, HTMLElement> = {
    verkefni: vProjects,
    nidurstodur: vResults,
    teikningayfirferd: vReview,
    v2dev: vV2Dev,
    pilot: vPilot,
  };

  // The view roots are mounted once and the `.content` root of each page is the
  // actual scroll container. Track the previously applied route here so the
  // position can be captured before the view is hidden, and restored after it is
  // shown again (Results -> Drawing Review -> Results). This deliberately does
  // not rely on the browser window history: the Tauri shell has no router.
  let appliedView: View | null = null;
  let appliedProjectId: string | null = null;
  let cancelRestore: (() => void) | null = null;

  const applyRoute = () => {
    const entering = appliedView !== state.view;
    if (entering && appliedView) {
      cancelRestore?.();
      cancelRestore = null;
      // A Results page replaced by its short loading card during a contract
      // reload must not overwrite a good snapshot with the transient zero.
      const resultsLoading =
        appliedView === "nidurstodur" &&
        (state.contractLoading || appliedProjectId !== state.selectedProjectId);
      if (!resultsLoading) {
        rememberViewport(
          appliedView,
          appliedProjectId,
          views[appliedView],
          appliedView === "nidurstodur" ? state.selection.findingKey : null,
        );
      }
    }

    for (const item of navItems) {
      const active = state.view === item.view;
      navButtons.get(item.view)?.classList.toggle("active", active);
      const el = views[item.view];
      el.style.display = active ? "" : "none";
    }

    if (entering) {
      if (state.view === "nidurstodur") {
        if (state.returningFromReview && hasViewport("nidurstodur", state.selectedProjectId)) {
          cancelRestore = restoreViewport(
            "nidurstodur",
            state.selectedProjectId,
            views.nidurstodur,
            {
              anchorSelector: "[data-finding-key]",
              isPending: () => state.contractLoading,
            },
          );
        } else {
          // A fresh visit (from Verkefni, after a project switch, or with no
          // saved position) starts at the top.
          views.nidurstodur.scrollTop = 0;
        }
        state.returningFromReview = false;
      } else {
        // Entering another view starts at its top. The review workspace has a
        // fixed root and scrolls internally, so this is a harmless no-op there.
        views[state.view].scrollTop = 0;
      }
    }
    appliedView = state.view;
    appliedProjectId = state.selectedProjectId;

    const titleKey = navItems.find((n) => n.view === state.view)?.labelKey ?? "app.name";
    titleEl.textContent = t(titleKey);
    subtitleEl.textContent = t("app.tagline");
    if (state.view === "teikningayfirferd") subtitleEl.textContent = t("review.subtitle");
    if (state.view === "nidurstodur") subtitleEl.textContent = t("results.subtitle");
  };

  const renderProjectSelect = () => {
    clear(projectSelect);
    if (state.projects.length === 0) {
      projectSelect.appendChild(
        h("option", { attrs: { value: "" }, text: t("projects.empty.title") }),
      );
      projectSelect.setAttribute("disabled", "disabled");
    } else {
      projectSelect.removeAttribute("disabled");
      projectSelect.appendChild(h("option", { attrs: { value: "" }, text: t("common.noneSelected") }));
      for (const p of state.projects) {
        projectSelect.appendChild(
          h("option", {
            attrs: {
              value: p.id,
              ...(state.selectedProjectId === p.id ? { selected: "selected" } : {}),
            },
            text: p.name,
          }),
        );
      }
      if (state.selectedProjectId) projectSelect.value = state.selectedProjectId;
    }
  };

  const renderSidebarFoot = () => {
    const project = selectedProject();
    clear(sidebarProject);
    if (project) {
      sidebarProject.append(h("span", { text: `${t("projects.title")}: ` }), h("b", { text: project.name }));
    } else {
      sidebarProject.append(h("span", { text: t("projects.empty.title") }));
    }
    const diag = state.diagnostics;
    engineDot.className = `dot ${diag?.engine_importable ? "ok" : "bad"}`;
    clear(engineText);
    const ocrService = footServices?.services.find((s) => s.key === "ocr");
    const ocrText = ocrService ? ` · ${t(ocrService.available ? "sidebar.ocrReady" : "sidebar.ocrMissing")}` : "";
    engineText.append(
      diag?.engine_importable
        ? `${t("settings.diag.engineImportable")} · PyMuPDF ${diag.pymupdf_version ?? "?"} · Shapely ${diag.shapely_version ?? "?"}${ocrText}`
        : t("error.bridgeFailed"),
    );
  };

  on("route", applyRoute);
  on("project", () => {
    if (appliedProjectId !== null && appliedProjectId !== state.selectedProjectId) {
      // A pending restore belongs to the previous project's Results page. Cancel
      // it before the new project's data replaces that page.
      cancelRestore?.();
      cancelRestore = null;
      appliedProjectId = state.selectedProjectId;
      views[state.view].scrollTop = 0;
    }
  });
  on("projects", renderProjectSelect);
  on("project", () => {
    renderProjectSelect();
    renderSidebarFoot();
  });
  on("settings", () => updateThemeIcon(state.settings?.theme ?? "system"));

  applyRoute();
  renderProjectSelect();
  renderSidebarFoot();
  updateThemeIcon(state.settings?.theme ?? "system");

  return { sidebar, topbar, host };
}

async function bootstrap(): Promise<void> {
  const app = document.getElementById("app");
  if (!app) return;

  installDemoMode();

  // EV-15A: read the persisted locale before the first render so the first
  // paint is already in the chosen language. A missing, empty or invalid value
  // is Icelandic (`normalizeLang`).
  await refreshSettingsState();
  setLang(state.settings?.locale);

  const navItems: typeof BASE_NAV = [...BASE_NAV];
  if (inTauri()) {
    try {
      state.v2Available = await api.v2Available();
    } catch {
      // A missing capability must never break the normal shell.
    }
    try {
      if (await api.v2DevAvailable()) {
        state.v2DevAvailable = true;
        navItems.push({ view: "v2dev", icon: "review", labelKey: "V2 DEV" });
      }
    } catch {
      // A missing development tool must never break the normal shell.
    }
    try {
      const qualification = await api.qualificationCapability();
      if (qualification.available) {
        navItems.push({ view: "pilot", icon: "review", labelKey: "nav.pilot" });
      }
    } catch {
      // A missing qualification capability must never break the normal shell.
    }
  }
  const { sidebar, topbar, host } = buildShell(navItems);
  const main = h("div", { class: "main" }, topbar, host);
  const shell = h("div", { class: "app-shell" }, sidebar, main);
  const toastHost = h("div");
  clear(app);
  app.classList.remove("app-loading");
  app.style.display = "";
  app.append(shell, toastHost);
  mountToastHost(toastHost);

  initThemeWatcher();
  applyTheme(state.settings?.theme ?? "system");

  try {
    state.diagnostics = await api.diagnostics();
    emit("project");
    if (!state.diagnostics.startup_ok) {
      toast(state.diagnostics.startup_message_is || t("error.startupFailed"), "error");
    }
  } catch {
    state.diagnostics = null;
  }
  // The footer also names the local OCR service (the probe Settings shows); a failed probe
  // leaves the footer as it was.
  api
    .servicesStatus(null)
    .then((info) => {
      footServices = info;
      emit("project"); // re-renders the sidebar footer
    })
    .catch(() => undefined);

  await loadProjects();
  if (!state.selectedProjectId && state.projects.length > 0) {
    await selectProject(state.projects[0].id);
  } else if (state.selectedProjectId) {
    state.statusLoading = true;
    try {
      await Promise.all([
        refreshRunStatus(),
        refreshVisualStatus(),
        refreshOcrStatus(),
        refreshJob(),
      ]);
    } finally {
      state.statusLoading = false;
    }
  }
  if (!inTauri()) {
    // Demo mode: keep the review workspace populated for inspection.
    if (!state.selection.findingKey && state.contract?.findings.length) {
      const first = state.contract.findings[0];
      state.selection = { ...state.selection, findingKey: `${first.kind}:${first.finding_id}` };
    }
  }
  emit("route", "project", "contract", "selection");
}

void bootstrap();
