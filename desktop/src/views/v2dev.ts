/**
 * V2 development runtime panel (Phase 7) — DEV-only.
 *
 * This view is mounted only when the backend reports the V2 development runtime
 * is explicitly enabled (`BIM_V2_DEV=1` in the application process). In a normal
 * or installed production process `v2_dev_available` is false, so the navigation
 * entry and this panel never appear and no V2 code runs.
 *
 * It presents the engine's honest execution-vs-coverage report. It never
 * presents a technically completed execution as a completed engineering review:
 * `execution_status` and `engineering_complete` are shown as distinct signals.
 */

import { api } from "../api";
import { clear, h } from "../dom";
import { on, selectedProject, toast } from "../state";
import type { V2DevRoundReport, V2DevRunResult } from "../types";

function label(key: string, value: unknown): HTMLElement {
  return h(
    "div",
    { class: "v2dev-row" },
    h("span", { class: "v2dev-key", text: key }),
    h("span", { class: "v2dev-val", text: String(value) }),
  );
}

function findingsList(report: V2DevRoundReport): HTMLElement {
  if (!report.findings || report.findings.length === 0) {
    return h("div", { class: "v2dev-muted", text: "Engar tillögur (findings)." });
  }
  const list = h("div", { class: "v2dev-list" });
  for (const f of report.findings as Array<Record<string, unknown>>) {
    list.appendChild(
      h("div", {
        class: "v2dev-item",
        text: `${String(f.element)}: ${(f.values as unknown[])?.join(" vs ") ?? ""}`,
      }),
    );
  }
  return list;
}

function questionsList(report: V2DevRoundReport): HTMLElement {
  if (!report.open_questions || report.open_questions.length === 0) {
    return h("div", { class: "v2dev-muted", text: "Engar opnar spurningar." });
  }
  const list = h("div", { class: "v2dev-list" });
  for (const q of report.open_questions) {
    list.appendChild(
      h("div", { class: "v2dev-item", text: `[${q.origin}] ${q.statement || q.question_id}` }),
    );
  }
  return list;
}

function renderReport(target: HTMLElement, report: V2DevRoundReport, heading: string): void {
  target.appendChild(h("h3", { text: heading }));
  const badge = report.engineering_complete
    ? h("span", { class: "v2dev-badge ok", text: "Engineering review complete" })
    : h("span", { class: "v2dev-badge warn", text: "Coverage PARTIAL — review not complete" });
  target.appendChild(badge);
  target.appendChild(label("execution_status", report.execution_status));
  target.appendChild(label("engineering_complete", report.engineering_complete));
  target.appendChild(label("partial_coverage", report.partial_coverage));
  target.appendChild(label("necessary_follow_ups", report.necessary_follow_ups));
  target.appendChild(label("unnecessary_follow_ups", report.unnecessary_follow_ups));
  target.appendChild(label("provider_requests", report.provider_requests));
  target.appendChild(
    label("provider_outcomes", JSON.stringify(report.provider_outcomes ?? {})),
  );
  target.appendChild(
    label("durable_counts", JSON.stringify(report.durable_counts ?? {})),
  );
  target.appendChild(label("content_fingerprint", report.content_fingerprint));
  target.appendChild(h("div", { class: "v2dev-sub", text: "Opnar spurningar" }));
  target.appendChild(questionsList(report));
  target.appendChild(h("div", { class: "v2dev-sub", text: "Tillögur" }));
  target.appendChild(findingsList(report));
}

export function mountV2Dev(el: HTMLElement): void {
  el.className = "view v2dev-view";
  const body = h("div", { class: "content" });

  const actions = h(
    "div",
    { class: "v2dev-actions" },
    h("button", {
      class: "btn",
      text: "Keyra V2 (native)",
      on: { click: () => void run(body, { mock: false }) },
    }),
    h("button", {
      class: "btn",
      text: "Keyra V2 (mock provider)",
      on: { click: () => void run(body, { mock: true }) },
    }),
    h("button", {
      class: "btn ghost",
      text: "Staða",
      on: { click: () => void status(body) },
    }),
  );

  const shell = h(
    "div",
    { class: "v2dev-shell" },
    h("div", { class: "v2dev-title", text: "V2 (DEV) — innbyggð greining" }),
    h("div", {
      class: "v2dev-note",
      text:
        "DEV-only: krefst BIM_V2_DEV=1. Notar eingöngu offline mock-provider; " +
        "engu er sent og engin framleiðslugögn eru snert.",
    }),
    actions,
    body,
  );

  const render = () => {
    clear(el);
    el.appendChild(shell);
    if (!selectedProject()) {
      clear(body);
      body.appendChild(h("div", { class: "v2dev-muted", text: "Veldu verkefni." }));
    }
  };
  on("project", render);
  render();
}

async function run(body: HTMLElement, options: { mock: boolean }): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  clear(body);
  body.appendChild(h("div", { text: "Keyri V2 greiningu…" }));
  try {
    const result: V2DevRunResult = await api.v2DevRun(project.id, options);
    clear(body);
    if (result.rounds && result.rounds.length > 0) {
      result.rounds.forEach((r, i) =>
        renderReport(body, r, `Umferð ${i + 1} / ${result.rounds?.length}`),
      );
    } else {
      renderReport(body, result, "Niðurstaða");
    }
  } catch (err) {
    clear(body);
    body.appendChild(h("div", { class: "v2dev-error", text: `Villa: ${String(err)}` }));
    toast(String(err), "error");
  }
}

async function status(body: HTMLElement): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  clear(body);
  try {
    const st = await api.v2DevStatus(project.id);
    body.appendChild(h("h3", { text: "Durable staða" }));
    body.appendChild(label("available", st.available));
    body.appendChild(label("status", st.status ?? "—"));
    body.appendChild(label("counts", JSON.stringify(st.counts ?? {})));
    body.appendChild(label("content_fingerprint", st.content_fingerprint ?? "—"));
  } catch (err) {
    body.appendChild(h("div", { class: "v2dev-error", text: `Villa: ${String(err)}` }));
  }
}
