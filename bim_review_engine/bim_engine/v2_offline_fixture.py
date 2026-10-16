"""DEV-only structured offline provider-response fixture (normal V2 desktop route).

The V2 engineering analysis mode (``v2_analysis_mode.ANALYSIS_MODE_V2_ENGINEERING``)
is reachable through the *normal* desktop workflow (``start_analysis`` -> Rust job
runner -> ``bim_bridge.py pipeline --step visual --analysis-mode v2_engineering``).
That route constructs **no live provider**: it dispatches nothing unless an
explicit DEV-only offline fixture supplies the model-like readings. Without a
fixture the pass is deterministic synthesis only, so the model-localized
``GRID A-B`` reading (and therefore the interpreted discrepancy) cannot occur.

This module owns the **structured response-file** that closes that gap. It is
deliberately a *data* interface — a versioned JSON document confined to an
authorized synthetic root, validated against the expected provider-response
schema and bound to the run's source/acquisition identities — **not** an
arbitrary ``module:attr`` Python import. No provider credential is read, no
network call is made, and an absent/malformed/incompatible fixture fails closed
(leaving the engineering questions unresolved), never falling back to a live
provider.

Fixture document (JSON)::

    {
      "fixture_version": "1.0.0",
      "kind": "v2_offline_provider_responses",
      "bindings": {
        "page_uids": ["<page_uid>", ...],           # required, non-empty
        "source_fingerprints": {"<page_uid>": "<sha256>", ...}   # optional
      },
      "responses": {
        "<request_fingerprint>": {"observations": [...]},
        "<task_kind>:<page_uid>": {"observations": [...]},
        "<task_kind>": {"observations": [...]}
      }
    }

The ``responses`` keys are the *same* lookup keys the shipped
:class:`bim_engine.vision.ScriptedVisionProvider` already supports (request
fingerprint, then ``task_kind:page_uid``, then ``task_kind``), so the existing
structured response-file interface is reused rather than reinvented. Each value
is either the provider-response JSON object or its JSON-encoded string; it must
carry an ``observations`` list. The real schema validator
(:mod:`bim_engine.visual_schema`) remains the sole authority on whether an
observation is usable — this module only rejects a structurally impossible
fixture.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .storage import Database
from .v2_dev_runtime import (
    ENV_V2_SYNTHETIC_ROOTS,
    V2DevError,
    authorize_synthetic_path,
    require_dev,
)

#: The supported fixture-document version (the shape/semantics below).
V2_OFFLINE_FIXTURE_VERSION = "1.0.0"
#: A short, stable tag for the fixture kind; guards against a wrong JSON file.
V2_OFFLINE_FIXTURE_KIND = "v2_offline_provider_responses"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class V2OfflineFixtureError(V2DevError):
    """Raised when a DEV offline fixture is absent, malformed, unsafe or unbound."""


@dataclass(frozen=True)
class OfflineFixture:
    """A validated, source-bound DEV offline provider-response fixture."""

    fixture_version: str
    responses: Mapping[str, str]
    page_uids: frozenset[str]
    source_fingerprints: Mapping[str, str]
    path: str

    def to_provenance(self) -> dict[str, Any]:
        """A bounded, non-confidential provenance record for the analysis-mode event."""
        return {
            "kind": "offline_responses",
            "fixture_version": self.fixture_version,
            "page_count": len(self.page_uids),
            "response_keys": sorted(self.responses),
        }


def _normalize_response(value: Any, *, key: str) -> str:
    """Return a provider-response JSON *string*, or fail closed."""
    text: str
    if isinstance(value, str):
        text = value
    elif isinstance(value, Mapping):
        text = json.dumps(value, ensure_ascii=False)
    else:
        raise V2OfflineFixtureError(
            f"fixture response {key!r} must be a JSON object or a JSON string"
        )
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise V2OfflineFixtureError(
            f"fixture response {key!r} is not valid JSON: {exc}"
        ) from exc
    if not isinstance(parsed, dict) or not isinstance(parsed.get("observations"), list):
        raise V2OfflineFixtureError(
            f"fixture response {key!r} must be a JSON object with an "
            "'observations' list (the provider-response schema)"
        )
    return text


def load_offline_fixture(
    path: Any, env: Mapping[str, str] | None = None
) -> OfflineFixture:
    """Load and validate a DEV offline fixture (fail closed).

    Enforces, in order, before returning anything:

    * the DEV gate (``BIM_V2_DEV=1``);
    * the file's real path resolves inside an authorized synthetic root and not
      inside a known installed/portable production root (symlinks/junctions are
      resolved first);
    * the file exists, is a regular file, and is a JSON object of the expected
      version/kind;
    * every response is a provider-response JSON object (``observations`` list);
    * the required, non-empty source binding (``page_uids``) is present.
    """
    require_dev(env)
    try:
        safe_path = authorize_synthetic_path(path, env)
    except V2DevError as exc:
        raise V2OfflineFixtureError(str(exc)) from exc
    if not safe_path.is_file():
        raise V2OfflineFixtureError(
            f"offline fixture file not found: {safe_path}"
        )
    try:
        document = json.loads(safe_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - surfaced as a fail-closed refusal
        raise V2OfflineFixtureError(
            f"offline fixture is not valid JSON: {exc}"
        ) from exc
    if not isinstance(document, dict):
        raise V2OfflineFixtureError("offline fixture must be a JSON object")

    version = str(document.get("fixture_version") or "")
    if version != V2_OFFLINE_FIXTURE_VERSION:
        raise V2OfflineFixtureError(
            f"unsupported offline fixture_version {version!r}; expected "
            f"{V2_OFFLINE_FIXTURE_VERSION!r}"
        )
    kind = str(document.get("kind") or "")
    if kind != V2_OFFLINE_FIXTURE_KIND:
        raise V2OfflineFixtureError(
            f"unsupported offline fixture kind {kind!r}; expected "
            f"{V2_OFFLINE_FIXTURE_KIND!r}"
        )

    raw_responses = document.get("responses")
    if not isinstance(raw_responses, dict) or not raw_responses:
        raise V2OfflineFixtureError(
            "offline fixture 'responses' must be a non-empty JSON object"
        )
    responses: dict[str, str] = {}
    for key, value in raw_responses.items():
        key_str = str(key or "")
        if not key_str:
            raise V2OfflineFixtureError("offline fixture response keys must be non-empty")
        responses[key_str] = _normalize_response(value, key=key_str)

    bindings = document.get("bindings")
    if not isinstance(bindings, dict):
        raise V2OfflineFixtureError(
            "offline fixture must declare 'bindings' with the source/acquisition "
            "identities it is valid for"
        )
    raw_page_uids = bindings.get("page_uids")
    if (
        not isinstance(raw_page_uids, list)
        or not raw_page_uids
        or not all(isinstance(u, str) and u for u in raw_page_uids)
    ):
        raise V2OfflineFixtureError(
            "offline fixture 'bindings.page_uids' must be a non-empty list of page ids"
        )
    page_uids = frozenset(raw_page_uids)

    source_fingerprints: dict[str, str] = {}
    raw_fps = bindings.get("source_fingerprints")
    if raw_fps is not None:
        if not isinstance(raw_fps, dict):
            raise V2OfflineFixtureError(
                "offline fixture 'bindings.source_fingerprints' must be an object"
            )
        for page, sha in raw_fps.items():
            page_str, sha_str = str(page or ""), str(sha or "").lower()
            if not page_str or not _SHA256_RE.match(sha_str):
                raise V2OfflineFixtureError(
                    "offline fixture 'bindings.source_fingerprints' entries must map "
                    "a page id to a lowercase sha256"
                )
            source_fingerprints[page_str] = sha_str

    return OfflineFixture(
        fixture_version=version,
        responses=responses,
        page_uids=page_uids,
        source_fingerprints=source_fingerprints,
        path=str(safe_path),
    )


def page_source_identities(
    db: Database, run_id: str
) -> tuple[frozenset[str], dict[str, str]]:
    """The run's ``(page_uids, {page_uid: source_sha256})`` acquisition identity.

    Derived from the persisted ``run_pages``/``pages`` rows — the same
    ``(page_uid, source_file_sha256)`` pairs the V2 evidence snapshot binds a run
    to (``EvidenceSnapshot.page_source_fingerprints``). Read-only.
    """
    rows = db.conn.execute(
        """
        SELECT rp.page_uid AS page_uid, p.sha256 AS sha256
        FROM run_pages rp
        JOIN pages p ON p.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        """,
        (run_id,),
    ).fetchall()
    page_uids = frozenset(str(r["page_uid"]) for r in rows)
    fingerprints = {
        str(r["page_uid"]): str(r["sha256"] or "") for r in rows if r["sha256"]
    }
    return page_uids, fingerprints


def verify_offline_fixture(
    fixture: OfflineFixture,
    *,
    page_uids: frozenset[str],
    source_fingerprints: Mapping[str, str],
) -> None:
    """Fail closed unless the fixture is bound to this run's source identities.

    The fixture's declared ``page_uids`` must exactly match the run's page set
    (so a response keyed by ``task_kind``/``task_kind:page_uid`` can never be
    applied to an unintended page), and — when the fixture declares
    ``source_fingerprints`` — every declared fingerprint must match the run's
    current source bytes. A changed source file therefore invalidates the fixture
    rather than silently reusing a stale reading.
    """
    if set(page_uids) != set(fixture.page_uids):
        raise V2OfflineFixtureError(
            "the offline fixture is not bound to this run's pages "
            f"(fixture has {len(fixture.page_uids)}, run has {len(page_uids)}); "
            "refusing to apply it"
        )
    for page, expected in fixture.source_fingerprints.items():
        actual = str(source_fingerprints.get(page) or "")
        if actual != expected:
            raise V2OfflineFixtureError(
                f"the offline fixture's source fingerprint for page {page!r} does not "
                "match the run's current source bytes; refusing to apply it"
            )


__all__ = [
    "V2_OFFLINE_FIXTURE_VERSION",
    "V2_OFFLINE_FIXTURE_KIND",
    "V2OfflineFixtureError",
    "OfflineFixture",
    "load_offline_fixture",
    "page_source_identities",
    "verify_offline_fixture",
]
