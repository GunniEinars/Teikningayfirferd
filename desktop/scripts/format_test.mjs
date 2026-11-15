// EV-16B-1: display-path formatting regression tests.
//
// Display-only: the Windows extended-length prefix is stripped for the user,
// while the stored and transmitted path is unchanged.

import assert from "node:assert/strict";
import { displayPath, shortenPath } from "../src/format.ts";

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
