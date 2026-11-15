/**
 * EV-15A-F: language-switch safety contract.
 *
 * The language switch reloads the window, so it must never discard unsaved
 * input and must never leave a half-applied language:
 *  - the dirty guard detects an unsaved Settings value (and a typed API key);
 *  - the switch aborts, without saving or applying anything, when the pending
 *    review draft could not be stored, and when the locale save failed;
 *  - the resume toast keeps its pinned Icelandic source sentence and has an
 *    English branch;
 *  - assistant suggestion chips display the interface language but always send
 *    the Icelandic question.
 *
 * Runs with Node only: `node --experimental-strip-types`.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { en } from "../src/i18n_en.ts";
import { is } from "../src/i18n.ts";
import { getLang, setLang } from "../src/lang.ts";
import { performLanguageSwitch, settingsDirty } from "../src/language_switch.ts";
import { ASSISTANT_EXAMPLE_DEFINITIONS, assistantChips } from "../src/assistant_examples.ts";

const here = dirname(fileURLToPath(import.meta.url));

// ---------------------------------------------------------------------------
// 1. Dirty detection for the Settings drawer
// ---------------------------------------------------------------------------
const clean = {
  pythonPath: "",
  engineDir: "C:\\engines\\bim_review_engine",
  apiKey: "",
  savedPythonPath: null,
  savedEngineDir: "C:\\engines\\bim_review_engine",
};

assert.equal(settingsDirty(clean), false, "a clean drawer needs no guard");
assert.equal(
  settingsDirty({ ...clean, pythonPath: "C:\\python\\python.exe" }),
  true,
  "a changed Python path is unsaved input",
);
assert.equal(
  settingsDirty({ ...clean, engineDir: "D:\\other\\bim_review_engine" }),
  true,
  "a changed engine directory is unsaved input",
);
assert.equal(
  settingsDirty({ ...clean, apiKey: "sk-typed-but-unsaved" }),
  true,
  "a typed API key is unsaved input",
);
assert.equal(
  settingsDirty({ ...clean, apiKey: "   " }),
  false,
  "a whitespace-only key field is not a pending key",
);
assert.equal(
  settingsDirty({ ...clean, pythonPath: "   " }),
  false,
  "a whitespace-only path equals the unset saved value",
);
assert.equal(
  settingsDirty({ ...clean, pythonPath: "  C:\\python\\python.exe  ", savedPythonPath: "C:\\python\\python.exe" }),
  false,
  "paths are compared the way the save path trims them",
);
assert.equal(
  settingsDirty({
    pythonPath: "",
    engineDir: "",
    apiKey: "",
    savedPythonPath: undefined,
    savedEngineDir: undefined,
  }),
  false,
  "not-yet-loaded settings compare as unset",
);

// ---------------------------------------------------------------------------
// 2. The switch never applies anything after a failure
// ---------------------------------------------------------------------------
{
  const order = [];
  let persisted = "is";
  const outcome = await performLanguageSwitch({
    value: "en",
    flushPendingReviewDraft: () => {
      order.push("flush");
      return false;
    },
    saveLocale: async () => {
      order.push("save");
      persisted = "en";
    },
    persistedLocale: () => persisted,
    applyLanguage: (value) => order.push(`apply:${value}`),
    reload: () => order.push("reload"),
  });
  assert.equal(outcome, "draft_not_saved", "a failed draft flush aborts the switch");
  assert.deepEqual(order, ["flush"], "nothing is saved, applied or reloaded after a failed flush");
  assert.equal(persisted, "is", "the persisted locale is unchanged after a failed flush");
}

{
  const order = [];
  let persisted = "is";
  const outcome = await performLanguageSwitch({
    value: "en",
    flushPendingReviewDraft: () => {
      order.push("flush");
      return true;
    },
    saveLocale: async () => {
      order.push("save");
    },
    persistedLocale: () => persisted,
    applyLanguage: (value) => order.push(`apply:${value}`),
    reload: () => order.push("reload"),
  });
  assert.equal(outcome, "save_failed", "a failed locale save aborts the switch");
  assert.deepEqual(order, ["flush", "save"], "the language is not applied and nothing reloads");
  assert.equal(persisted, "is", "the persisted locale is unchanged after a failed save");
}

{
  const order = [];
  let persisted = "is";
  const outcome = await performLanguageSwitch({
    value: "en",
    flushPendingReviewDraft: () => {
      order.push("flush");
      return true;
    },
    saveLocale: async () => {
      order.push("save");
      persisted = "en";
    },
    persistedLocale: () => persisted,
    applyLanguage: (value) => order.push(`apply:${value}`),
    reload: () => order.push("reload"),
  });
  assert.equal(outcome, "switched", "a clean switch applies the language and reloads");
  assert.deepEqual(
    order,
    ["flush", "save", "apply:en", "reload"],
    "the draft is flushed before the locale is saved, so nothing is half-applied",
  );
}

// ---------------------------------------------------------------------------
// 3. The resume toast: pinned Icelandic literal plus an English branch
// ---------------------------------------------------------------------------
const stateSource = readFileSync(join(here, "..", "src", "state.ts"), "utf8");
const pinnedResume = /Beiðni um að halda greiningu áfram send/;
assert.ok(
  pinnedResume.test(stateSource),
  "the pinned resume-toast sentence must stay in state.ts",
);
assert.match(
  stateSource,
  /getLang\(\) === "en"[\s\S]{0,120}state\.resumeRequested/,
  "the resume toast has an English branch that uses the new key",
);
assert.equal(
  is["state.resumeRequested"],
  "Beiðni um að halda greiningu áfram send.",
  "the Icelandic state.resumeRequested value is the pinned sentence",
);
assert.equal(typeof en["state.resumeRequested"], "string", "the English resume key exists");
assert.notEqual(
  en["state.resumeRequested"],
  is["state.resumeRequested"],
  "the English resume toast is translated",
);
assert.match(en["state.resumeRequested"], /continue/i, "the English toast says a continue request was sent");

// ---------------------------------------------------------------------------
// 4. Assistant chips: interface-language label, Icelandic sent question
// ---------------------------------------------------------------------------
const supported = new Set(ASSISTANT_EXAMPLE_DEFINITIONS.map((definition) => definition.id));
assert.ok(supported.size >= 8, "every curated assistant intent is declared");

for (const language of ["is", "en"]) {
  setLang(language);
  const chips = assistantChips(supported, []);
  assert.equal(chips.length, supported.size, `every curated chip is offered (${language})`);
  for (const chip of chips) {
    const definition = ASSISTANT_EXAMPLE_DEFINITIONS.find((entry) => entry.id === chip.id);
    assert.ok(definition, `chip ${chip.id} has a definition`);
    assert.equal(
      chip.question,
      is[definition.key],
      `chip ${chip.id} sends the Icelandic question in ${language}`,
    );
    assert.equal(
      chip.label,
      language === "en" ? en[definition.key] : is[definition.key],
      `chip ${chip.id} displays the ${language} label`,
    );
  }
}

setLang("en");
const englishChips = assistantChips(supported, []);
assert.ok(
  englishChips.some((chip) => chip.label !== chip.question),
  "English mode shows English label text while the sent question stays Icelandic",
);
setLang("is");
assert.equal(getLang(), "is", "the test restores the Icelandic default");

const fallback = [{ id: "custom.intent", question: "Spurning frá vélinni?" }];
assert.deepEqual(
  assistantChips(new Set(), fallback),
  [{ id: "custom.intent", label: "Spurning frá vélinni?", question: "Spurning frá vélinni?" }],
  "an unsupported curated set falls back to the engine's own examples unchanged",
);

console.log("language switch safety: PASS");
