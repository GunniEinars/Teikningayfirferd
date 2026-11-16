// EV-16B-1: display-path formatting regression tests.
//
// Display-only: the Windows extended-length prefix is stripped for the user,
// while the stored and transmitted path is unchanged.

import assert from "node:assert/strict";
import { displayPath, formatDate, formatDateIcelandic, formatDateShort, formatDateTime, shortenPath } from "../src/format.ts";
import { setLang } from "../src/lang.ts";

assert.equal(
  displayPath("\\\\?\\C:\\drawings\\set"),
  "C:\\drawings\\set",
  "a \\\\?\\ drive path loses only the extended-length prefix",
);
assert.equal(
  displayPath("\\\\?\\UNC\\server\\share\\set"),
  "\\\\server\\share\\set",
  "a \\\\?\\UNC\\ path becomes a normal UNC path",
);
assert.equal(displayPath("C:\\drawings\\set"), "C:\\drawings\\set");
assert.equal(displayPath("\\\\server\\share\\set"), "\\\\server\\share\\set");
assert.equal(displayPath(""), "");

assert.equal(
  shortenPath("\\\\?\\C:\\a\\b", 64),
  "C:\\a\\b",
  "shortenPath never shows the extended-length prefix",
);
const long = `\\\\?\\C:\\${"segment\\".repeat(12)}last.pdf`;
const shortened = shortenPath(long, 46);
assert.ok(!shortened.startsWith("\\\\?"), `${shortened} must not start with \\\\?`);
assert.ok(shortened.includes("last.pdf"), "the trailing segment is kept");
assert.ok(shortenPath("", 64) === "–");

console.log("display path: 8 assertions passed");

// EV-15B-5: Icelandic writes an ordinal dot after the day, English does not; the persisted
// Icelandic form never changes with the interface language.
const when = "2026-11-01T13:05:00";
setLang("is");
assert.match(formatDate(when), /^1\. \S+ 2026$/, "Icelandic keeps the ordinal dot");
assert.match(formatDateTime(when), /^1\. \S+ 2026 kl\. 13:05$/);
setLang("en");
assert.match(formatDate(when), /^1 [A-Za-z]+ 2026$/, "English has no ordinal dot");
assert.match(formatDateShort(when), /^1 [A-Za-z]+.? 2026$/);
assert.match(formatDateTime(when), /^1 [A-Za-z]+.? 2026 at 13:05$/);
assert.match(formatDateIcelandic(when), /^1\. \S+ 2026$/, "persisted dates stay Icelandic in English");
assert.equal(formatDate(null), "–");
setLang("is");
console.log("date format: Icelandic ordinal dot, English without, persisted form unchanged");
