/**
 * PHASE 1D: pure review-draft persistence contract.
 *
 * Imported from production source (not a copied implementation) and exercised
 * against a fake Storage-like object so the node test proves the exact write,
 * load, expiry, conflict and failure behaviour without a browser.
 */

import assert from "node:assert/strict";

import {
  REVIEW_DRAFT_MAX_NOTE,
  REVIEW_DRAFT_PREFIX,
  REVIEW_DRAFT_TTL_MS,
  clearDraft,
  draftKey,
  loadDraft,
  loadDraftDetailed,
  saveDraft,
  sweepExpired,
} from "../src/review_draft_store.ts";

class FakeStorage {
  constructor(entries = []) {
    this.map = new Map(entries);
  }
  get length() {
    return this.map.size;
  }
  key(index) {
    return [...this.map.keys()][index] ?? null;
  }
  getItem(key) {
    return this.map.has(key) ? this.map.get(key) : null;
  }
  setItem(key, value) {
    this.map.set(key, String(value));
  }
  removeItem(key) {
    this.map.delete(key);
  }
}

const throwingStorage = {
  get length() {
    throw new Error("denied");
  },
  key() {
    throw new Error("denied");
  },
  getItem() {
    throw new Error("denied");
  },
  setItem() {
    throw new Error("denied");
  },
  removeItem() {
    throw new Error("denied");
  },
};

const NOW = 1_800_000_000_000;
const KEY = draftKey("prj-a", "run-1", "visual_finding:7");
const base = {
  status: "unreviewed",
  note: "",
  baseRevision: 3,
  savedAt: NOW,
  savedStatus: "unreviewed",
  dirty: true,
};

// 1. Save/load round trip preserves exactly the stored fields.
{
  const storage = new FakeStorage();
  const note = "Athugasemd sem á að endurheimtast.";
  assert.equal(
    saveDraft(storage, KEY, { ...base, note, status: "accepted" }),
    true,
    "a dirty draft with a note is stored",
  );
  const loaded = loadDraft(storage, KEY, { currentRevision: 3, nowMs: NOW });
  assert.deepEqual(loaded, {
    version: 1,
    status: "accepted",
    note,
    baseRevision: 3,
    savedAt: NOW,
  });
  const raw = JSON.parse(storage.getItem(KEY));
  assert.deepEqual(Object.keys(raw).sort(), ["baseRevision", "note", "savedAt", "status", "version"]);
}

// 2. Empty note + unchanged status is not a draft and removes an older entry.
{
  const storage = new FakeStorage();
  saveDraft(storage, KEY, { ...base, note: "eldra drög" });
  assert.notEqual(storage.getItem(KEY), null);
  assert.equal(
    saveDraft(storage, KEY, { ...base, note: "   ", savedAt: NOW + 1 }),
    false,
    "empty unchanged draft is not stored",
  );
  assert.equal(storage.getItem(KEY), null, "the older entry is removed");
}

// 3. A status-only change is meaningful and is stored.
{
  const storage = new FakeStorage();
  assert.equal(
    saveDraft(storage, KEY, { ...base, note: "", status: "rejected", savedStatus: "unreviewed" }),
    true,
  );
  assert.equal(loadDraft(storage, KEY, { currentRevision: 3, nowMs: NOW }).status, "rejected");
}

// 4. A changed finding revision drops the draft and removes it.
{
  const storage = new FakeStorage();
  saveDraft(storage, KEY, { ...base, note: "gömul drög" });
  const result = loadDraftDetailed(storage, KEY, { currentRevision: 4, nowMs: NOW });
  assert.equal(result.draft, null);
  assert.equal(result.reason, "revision_mismatch");
  assert.equal(storage.getItem(KEY), null, "a conflicting draft is not kept");
}

// 5. A draft older than 14 days is dropped and removed.
{
  const storage = new FakeStorage();
  saveDraft(storage, KEY, { ...base, note: "gömul drög", savedAt: NOW - REVIEW_DRAFT_TTL_MS - 1 });
  const result = loadDraftDetailed(storage, KEY, {
    currentRevision: 3,
    nowMs: NOW,
  });
  assert.equal(result.draft, null);
  assert.equal(result.reason, "expired");
  assert.equal(storage.getItem(KEY), null);
}

// 5b. Exactly at the TTL boundary is still valid.
{
  const storage = new FakeStorage();
  saveDraft(storage, KEY, { ...base, note: "drög", savedAt: NOW - REVIEW_DRAFT_TTL_MS });
  assert.notEqual(loadDraft(storage, KEY, { currentRevision: 3, nowMs: NOW }), null);
}

// 6. Corrupt/invalid JSON or schema is dropped and removed.
{
  const storage = new FakeStorage([[KEY, "{not json"]]);
  const result = loadDraftDetailed(storage, KEY, { currentRevision: 3, nowMs: NOW });
  assert.equal(result.draft, null);
  assert.equal(result.reason, "invalid");
  assert.equal(storage.getItem(KEY), null);

  const wrongVersion = new FakeStorage([
    [KEY, JSON.stringify({ version: 2, status: "accepted", note: "x", baseRevision: 3, savedAt: NOW })],
  ]);
  assert.equal(loadDraft(wrongVersion, KEY, { currentRevision: 3, nowMs: NOW }), null);
  assert.equal(wrongVersion.getItem(KEY), null);
}

// 7. Oversize notes are refused, never truncated, and never throw.
{
  const storage = new FakeStorage();
  assert.equal(
    saveDraft(storage, KEY, { ...base, note: "x".repeat(REVIEW_DRAFT_MAX_NOTE + 1) }),
    false,
    "oversize note is refused",
  );
  assert.equal(storage.getItem(KEY), null);
  assert.equal(
    saveDraft(storage, KEY, { ...base, note: "x".repeat(REVIEW_DRAFT_MAX_NOTE) }),
    true,
    "the exact limit is accepted",
  );
}

// 8. Storage denial/quota never propagates.
{
  assert.doesNotThrow(() =>
    saveDraft(throwingStorage, KEY, { ...base, note: "drög" }),
  );
  assert.equal(saveDraft(throwingStorage, KEY, { ...base, note: "drög" }), false);
  assert.equal(loadDraft(throwingStorage, KEY, { currentRevision: 3, nowMs: NOW }), null);
  assert.doesNotThrow(() => clearDraft(throwingStorage, KEY));
  assert.doesNotThrow(() => sweepExpired(throwingStorage, NOW));
}

// 9. sweepExpired removes only expired/invalid prefixed keys.
{
  const validKey = draftKey("prj-a", "run-1", "visual_finding:8");
  const expiredKey = draftKey("prj-b", "run-2", "visual_finding:9");
  const invalidKey = `${REVIEW_DRAFT_PREFIX}prj-c:run-3:broken`;
  const userKey = "bim.unrelated.settings";
  const storage = new FakeStorage([
    [validKey, JSON.stringify({ version: 1, status: "accepted", note: "x", baseRevision: 1, savedAt: NOW })],
    [
      expiredKey,
      JSON.stringify({
        version: 1,
        status: "accepted",
        note: "x",
        baseRevision: 1,
        savedAt: NOW - REVIEW_DRAFT_TTL_MS - 1,
      }),
    ],
    [invalidKey, "{broken"],
    [userKey, JSON.stringify({ ended: NOW - REVIEW_DRAFT_TTL_MS * 10 })],
  ]);
  assert.equal(sweepExpired(storage, NOW), 2);
  assert.notEqual(storage.getItem(validKey), null, "a valid draft survives the sweep");
  assert.equal(storage.getItem(expiredKey), null, "an expired draft is removed");
  assert.equal(storage.getItem(invalidKey), null, "invalid prefixed JSON is removed");
  assert.notEqual(storage.getItem(userKey), null, "a non-prefixed key is never touched");
}

// 10. Keys are distinct per project, run and finding.
{
  const a = draftKey("prj-a", "run-1", "visual_finding:1");
  const b = draftKey("prj-b", "run-1", "visual_finding:1");
  const c = draftKey("prj-a", "run-2", "visual_finding:1");
  const d = draftKey("prj-a", "run-1", "visual_finding:2");
  assert.equal(new Set([a, b, c, d]).size, 4);
  assert.ok(a.startsWith(REVIEW_DRAFT_PREFIX));
  assert.equal(a, "bim.reviewDraft.v1:prj-a:run-1:visual_finding:1");
}

// 11. A non-prefixed key is never written, even if a caller passes one.
{
  const storage = new FakeStorage();
  assert.equal(saveDraft(storage, "user:key", { ...base, note: "x" }), false);
  assert.equal(storage.length, 0);
}

// 12. EV-14G F2: a failed removal is reported, so the caller can keep the
// knowledge that the discarded entry is still stored (and must not be reloaded).
{
  const refusing = new FakeStorage([[KEY, JSON.stringify({ version: 1, status: "accepted", note: "x", baseRevision: 3, savedAt: NOW })]]);
  refusing.removeItem = () => {
    throw new Error("denied");
  };
  assert.equal(clearDraft(refusing, KEY), false, "a failed removal is reported");
  assert.notEqual(refusing.getItem(KEY), null, "the stored copy is still there");

  const ok = new FakeStorage([[KEY, "x"]]);
  assert.equal(clearDraft(ok, KEY), true, "a successful removal is reported");
  assert.equal(ok.getItem(KEY), null);
  assert.equal(clearDraft(ok, "user:key"), true, "a non-prefixed key needs no removal");
}

console.log("review draft store contract: PASS");
