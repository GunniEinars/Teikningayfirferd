"""Phase 3 deterministic detection rules.

Every rule is a pure function of the stored Phase 2 evidence (identities,
references, markers, anchors, relationship graph). Rules never call a model, the
network, or the clock. Each rule declares explicit applicability and exclusions
and records an auditable evaluation for every scope it examined.

Rules implemented:

* R-A1  conflicting drawing identity (filename vs title block)
* R-B1  conflicting marker-to-target relationships on one drawing
* R-C1  source/target section-detail identity (deferred to visual analysis)
* R-D1  missing / unresolved / malformed / external target references
* R-E1  duplicate drawing identity (two sheets claiming one number)
* R-E2  conflicting target identification (>=2 exact candidates)
* R-F1  reciprocal marker mismatch (narrow, known-marker-kind only)
* R-G1  numbering/reference consistency across connected sheets (deferred)
* R-H1  drawing-set identity convention
* R-I1  duplicate/conflicting printed value over one measured extent
* R-D2  repeat-observed OCR documentary reference needing reviewer confirmation
* R-J1  consecutive dimension-chain sum vs its parallel overall dimension

Deliberately conservative: a rule that cannot prove a contradiction records an
uncertainty outcome instead of manufacturing a finding.
"""

from __future__ import annotations

import collections
import json
import re

from .constants import (
    AMBIGUOUS,
    CAT_DUPLICATE,
    CAT_IDENTITY,
    CAT_MARKER_TARGET,
    CAT_NUMBERING,
    CAT_OCR_DOCUMENTARY,
    CAT_RELATIONSHIP,
    CAT_SECTION_DETAIL,
    CAT_SET,
    CAT_UNRESOLVED,
    CONF_POSSIBLE,
    CONF_STRONG,
    CONF_VERIFIED,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_DEFERRED_VISUAL,
    EVAL_INSUFFICIENT,
    EVAL_NOT_APPLICABLE,
    MARKER_DETAIL,
    MARKER_ELEVATION,
    MARKER_SECTION,
    MARKER_VIEW,
    REF_BODY,
    REF_CALLOUT,
    REF_NOTE,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    SEV_INQUIRY,
    SEV_WARNING,
    SIDE_SOURCE,
    SIDE_TARGET,
)
from .findings import (
    EvidenceRef,
    FindingCandidate,
    Rule,
    RuleContext,
    RuleResult,
    join_is,
    make_candidate,
)
from .dimension_chain import DimensionChainClosure
from .dimension_chain_member import ChainMemberContradiction
from .duplicate_dimension import DuplicateDimensionConsistency
from .foundation_pads import FoundationPadTypeConsistency
from .opening_schedule import OpeningScheduleCoverage
from .opening_property_consistency import OpeningPropertyConsistency
from .level_consistency import LevelElevationConsistency
from .index_store import stable_hash
from .ocr_documentary_qualification import (
    build_ocr_documentary_qualification,
    run_has_raster_pages,
)
from .profiles import norm_identifier


def _project_scope_accessor(ctx: RuleContext, rows: list):
    """EV-9E: choose the project field that actually separates this set.

    The printed project number is preferred. Some sets print a constant job
    number there and the project name separately; only then is the printed
    project name used. ``None`` means no positive evidence of more than one
    project, so the caller must not split (and must not lose recall).
    """
    def _short_name(page_uid: str | None) -> str:
        # The printed "project" slot is often a whole title-block line
        # ("Verkhluti | street | postal code | phase | discipline | ...").
        # It may separate unrelated projects only when it is a short, stable
        # project label; a composite line must not split a real set.
        value = ctx.project_name_key(page_uid)
        return value if len(value) <= 32 else ""

    for accessor in (ctx.project_key, _short_name):
        values = {accessor(row["page_uid"]) for row in rows}
        values.discard("")
        if len(values) >= 2:
            return accessor
    return None

_KNOWN_MARKER_KINDS = (MARKER_SECTION, MARKER_DETAIL, MARKER_ELEVATION, MARKER_VIEW)
_RESOLVED = (RESOLVED_UNIQUE, RESOLVED_SELF)


def _parts(identifier: str) -> tuple[str, ...]:
    # Both dash-separated (77031-TC-902) and dot-separated (C50.030) sheet
    # numbers are structured identifiers. A dot is a component separator for
    # convention purposes, not part of one opaque token.
    return tuple(
        part for part in re.split(r"[-.]", norm_identifier(identifier)) if part
    )


def _series(identifier: str) -> str:
    return "-".join(_parts(identifier)[:4])


def _identity_raw_text(ident) -> str | None:
    """The admitted printed token, including separators that normalization drops."""
    try:
        evidence = json.loads(ident["evidence_json"] or "{}")
    except (TypeError, ValueError):
        return None
    normalized = ident["normalized_identifier"] or norm_identifier(
        ident["full_identifier"] or ""
    )
    for hypothesis in evidence.get("identifier_hypotheses") or []:
        if not hypothesis.get("admitted"):
            continue
        if not str(hypothesis.get("source", "")).startswith("titleblock"):
            continue
        if (
            hypothesis.get("normalized") == normalized
            or norm_identifier(hypothesis.get("value") or "") == normalized
        ):
            return hypothesis.get("raw_text") or hypothesis.get("value")
    return None


def _convention_parts(identifier: str, raw_text: str | None = None) -> tuple[str, ...]:
    """Split an identifier for convention purposes without losing drawn spaces.

    Normalization removes whitespace inside a token, so ``R6 041`` would look
    like a single component. For a convention comparison only, a whitespace run
    that separates two alphanumeric groups is a component boundary; the
    identifier itself is never rewritten.
    """
    if raw_text:
        spaced = re.sub(r"(?<=[A-Za-z0-9])\s+(?=[A-Za-z0-9])", "-", raw_text.strip())
        parts = tuple(p for p in re.split(r"[-.]", norm_identifier(spaced)) if p)
        if len(parts) > 1:
            return parts
    return _parts(identifier)


def _convention_signature(parts: tuple[str, ...]) -> tuple[str, ...]:
    signature = []
    for part in parts:
        has_digit = any(ch.isdigit() for ch in part)
        has_alpha = any(ch.isalpha() for ch in part)
        if has_digit and not has_alpha:
            signature.append("n")
        elif has_alpha and has_digit:
            signature.append("a")
        elif has_alpha:
            signature.append("x")
        else:
            signature.append("?")
    return tuple(signature)


_BODY_REFERENCE_TYPES = (REF_BODY, REF_NOTE)


def _series_family(prefix: str | None) -> str:
    """The alphabetic series letter(s) of a drawing-series prefix."""
    return "".join(ch for ch in str(prefix or "") if ch.isalpha()).upper()


def _body_series_prefix(ref, prefixes) -> str | None:
    """Derive the drawing-series prefix for a printed body-text reference.

    Compact identifiers lose their separator during normalization (``P0 000`` ->
    ``P0000``), so the normal R-D1 prefix split would treat them as one opaque
    token and classify every such reference as external. For body-text
    references only, the printed raw token is used: an explicit separator gives
    the series directly; a compact token (``B201``) uses the longest imported
    series prefix it starts with. A body code that shares no printed series with
    the set remains external and creates no finding.
    """

    raw = str(ref["raw_identifier"] or "").strip()
    if not raw:
        return None
    parts = _convention_parts(raw, raw)
    if len(parts) >= 2:
        return parts[0]
    normalized = norm_identifier(raw)
    candidates = [
        prefix
        for prefix in prefixes
        if normalized.startswith(prefix) and any(ch.isdigit() for ch in prefix)
    ]
    return max(candidates, key=len) if candidates else None


def _edit_distance_le1(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(1 for x, y in zip(a, b) if x != y) == 1
    # length differs by one
    short, long = (a, b) if len(a) < len(b) else (b, a)
    i = j = 0
    diff = 0
    while i < len(short) and j < len(long):
        if short[i] != long[j]:
            diff += 1
            if diff > 1:
                return False
            j += 1
        else:
            i += 1
            j += 1
    return True


def _one_edit_apart(a: str, b: str) -> bool:
    """One substitution, insertion, deletion or adjacent transposition.

    EV-11A: the phase's own printed-typo example (``21031`` referenced as
    ``21013``) is an adjacent transposition of the last two digits. That is one
    typo operation but two Levenshtein edits, so the short-prefix gate accepts a
    single adjacent transposition as a meaningful one-edit typo as well.
    """

    if _edit_distance_le1(a, b):
        return True
    if len(a) != len(b) or len(a) < 2:
        return False
    differences = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return bool(
        len(differences) == 2
        and differences[1] == differences[0] + 1
        and a[differences[0]] == b[differences[1]]
        and a[differences[1]] == b[differences[0]]
    )


# EV-11A: an edit-distance "near miss" on a 1-3 character prefix says nothing
# (almost any short code is within one edit of some other short code). A typo
# comparison is meaningful only when both prefixes are long enough. The phase
# sets the floor at four characters and asks for the minimum to be chosen from
# the measurements: the 13 adjudicated false ``foreign_typo`` findings have
# prefixes of 1-4 characters (``BP``, ``R``, ``11`` and the 4-character type
# code ``A500``), while the planted real typo prefix is five (``21031`` /
# ``21013``). Five is therefore the smallest length that separates every
# measured false positive from the real typo; four would still admit ``A500``.
# The stricter gate can only turn a finding into a clean external reference, so
# it cannot create a finding.
_MIN_TYPO_PREFIX_LEN = 5


def _resolved(ref) -> bool:
    return ref["resolution_status"] in _RESOLVED and ref["resolved_target_page_uid"]


# ---------------------------------------------------------------------------
# A. Conflicting drawing identity
# ---------------------------------------------------------------------------


class IdentitySourceDisagreement(Rule):
    rule_id = "R-A1"
    rule_version = "3.1.0"
    category = CAT_IDENTITY
    title_is = "Ósamræmi í auðkenni teikningar (skráarnafn á móti titilblokkar)"
    description_is = (
        "Ber saman auðkenni sem lesið er úr skráarnafni og auðkenni sem lesið er "
        "úr titilblokk sömu teikningar. Aðeins er flaggað þegar bæði auðkennin "
        "finnast og eru ekki eins eftir eðlilega staðfæringu."
    )
    default_severity = SEV_WARNING
    requires = ("drawing_identities",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        for ident in ctx.identities:
            puid = ident["page_uid"]
            fn = ident["filename_identifier"]
            tb = ident["titleblock_identifier"]
            if not ident["full_identifier"] or ident["identifier_source"] == "none":
                # An unqualified OCR candidate is preserved as evidence but is
                # not an authoritative identity; it must not create a
                # filename-vs-title-block finding.
                result.add_eval(
                    "drawing", puid, EVAL_NOT_APPLICABLE, examined=1,
                    reason="Engin staðfest auðkennislind er til að bera saman.",
                )
                continue
            if not fn or not tb:
                result.add_eval(
                    "drawing", puid, EVAL_NOT_APPLICABLE, examined=1,
                    reason="Aðeins önnur auðkennslind fannst (skráarnafn eða titilblokkur).",
                )
                continue
            if norm_identifier(fn) == norm_identifier(tb):
                result.add_eval("drawing", puid, EVAL_CLEAN, examined=1, applicable=1)
                continue

            # Candidate: two independent sources disagree. Evidence preserves the
            # exact title-block span(s) and the file-name token.
            from .findings import EvidenceRef  # local import avoids import cycle noise

            evidence: list[EvidenceRef] = [
                EvidenceRef(
                    side=SIDE_SOURCE,
                    role="filename",
                    anchor_text=fn,
                    page_uid=puid,
                    rel_path=ctx.rel_path(puid),
                    target_identifier=fn,
                    note="Auðkenni lesið úr skráarnafni.",
                )
            ]
            field_rows = ctx.db.conn.execute(
                "SELECT field_key_hash FROM titleblock_fields "
                "WHERE run_id = ? AND page_uid = ? AND field_key = 'drawing_number'",
                (ctx.run_id, puid),
            ).fetchall()
            for field_row in field_rows:
                for a in ctx.store.get_anchors(ctx.run_id, "titleblock_field", field_row["field_key_hash"]):
                    evidence.append(
                        EvidenceRef(
                            side=SIDE_SOURCE,
                            role=f"titleblock:{a['role']}",
                            anchor_text=a["anchor_text"],
                            page_uid=puid,
                            rel_path=ctx.rel_path(puid),
                            block_no=a["block_no"],
                            line_no=a["line_no"],
                            span_no=a["span_no"],
                            anchor_key=a["anchor_key"],
                            target_identifier=tb,
                            x0=a["x0"],
                            y0=a["y0"],
                            x1=a["x1"],
                            y1=a["y1"],
                            ordinal=len(evidence),
                        )
                    )
            result.add_eval(
                "drawing", puid, EVAL_CANDIDATE, examined=1, applicable=1,
                reason="Skráarnafn og titilblokkur gefa ólík auðkenni.",
            )
            result.candidates.append(
                make_candidate(
                    self,
                    confidence=CONF_VERIFIED,
                    severity=SEV_WARNING,
                    title_is=self.title_is,
                    summary_is=(
                        f"Auðkenni teikningar {ctx.drawing_id(puid) or puid} er ósamræmi: "
                        f"skráarnafn segir „{fn}“ en titilblokkur segir „{tb}“."
                    ),
                    detail_is=(
                        f"Á blaðinu {ctx.rel_path(puid)} (auðkenni {ctx.drawing_id(puid)}) "
                        f"les skráarnafn auðkennið „{fn}“ og titilblokkarreitur "
                        f"„Nr. teikningar“ auðkennið „{tb}“. Tvær óháðar auðkennslindir "
                        f"stangast á; hvorug er sjálfkrafa látin ráða."
                    ),
                    reviewer_action_is=(
                        "Berðu saman skráarnafn og reitinn „Nr. teikningar“ í titilblokk "
                        "og staðfestu hvort auðkennið á að vera."
                    ),
                    uncertainty_is="Staðfesting krefst mannlegrar yfirferðar.",
                    source_identifier=ctx.drawing_id(puid),
                    target_identifiers=[tb, fn],
                    comparison={"filename_identifier": fn, "titleblock_identifier": tb},
                    fingerprint_seed=("identity_disagreement", puid, norm_identifier(tb), norm_identifier(fn)),
                    group_key=stable_hash("group", self.rule_id, puid),
                    drawings=[
                        ctx.drawing_ref("source", puid, 0),
                    ],
                    evidence=evidence,
                )
            )
        return result


# ---------------------------------------------------------------------------
# B. Conflicting marker-to-target relationships
# ---------------------------------------------------------------------------


class MarkerTargetConflict(Rule):
    rule_id = "R-B1"
    rule_version = "3.1.0"
    category = CAT_MARKER_TARGET
    title_is = "Sama merki vísar á fleiri en eina markteikningu"
    description_is = (
        "Innan eins blaðs og sama þekktar merkisgerðar er sama merki (t.d. "
        "sniðnúmer) notað fyrir fleiri en eina markteikningu sem auðkennd er á "
        "blaðinu. Sama prentaða númer getur endurtekið sér á mismunandi "
        "teikningum; það eitt og sér er ekki ósamræmi. Þegar merkjagerð er "
        "óþekkt (t.d. ásmerki eða óauðkennt tölumerki) er ekki dregin sú ályktun "
        "að um ósamræmi sé að ræða heldur er atvikið skráð sem ófullnægjandi "
        "merkjagögn (CR31)."
    )
    default_severity = SEV_INQUIRY
    requires = ("markers", "references")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        groups: dict[tuple, list] = collections.defaultdict(list)
        for ref in ctx.refs:
            if ref["reference_type"] != REF_CALLOUT or ref["marker_id"] is None:
                continue
            marker = ctx.marker_by_id.get(ref["marker_id"])
            if marker is None or not marker["marker_label"]:
                continue
            groups[(ref["page_uid"], marker["marker_kind"], marker["marker_label"])].append((ref, marker))

        for key in sorted(groups, key=lambda k: (k[0], k[1], k[2])):
            page_uid, kind, label = key
            pairs = groups[key]
            scope_key = f"{page_uid}|{kind}|{label}"
            resolved = [(r, m) for (r, m) in pairs if _resolved(r)]
            targets = sorted({r["normalized_identifier"] for (r, _m) in resolved})
            if len(pairs) < 2 or len(targets) < 2:
                result.add_eval(
                    "marker_group", scope_key, EVAL_CLEAN, examined=len(pairs), applicable=1,
                )
                continue
            kind_known = kind in _KNOWN_MARKER_KINDS
            if not kind_known:
                # CR31 finding precision.  A printed detail number can legitimately
                # repeat on different sheets, and an unidentified marker (grid
                # bubble, view label, unlabelled number) has no established
                # marker system.  The same label on two target sheets is therefore
                # *not* evidence of a contradiction.  The observation is kept as
                # insufficient evidence, never as a finding.
                result.add_eval(
                    "marker_group", scope_key, EVAL_INSUFFICIENT, examined=len(pairs),
                    applicable=0,
                    reason=(
                        "Merkjagerð er óþekkt; sama tölumerki á fleiri en eina "
                        "markteikningu er ekki sjálfkrafa ósamræmi. Merkið gæti "
                        "verið ásmerki, sýnarmerki eða endurtekið deilinúmer á "
                        "annarri teikningu. Engin niðurstaða er dregin."
                    ),
                    details={
                        "marker_kind": kind,
                        "marker_label": label,
                        "targets": targets,
                        "disposition": "insufficient_marker_kind_evidence",
                    },
                )
                continue
            confidence, severity = CONF_STRONG, SEV_WARNING
            uncertainty = None

            result.add_eval(
                "marker_group", scope_key, EVAL_CANDIDATE, examined=len(pairs), applicable=1,
                reason=f"Merki „{label}“ vísar á {len(targets)} markteikningar.",
            )
            evidence = []
            for (ref, marker) in sorted(resolved, key=lambda p: (p[0]["reference_key"])):
                evidence.extend(ctx.marker_evidence(marker, SIDE_SOURCE))
                evidence.extend(ctx.reference_evidence(ref, SIDE_TARGET, "target"))
            locs = ", ".join(
                f"({m['x0']:.0f}, {m['y0']:.0f})" for (_r, m) in sorted(
                    resolved, key=lambda p: p[1]["y0"]
                )
            )
            drawings = [ctx.drawing_ref("source", page_uid, 0)]
            seen_t = set()
            for (ref, _m) in sorted(resolved, key=lambda p: p[0]["normalized_identifier"]):
                tp = ref["resolved_target_page_uid"]
                if tp and tp not in seen_t:
                    seen_t.add(tp)
                    drawings.append(ctx.drawing_ref("target", tp, len(drawings)))
            result.candidates.append(
                make_candidate(
                    self,
                    confidence=confidence,
                    severity=severity,
                    title_is=self.title_is,
                    summary_is=(
                        f"Á teikningunni {ctx.drawing_id(page_uid) or page_uid} vísar "
                        f"merki „{label}“ á {len(targets)} mismunandi markteikningar."
                    ),
                    detail_is=(
                        f"Á blaðinu {ctx.rel_path(page_uid)} er merki „{label}“ (gerð: {kind}) "
                        f"notað fyrir eftirfarandi markteikningar: {join_is(targets)}. "
                        f"Staðsetningar merkja á blaðinu: {locs} (PDF-punktar, upphaf efst til vinstri). "
                        f"Merki með sama númeri ætti að vísa á eina og sömu teikningu innan sama samhengis."
                    ),
                    reviewer_action_is=(
                        "Opnaðu blaðið, finndu merkin og berðu saman hvaða snið/séð hvert "
                        "merki vísar á. Athugaðu hvort endurnúmera þurfi merkin."
                    ),
                    uncertainty_is=uncertainty,
                    source_identifier=ctx.drawing_id(page_uid),
                    target_identifiers=targets,
                    comparison={"marker_label": label, "marker_kind": kind, "targets": targets},
                    fingerprint_seed=("marker_target_conflict", page_uid, kind, label, tuple(targets)),
                    group_key=stable_hash("group", self.rule_id, page_uid),
                    drawings=drawings,
                    evidence=evidence,
                )
            )
        return result


# ---------------------------------------------------------------------------
# C. Inconsistent section/detail identification (deferred)
# ---------------------------------------------------------------------------


class ViewMarkerIdentity(Rule):
    rule_id = "R-C1"
    rule_version = "3.0.0"
    category = CAT_SECTION_DETAIL
    title_is = "Samanburður merkis og séð/sniðs á markteikningu"
    description_is = (
        "Ber saman snið-/deilimerki á frumteikningu við auðkenni viðkomandi séðs/"
        "sniðs á markteikningunni. Frestað þar til til er sjálfstæð, heimiluð "
        "samsvörun milli merkis og marks sem gerir kleift að bera saman ólík auðkenni."
    )
    default_severity = SEV_INQUIRY
    requires = ("markers", "references")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        callouts = [r for r in ctx.refs if r["reference_type"] == REF_CALLOUT]
        result.add_eval(
            "run", ctx.run_id, EVAL_DEFERRED_VISUAL, examined=len(callouts), applicable=0,
            reason=(
                "Prentuð auðkenni markteikninga og einstakra séða/sniða eru skráð. "
                "Inntaka marktengingar krefst þess að auðkenni merkis á frumteikningu "
                "og auðkenni marksins séu þegar þau sömu; engin sjálfstæð samsvörun er "
                "til sem gerir kleift að bera saman ólík auðkenni. R-C1 er því frestað "
                "þar til slík samsvörun og andstæðuskilgreining er samþykkt; engin "
                "niðurstaða er dregin."
            ),
            details={"callout_references": len(callouts)},
        )
        return result


# ---------------------------------------------------------------------------
# D. Missing / unresolved / malformed / external target references
# ---------------------------------------------------------------------------


class UnresolvedReference(Rule):
    rule_id = "R-D1"
    rule_version = "3.5.0"
    category = CAT_UNRESOLVED
    title_is = "Óleyst eða ytri tilvísun í markteikningu"
    description_is = (
        "Flokkar tilvísanir sem ekki leystust: ytri/annars verkefnis, vantandi "
        "teikning innan safnsins, stytt/ógilt auðkenni eða tvíræður markteikning. "
        "Ytri tilvísun er ekki villa; aðrar eru lagðar til yfirferðar. Prentaðar "
        "tilvísanir í meginmáli (t.d. „sjá teikningu P0 000“) nota prentaða "
        "teikningaröð sína til að greina hvort markteikning vantar í safnið."
    )
    default_severity = SEV_INQUIRY
    requires = ("references", "reference_candidates")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        groups: dict[str, list] = collections.defaultdict(list)
        for ref in ctx.refs:
            if ref["resolution_status"] == AMBIGUOUS:
                # "Ambiguous" covers two very different situations. Only a
                # reference that matches >=2 sheets *exactly* is a duplicate
                # identity: there the drawing *is* in the collection, so R-D1
                # must not claim it is missing (R-E2 owns that case). An
                # ambiguity caused by partial matches alone is still a normal
                # unresolved reference and must keep its structural class
                # (malformed / missing / external).
                cands = ctx.store.iter_candidates(ctx.run_id, ref["reference_id"])
                exact_targets = {c["target_page_uid"] for c in cands
                                 if c["match_kind"] == "exact"}
                if len(exact_targets) >= 2:
                    result.add_eval(
                        "identifier", ref["normalized_identifier"], EVAL_INSUFFICIENT,
                        examined=len(cands), applicable=0,
                        reason=(
                            "Tilvísunin leysist í fleiri en eitt nákvæmt blað (tvíræð); "
                            "hún er metin af R-E2 en ekki sem vantandi teikning."
                        ),
                        details={"class": "ambiguous", "reference_key": ref["reference_key"]},
                    )
                    continue
            if ref["resolution_status"] not in _RESOLVED:
                groups[ref["normalized_identifier"]].append(ref)

        for ident in sorted(groups):
            refs = groups[ident]
            parts = _parts(ident)
            scope_key = ident
            if not parts:
                result.add_eval("identifier", scope_key, EVAL_INSUFFICIENT, examined=len(refs),
                                reason="Auðkenni er tómt eftir staðfæringu.")
                continue
            body_series = None
            body_ref = next(
                (
                    reference
                    for reference in refs
                    if reference["reference_type"] in _BODY_REFERENCE_TYPES
                ),
                None,
            )
            if body_ref is not None:
                body_series = _body_series_prefix(body_ref, ctx.collection_prefixes)
            if body_series:
                prefix = body_series
                family = _series_family(prefix)
                same_family = bool(family) and any(
                    _series_family(imported) == family
                    for imported in ctx.collection_prefixes
                )
                foreign = not (prefix in ctx.collection_prefixes or same_family)
                canonical = True
            else:
                prefix = parts[0]
                foreign = prefix not in ctx.collection_prefixes
                canonical = len(parts) == ctx.canonical_arity
            if foreign:
                near = [
                    p
                    for p in ctx.collection_prefixes
                    if len(prefix) >= _MIN_TYPO_PREFIX_LEN
                    and len(p) >= _MIN_TYPO_PREFIX_LEN
                    and _one_edit_apart(prefix, p)
                ]
                if not ctx.collection_prefixes:
                    # EV-11A: with no extracted sheet number there is no
                    # collection identity to compare against. Calling every
                    # reference ``external`` would be a vacuous clean result;
                    # the honest outcome is "could not check".
                    result.add_eval(
                        "identifier",
                        scope_key,
                        EVAL_INSUFFICIENT,
                        examined=len(refs),
                        applicable=0,
                        reason=(
                            "Ekkert staðfært teikninganúmer er í safninu; ekki er "
                            "hægt að meta hvort tilvísunin vanti í safnið eða eigi "
                            "sér stað utan þess."
                        ),
                        details={"class": "identity_unavailable"},
                    )
                    continue
                if near:
                    cls, outcome = "foreign_typo", EVAL_CANDIDATE
                    reason = (
                        f"Forliður „{prefix}“ líkist verkefnanúmeri safnsins „{near[0]}“ "
                        f"en passar ekki; hugsanleg prentvilla eða tilvísun í annað verk."
                    )
                else:
                    cls, outcome = "external", EVAL_CLEAN
                    reason = (
                        f"Forliður „{prefix}“ passar ekki við verkefni safnsins; "
                        f"túlkað sem ytri/annars verkefnis tilvísun."
                    )
            elif not canonical:
                cls, outcome = "malformed", EVAL_CANDIDATE
                reason = (
                    f"Auðkennið hefur {len(parts)} hluta en væntanlegt er "
                    f"{ctx.canonical_arity}; líklega stytt eða ógilt."
                )
            else:
                cls, outcome = "missing", EVAL_CANDIDATE
                reason = "Auðkennið passar við verkefnið en engin slík teikning er í safninu."

            if outcome == EVAL_CLEAN:
                result.add_eval("identifier", scope_key, EVAL_CLEAN, examined=len(refs),
                                applicable=0, reason=reason)
                continue

            result.add_eval("identifier", scope_key, outcome, examined=len(refs), applicable=1,
                            reason=reason, details={"class": cls})
            result.candidates.append(self._candidate_for(ctx, cls, ident, refs, reason))
        return result

    def _candidate_for(self, ctx, cls: str, ident: str, refs: list, reason: str) -> FindingCandidate:
        # CR31 finding precision.  A target that is simply absent from the
        # *supplied subset* is document-completeness information, not an
        # engineering defect.  A malformed identifier or a foreign-project typo is
        # a genuine reference-quality question.  Both remain visible; only their
        # disposition and wording differ.
        disposition = (
            "document_completeness"
            if cls == "missing"
            else "reference_quality"
        )
        title = {
            "missing": "Tilvísun í teikningu sem er ekki í afhentu safninu",
            "malformed": "Stytt eða ógilt auðkenni í tilvísun",
            "foreign_typo": "Tilvísun með verkefnanúmeri sem passar ekki (hugsanleg prentvilla)",
        }[cls]
        summary = {
            "missing": (
                f"Tilvísun „{ident}“ passar við verkefnið en teikningin er ekki í "
                "afhenta teikningasafninu. Þetta er skjalleg lokaupplýsing, ekki "
                "staðfest hönnunarvilla."
            ),
            "malformed": f"Auðkennið „{ident}“ er stytt/ógilt og er ekki hægt að leysa með öruggum hætti.",
            "foreign_typo": f"Auðkennið „{ident}“ ber verkefnanúmer sem passar ekki við safnið.",
        }[cls]
        pages = []
        for r in refs:
            pages.append(ctx.rel_path(r["page_uid"]))
        evidence = []
        note = "Markteikningin er ekki í safninu; engin gögn á móti liggja fyrir."
        for r in sorted(refs, key=lambda x: (x["page_uid"], x["reference_key"])):
            for e in ctx.reference_evidence(r, SIDE_SOURCE, "target"):
                e.note = note
                evidence.append(e)
        drawings = []
        seen = set()
        for r in sorted(refs, key=lambda x: x["page_uid"]):
            if r["page_uid"] not in seen:
                seen.add(r["page_uid"])
                drawings.append(ctx.drawing_ref("source", r["page_uid"], len(drawings)))
        count_word = "einu sinni" if len(refs) == 1 else f"{len(refs)} sinnum"
        page_list = join_is(sorted(set(p for p in pages if p)))
        if disposition == "document_completeness":
            detail = (
                f"{reason} Tilvísunin kemur fyrir {count_word} í safninu, á "
                f"eftirfarandi blaði/blöðum: {page_list}. Afhent teikningasafn er "
                "hluti af stærra verkefni; teikning sem vantar í afhendingu er ekki "
                "sjálfkrafa röng tilvísun og ekki hönnunarvilla. Hún er skráð sem "
                "skjalleg lokaupplýsing svo hana sé ekki hægt að gleyma."
            )
            reviewer_action = (
                "Staðfestu hvort teikningin er í öðrum hluta verkefnisins eða "
                "öðrum faggreinapakka. Ekki breyta tilvísuninni nema auðkennið sé "
                "sannanlega rangt."
            )
        else:
            detail = (
                f"{reason} Tilvísunin kemur fyrir {count_word} í safninu, á eftirfarandi "
                f"blaði/blöðum: {page_list}. Túlkun er ekki staðfest; hvorki er fullyrt að "
                f"teikningunni sé ábótavant né að um raunverulega villu sé að ræða."
            )
            reviewer_action = (
                "Athugaðu hvort teikningin er í öðru verkhönnunarsafni eða öðrum "
                "faggreinapakka, eða hvort auðkennið er rangt/stytt í heimildateikningunni."
            )
        return make_candidate(
            self,
            confidence=CONF_POSSIBLE,
            severity=SEV_INQUIRY,
            title_is=title,
            summary_is=summary,
            detail_is=detail,
            reviewer_action_is=reviewer_action,
            uncertainty_is=(
                "Vantandi markteikning er ekki sjálfkrafa villa; tilvísun getur átt rétt "
                "á sér utan afhenta safnsins."
            ),
            source_identifier=None,
            target_identifiers=[ident],
            comparison={
                "identifier": ident,
                "class": cls,
                "disposition": disposition,
                "document_completeness": disposition == "document_completeness",
                "reference_count": len(refs),
            },
            fingerprint_seed=("unresolved_reference", ident, cls),
            group_key=stable_hash("group", self.rule_id, cls, _series(ident)),
            drawings=drawings,
            evidence=evidence,
        )


# ---------------------------------------------------------------------------
# E. Unexpected duplicate identifiers
# ---------------------------------------------------------------------------


class DuplicateDrawingIdentity(Rule):
    rule_id = "R-E1"
    rule_version = "3.3.2"
    category = CAT_DUPLICATE
    title_is = "Tvö blöð bera sama auðkenni teikningar"
    description_is = (
        "Tvö eða fleiri blöð í safninu hafa sama staðfærða auðkennisstreng. "
        "Slík endurtekning getur verið réttmæt (t.d. samantektarskrá og einstök "
        "blöð úr sama afhendingarsafni) en er auðkennisárekstur sem þarf að "
        "staðfesta. Þegar sömu auðkenni koma fyrir í endurtekinni framsetningu "
        "sama skjals er atvikið flokkað sem skjalseining (CR31), ekki sem mörg "
        "sjálfstæð verkfræðileg atvik."
    )
    default_severity = SEV_WARNING
    requires = ("drawing_identities",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        role_by_rel: dict[str, str] = {}
        try:
            # Reuse the existing source-document role classification.  It is a
            # read-only inference from persisted pages/identities, never an
            # exclusion decision.
            from .bulk_review import ROLE_COMPILED, build_document_roles

            roles = build_document_roles(ctx.db, ctx.run_id)
            role_by_rel = {
                str(item.get("rel_path") or ""): str(item.get("role") or "")
                for item in roles.get("files") or []
                if isinstance(item, dict)
            }
        except Exception:
            role_by_rel = {}
        by_id: dict[str, list] = collections.defaultdict(list)
        for ident in ctx.identities:
            norm = ident["normalized_identifier"]
            if norm:
                by_id[norm].append(ident)
        # EV-9E: the same printed number in two different projects is not a
        # duplicate sheet. Split only when at least two distinct printed
        # project numbers are present; missing project evidence never splits
        # the group (that would silently lose recall).
        scoped_by_id: dict[str, list] = {}
        norm_by_scope: dict[str, str] = {}
        project_by_scope: dict[str, str] = {}
        unknown_by_scope: dict[str, int] = {}
        for norm, rows in by_id.items():
            for project, group, split, n_unknown in self._scoped_identifier_groups(
                ctx, rows
            ):
                scope_key = f"{norm}@{project}" if split else norm
                scoped_by_id[scope_key] = group
                norm_by_scope[scope_key] = norm
                project_by_scope[scope_key] = project if split else ""
                unknown_by_scope[scope_key] = n_unknown
        for scope_key in sorted(scoped_by_id):
            rows = scoped_by_id[scope_key]
            norm = norm_by_scope[scope_key]
            scope_project = project_by_scope[scope_key]
            n_unknown = unknown_by_scope.get(scope_key, 0)
            pages = sorted({r["page_uid"] for r in rows})
            if len(pages) < 2:
                result.add_eval("identifier", scope_key, EVAL_CLEAN, examined=len(rows), applicable=1)
                continue
            scopes = []
            for row in rows:
                try:
                    evidence = json.loads(row["evidence_json"] or "{}")
                except (TypeError, ValueError):
                    evidence = {}
                scopes.append(evidence.get("set_identity_scope") or {})
            if scopes and all(
                scope.get("scope")
                == "repeated_drawing_number_with_distinct_sheet_codes"
                for scope in scopes
            ):
                # The printed number is set-wide; every page carries a distinct
                # secondary sheet code. This is how the producer identifies the
                # individual sheet, so it is not a duplicate-sheet conflict.
                result.add_eval(
                    "identifier",
                    scope_key,
                    EVAL_CLEAN,
                    examined=len(rows),
                    applicable=1,
                    reason=(
                        "Sama prentaða teikninganúmer er safnvítt en hvert blað ber "
                        "sérstakt aukakóða í sama reiti; ekki tvítekið blað."
                    ),
                )
                continue
            is_submission_context, context = self._duplicate_submission_context(
                ctx, rows, pages, role_by_rel
            )
            if is_submission_context:
                result.add_eval(
                    "identifier",
                    scope_key,
                    EVAL_CANDIDATE,
                    examined=len(rows),
                    applicable=1,
                    reason=(
                        "Sama auðkenni kemur fyrir í endurtekinni framsetningu sama "
                        "skjals (samantekt og/eða einstök blöð); flokkað sem "
                        "skjalseining, ekki sem sjálfstætt verkfræðilegt atvik."
                    ),
                    details={"disposition": "duplicate_submission_context", **context},
                )
                result.candidates.append(
                    self._submission_context_candidate(
                        ctx, norm, pages, context
                    )
                )
                continue
            result.add_eval("identifier", scope_key, EVAL_CANDIDATE, examined=len(rows), applicable=1,
                            reason=f"{len(pages)} blöð bera sama auðkenni.")
            drawings = [ctx.drawing_ref("source", p, i) for i, p in enumerate(pages)]
            paths = join_is([ctx.rel_path(p) for p in pages if p])
            result.candidates.append(
                make_candidate(
                    self,
                    confidence=CONF_VERIFIED,
                    severity=SEV_WARNING,
                    title_is=self.title_is,
                    summary_is=f"{len(pages)} blöð bera auðkennið „{norm}“.",
                    detail_is=(
                        f"Eftirfarandi blöð bera öll staðfærða auðkennið „{norm}“: {paths}. "
                        f"Ef um er að ræða endurtekin blöð er það réttmætt, en bæði "
                        f"margin séu skoðuð."
                        + (
                            f" Á {n_unknown} blöðum var verkefni ekki lesið; þau gætu "
                            f"tilheyrt öðru verkefni."
                            if n_unknown
                            else ""
                        )
                    ),
                    reviewer_action_is="Staðfestu hvort um endurtekningu eða auðkennisárekstur er að ræða.",
                    source_identifier=norm,
                    target_identifiers=[norm],
                    comparison={
                        "normalized_identifier": norm,
                        "pages": pages,
                        "disposition": "identifier_conflict",
                        **(
                            {"project_scope": scope_project}
                            if scope_project
                            else {}
                        ),
                        **(
                            {"unknown_project_pages": n_unknown}
                            if n_unknown
                            else {}
                        ),
                    },
                    fingerprint_seed=(
                        ("duplicate_identity", norm, scope_project)
                        if scope_project
                        else ("duplicate_identity", norm)
                    ),
                    group_key=stable_hash(
                        "group",
                        self.rule_id,
                        norm,
                        *((scope_project,) if scope_project else ()),
                    ),
                    drawings=drawings,
                )
            )
        return result

    def _scoped_identifier_groups(
        self, ctx: RuleContext, rows: list
    ) -> list[tuple[str, list, bool, int]]:
        """Split one repeated printed number by its printed project number.

        EV-9E: a family folder may hold unrelated projects. The same sheet-style
        number in two different projects is not a duplicate sheet. The split is
        made only when at least two distinct non-empty project numbers are
        present. EV-9E-R1: a page with no project reading may belong to any of
        them, so it joins EVERY project group (a wildcard) instead of forming a
        group of its own; missing evidence must not silently remove recall. The
        last tuple item is the number of such wildcard pages in the group.

        EV-14F: when a number has TWO OR MORE unread-project pages the same page
        pair would otherwise be reported once per project group (one fingerprint
        per scope for one pair). Two or more unattributable pages cannot be
        assigned to one project, so the whole number is reported once, unscoped,
        and ``unknown_project_pages`` carries the unread count. Zero or one
        unread page keeps the EV-9E-R1 behaviour above.
        """
        accessor = _project_scope_accessor(ctx, rows)
        if accessor is None:
            return [("", list(rows), False, 0)]
        grouped: dict[str, list] = collections.defaultdict(list)
        for row in rows:
            grouped[accessor(row["page_uid"])].append(row)
        wildcards = grouped.pop("", [])
        if len(wildcards) >= 2:
            return [("", list(rows), False, len(wildcards))]
        return [
            (project, grouped[project] + wildcards, True, len(wildcards))
            for project in sorted(grouped)
        ]

    def _duplicate_submission_context(
        self,
        ctx: RuleContext,
        rows: list,
        pages: list[str],
        role_by_rel: dict[str, str],
    ) -> tuple[bool, dict]:
        """Decide whether repeated identifiers are one document/issue context.

        This is deliberately corroborated, never inferred from text similarity:
        the pages must come from distinct source documents, their printed title/
        scale/revision context must agree (and at least one of those fields must
        be present), and either a compiled/repeated source document is involved
        or the printed revision is identical and present.  A changed revision, a
        changed title/scale or all-empty evidence fails closed and stays a normal
        identifier-conflict warning.
        """

        from .bulk_review import ROLE_COMPILED

        sha_by_page: dict[str, str] = {}
        try:
            placeholders = ",".join("?" for _ in pages)
            for row in ctx.db.conn.execute(
                f"SELECT page_uid, sha256 FROM pages WHERE page_uid IN ({placeholders})",
                tuple(pages),
            ):
                sha_by_page[str(row["page_uid"])] = str(row["sha256"] or "")
        except Exception:
            return False, {}
        source_hashes = {sha_by_page.get(page) or "" for page in pages}
        source_hashes.discard("")
        if len(source_hashes) < 2:
            return False, {}
        first_by_page: dict[str, object] = {}
        for row in rows:
            first_by_page.setdefault(str(row["page_uid"]), row)
        signatures = set()
        for page in pages:
            row = first_by_page.get(page)
            if row is None:
                return False, {}
            signatures.add(
                (
                    norm_identifier(row["drawing_title"] or ""),
                    norm_identifier(row["scale"] or ""),
                    norm_identifier(row["revision_issue"] or ""),
                )
            )
        if len(signatures) != 1:
            return False, {}
        signature = next(iter(signatures))
        if not any(signature):
            return False, {}
        roles = [role_by_rel.get(ctx.rel_path(page) or "") for page in pages]
        compiled = any(role == ROLE_COMPILED for role in roles)
        same_revision = bool(signature[2])
        if not compiled:
            # Two independent single-sheet documents with one printed number are
            # still a genuine identifier conflict.  Without a compiled/repeated
            # source there is no independent evidence that they are one
            # submission, so the classification must fail closed.
            return False, {}
        return True, {
            "source_hashes": sorted(source_hashes),
            "source_document_count": len(source_hashes),
            "roles": sorted(str(role or "unknown") for role in roles),
            "compiled_source_present": compiled,
            "same_printed_revision": same_revision,
            "drawing_title": signature[0] or None,
            "scale": signature[1] or None,
            "revision": signature[2] or None,
        }

    def _submission_context_candidate(
        self, ctx: RuleContext, norm: str, pages: list[str], context: dict
    ) -> FindingCandidate:
        drawings = [ctx.drawing_ref("source", p, i) for i, p in enumerate(pages)]
        paths = join_is([ctx.rel_path(p) for p in pages if p])
        return make_candidate(
            self,
            confidence=CONF_POSSIBLE,
            severity=SEV_INQUIRY,
            title_is="Sama auðkenni í endurtekinni framsetningu sama skjals",
            summary_is=(
                f"Auðkennið „{norm}“ kemur fyrir á {len(pages)} blöðum sem líklega "
                "tilheyra sömu afhendingu (samantekt og/eða einstök blöð)."
            ),
            detail_is=(
                f"Eftirfarandi blöð bera auðkennið „{norm}“: {paths}. Þau koma úr "
                f"{context.get('source_document_count')} aðskildum upprunaskrám með "
                "sama prentaða titil/mælikvarða"
                + (
                    f" og sömu útgáfu ({context.get('revision')})"
                    if context.get("same_printed_revision")
                    else ""
                )
                + ". Þetta er skjalseining vegna endurtekinnar framsetningar, ekki "
                "sjálfstætt verkfræðilegt atvik og ekki staðfest auðkennisárekstur."
            ),
            reviewer_action_is=(
                "Staðfestu að um samantekt og/eða endurtekin einstök blöð úr sama "
                "afhendingarsafni sé að ræða. Ef útgáfa eða titill er í raun ólíkur "
                "skal atvikið meðhöndlað sem venjulegan auðkennisárekstur."
            ),
            uncertainty_is=(
                "Flokkunin byggir á sama auðkenni, aðskildum upprunaskrám og "
                "samræmdum prentuðum titil/mælikvarða/útgáfu; hún útilokar enga "
                "skrá og breytir engri niðurstöðu."
            ),
            source_identifier=norm,
            target_identifiers=[norm],
            comparison={
                "normalized_identifier": norm,
                "pages": pages,
                "disposition": "duplicate_submission_context",
                "duplicate_submission_context": True,
                **context,
            },
            fingerprint_seed=("duplicate_identity", norm),
            group_key=stable_hash("group", self.rule_id, norm),
            drawings=drawings,
        )


class ConflictingTargetIdentification(Rule):
    rule_id = "R-E2"
    rule_version = "3.2.0"
    category = CAT_DUPLICATE
    title_is = "Tilvísun leysist í fleiri en eina nákvæma markteikningu"
    description_is = (
        "Tilvísun sem passar nákvæmlega við fleiri en eitt blað í safninu: "
        "auðkennið er ekki einkvæmt og markteikningin er því tvíræð."
    )
    default_severity = SEV_WARNING
    requires = ("references", "reference_candidates")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        ambiguous = [r for r in ctx.refs if r["resolution_status"] == "ambiguous"]
        for ref in sorted(ambiguous, key=lambda r: r["reference_key"]):
            cands = ctx.store.iter_candidates(ctx.run_id, ref["reference_id"])
            exact = [c for c in cands if c["match_kind"] == "exact"]
            if len(exact) < 2:
                result.add_eval("reference", ref["reference_key"], EVAL_INSUFFICIENT,
                                examined=len(cands), applicable=0,
                                reason="Tvíræðni stafar af hlutfundnum (ekki nákvæmum) líkindum.")
                continue
            targets = sorted({c["target_page_uid"] for c in exact})
            result.add_eval("reference", ref["reference_key"], EVAL_CANDIDATE,
                            examined=len(cands), applicable=1,
                            reason=f"{len(targets)} nákvæm markteikningsblað.")
            result.candidates.append(
                make_candidate(
                    self,
                    confidence=CONF_STRONG,
                    severity=SEV_WARNING,
                    title_is=self.title_is,
                    summary_is=(
                        f"Tilvísun „{ref['normalized_identifier']}“ passar nákvæmlega við "
                        f"{len(targets)} blöð."
                    ),
                    detail_is=(
                        f"Á blaðinu {ctx.rel_path(ref['page_uid'])} leysist tilvísunin "
                        f"„{ref['normalized_identifier']}“ í {len(targets)} nákvæm "
                        f"markteikningsblöð: {join_is([ctx.drawing_id(t) or t for t in targets])}. "
                        f"Auðkennið er því ekki einkvæmt."
                    ),
                    reviewer_action_is="Staðfestu hvaða blað er rétta markteikningin.",
                    source_identifier=ctx.drawing_id(ref["page_uid"]),
                    target_identifiers=[ref["normalized_identifier"]],
                    comparison={"identifier": ref["normalized_identifier"], "exact_targets": targets},
                    fingerprint_seed=("conflicting_target", ref["reference_key"], tuple(targets)),
                    group_key=stable_hash("group", self.rule_id, ref["normalized_identifier"]),
                    drawings=[ctx.drawing_ref("source", ref["page_uid"], 0)]
                    + [ctx.drawing_ref("target", t, i + 1) for i, t in enumerate(targets)],
                    evidence=ctx.reference_evidence(ref, SIDE_SOURCE, "target"),
                )
            )
        return result


# ---------------------------------------------------------------------------
# F. Broken / conflicting cross-drawing relationships (narrow)
# ---------------------------------------------------------------------------


class ReciprocalMarkerMismatch(Rule):
    rule_id = "R-F1"
    rule_version = "3.0.0"
    category = CAT_RELATIONSHIP
    title_is = "Gagnkvæmt sniðmerki vísar á aðra teikningu"
    description_is = (
        "Fyrir sniðmerki milli grindarteikningar (Grunnmynd) og ásýndar "
        "(Ásýnd veggja) er athugað hvort ásýndin beri sama merki til baka. "
        "Aðeins er flaggað þegar bæði merkin eru auðkennd sem sniðmerki (SNIÐ), "
        "tilheyra sömu teikningaseríu og ásýndin vísar á aðra grindarteikningu. "
        "Óskilyrtur skortur á gagnkvæmni er ekki villa."
    )
    default_severity = SEV_INQUIRY
    requires = ("markers", "references")

    @staticmethod
    def _is_plan(cat: str) -> bool:
        return "grunnmynd" in cat.lower()

    @staticmethod
    def _is_elevation(cat: str) -> bool:
        c = cat.lower()
        return "sýnd" in c or "synd" in c

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        # Index resolved callout markers by (page, label) -> list of (target_page, kind)
        index: dict[tuple, list] = collections.defaultdict(list)
        resolved_pairs: list[tuple] = []
        for ref in ctx.refs:
            if ref["reference_type"] != REF_CALLOUT or ref["marker_id"] is None:
                continue
            if not _resolved(ref):
                continue
            marker = ctx.marker_by_id.get(ref["marker_id"])
            if marker is None or not marker["marker_label"]:
                continue
            index[(ref["page_uid"], marker["marker_label"])].append(
                (ref["resolved_target_page_uid"], marker["marker_kind"])
            )
            resolved_pairs.append((ref, marker))

        examined = 0
        applicable = 0
        for (ref, marker) in sorted(resolved_pairs, key=lambda p: p[0]["reference_key"]):
            examined += 1
            A = ref["page_uid"]
            Z = ref["resolved_target_page_uid"]
            label = marker["marker_label"]
            kind = marker["marker_kind"]
            cat_a = ctx.category(A)
            cat_z = ctx.category(Z)

            # Applicability: a plan section cut into an elevation, with the source
            # marker reliably identified as a section marker. Without a reliably
            # typed marker we cannot claim comparability.
            if not (self._is_plan(cat_a) and self._is_elevation(cat_z) and kind == MARKER_SECTION):
                continue

            back = [(t, k) for (t, k) in index.get((Z, label), []) if t != A]
            section_back = [(t, k) for (t, k) in back if k == MARKER_SECTION]
            if not section_back:
                # No reciprocal section marker: absence is not proof of a defect.
                result.add_eval("reference", ref["reference_key"], EVAL_INSUFFICIENT,
                                examined=1, applicable=0,
                                reason="Ásýndin ber ekki sama sniðmerki til baka; skortur er ekki sönnun.")
                continue
            applicable += 1
            targets_other = sorted({t for (t, _k) in section_back})
            # Exclude collection-level duplicated sheet families: identifiers that
            # share series and trailing sheet code but differ elsewhere are variant
            # identifiers, not evidence of a wrong reference.
            same_family = []
            different = []
            for x in targets_other:
                ax = _parts(ctx.drawing_id(x) or "")
                aa = _parts(ctx.drawing_id(A) or "")
                if ax and aa and ax[:4] == aa[:4] and ax[-1:] == aa[-1:]:
                    same_family.append(x)
                else:
                    different.append(x)
            if not different:
                result.add_eval("reference", ref["reference_key"], EVAL_INSUFFICIENT,
                                examined=1, applicable=0,
                                reason=(
                                    "Vísandi teikning tilheyrir endurteknu blaðafjölskyldu "
                                    "(sama auðkenni að hluta); ekki er hægt að greina villu."
                                ))
                continue
            result.add_eval("reference", ref["reference_key"], EVAL_CANDIDATE,
                            examined=1, applicable=1)
            result.candidates.append(
                make_candidate(
                    self,
                    confidence=CONF_POSSIBLE,
                    severity=SEV_INQUIRY,
                    title_is=self.title_is,
                    summary_is=(
                        f"Sniðmerki „{label}“ á {ctx.drawing_id(A) or A} vísar á "
                        f"{ctx.drawing_id(Z) or Z}, en ásýndin vísar sama merki til "
                        f"{join_is([ctx.drawing_id(x) or x for x in different])}."
                    ),
                    detail_is=(
                        f"Grindarteikningin {ctx.drawing_id(A) or A} vísar með sniðmerki "
                        f"„{label}“ á ásýndina {ctx.drawing_id(Z) or Z}. Sú ásýnd ber hins "
                        f"vegar sama sniðmerki „{label}“ og vísar til "
                        f"{join_is([ctx.drawing_id(x) or x for x in different])} en ekki til "
                        f"baka á {ctx.drawing_id(A) or A}. Athuga þarf hvort merkið á "
                        f"grindarteikningunni eða ásýndinni er rétt."
                    ),
                    reviewer_action_is="Berðu saman sniðmerkið á báðum teikningum og staðfestu hvort gagnkvæm merking er rétt.",
                    uncertainty_is="Skortur á gagnkvæmu merki er ekki eitt sér sönnun um villu.",
                    source_identifier=ctx.drawing_id(A),
                    target_identifiers=[ctx.drawing_id(Z) or Z]
                    + [ctx.drawing_id(x) or x for x in different],
                    comparison={"marker_label": label, "kind": kind,
                                "back_targets": [ctx.drawing_id(x) or x for x in different]},
                    fingerprint_seed=("reciprocal_mismatch", ref["reference_key"], tuple(sorted(different))),
                    group_key=stable_hash("group", self.rule_id, A),
                    drawings=[ctx.drawing_ref("source", A, 0), ctx.drawing_ref("target", Z, 1)]
                    + [ctx.drawing_ref("target", x, i + 2) for i, x in enumerate(different)],
                    evidence=ctx.marker_evidence(marker, SIDE_SOURCE)
                    + ctx.reference_evidence(ref, SIDE_TARGET, "target"),
                )
            )

        result.add_eval(
            "run", ctx.run_id,
            EVAL_CANDIDATE if result.candidates else EVAL_INSUFFICIENT,
            examined=examined, applicable=applicable,
            reason=(
                f"Metið á {applicable} sniðmerkjum milli grindarteikningar og ásýndar. "
                f"Merki á grindarteikningum eru almennt ekki auðkennd sem sniðmerki í "
                f"textalaginu, svo flest tilvik eru ekki metanleg."
            ),
        )
        return result


# ---------------------------------------------------------------------------
# G. Numbering / reference consistency across connected sheets (deferred)
# ---------------------------------------------------------------------------


class NumberingConsistency(Rule):
    rule_id = "R-G1"
    rule_version = "3.0.0"
    category = CAT_NUMBERING
    title_is = "Samræmi númera og tilvísana milli tengdra blaða"
    description_is = (
        "Ber saman númer og tilvísanir milli tengdra blaða. Sá hluti sem krefst "
        "þess að þekkja einstök snið/séð á blöðum er vísað til sjónrænnar greiningar."
    )
    default_severity = SEV_INQUIRY
    requires = ("references",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        resolved = [r for r in ctx.refs if _resolved(r)]
        result.add_eval(
            "run", ctx.run_id, EVAL_DEFERRED_VISUAL, examined=len(resolved), applicable=0,
            reason=(
                "Númerasamræmi milli blaða krefst auðkenningar einstakra sniða/séða eða "
                "rúmfræði sem Phase 2 skráir ekki; deterministic hluti (sama númer á fleiri "
                "markteikningar) er þegar metinn af R-B1/R-F1. Vísast til Phase 4."
            ),
            details={"resolved_references": len(resolved)},
        )
        return result


# ---------------------------------------------------------------------------
# H. Drawing-set consistency
# ---------------------------------------------------------------------------


class DrawingSetIdentityConvention(Rule):
    rule_id = "R-H1"
    rule_version = "3.2.0"
    category = CAT_SET
    title_is = "Ósamræmi í auðkennavenju innan safns"
    description_is = (
        "Athugar hvort auðkenni blaðanna fylgja sömu uppbyggingu og meirihluti "
        "safnsins. Raunveruleg blönduð verkefni geta haft margar teikningaröður "
        "(t.d. R1/P1/P2); því er forskeyti aðeins metið þegar það er skýr "
        "meirihluti. Ekki er gert ráð fyrir merkingu einstakra hluta (t.d. "
        "1-00 / 1-10) án heimilda."
    )
    default_severity = SEV_INQUIRY
    requires = ("drawing_identities",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        identified = [
            ident for ident in ctx.identities if ident["full_identifier"]
        ]
        for ident in ctx.identities:
            if not ident["full_identifier"]:
                result.add_eval(
                    "drawing",
                    ident["page_uid"],
                    EVAL_NOT_APPLICABLE,
                    examined=1,
                    reason="Ekkert auðkenni var lesið.",
                )
        for scope_label, identities in self._scoped_convention_groups(
            ctx, identified
        ):
            self._evaluate_convention_scope(
                ctx, result, identities, scope_label
            )
        return result

    def _scoped_convention_groups(
        self, ctx: RuleContext, identities: list
    ) -> list[tuple[str, list]]:
        """EV-9E: project then discipline scope for a set-wide convention.

        A convention is a property of a project (and often of a discipline),
        not of every PDF that happens to be in the folder. Project splitting is
        applied only when at least two distinct printed project numbers exist.
        Within a project, discipline splitting is applied only when at least two
        disciplines each carry two or more identified pages; otherwise the
        project group stays together, so missing or thin evidence does not
        create a new false convention.
        """
        accessor = _project_scope_accessor(ctx, identities)
        if accessor is not None:
            by_project: dict[str, list] = collections.defaultdict(list)
            for ident in identities:
                by_project[accessor(ident["page_uid"])].append(ident)
            base = [
                (f"project:{project}" if project else "project:?", rows)
                for project, rows in sorted(by_project.items())
            ]
        else:
            base = [("", list(identities))]

        out: list[tuple[str, list]] = []
        for label, rows in base:
            disciplines: dict[str, list] = collections.defaultdict(list)
            for ident in rows:
                disciplines[str(ident["discipline"] or "").strip()].append(ident)
            named = [key for key in disciplines if key]
            if len(named) >= 2 and sum(
                1 for key in named if len(disciplines[key]) >= 2
            ) >= 2:
                for discipline, group in sorted(disciplines.items()):
                    out.append(
                        (
                            f"{label}|discipline:{discipline}"
                            if discipline
                            else f"{label}|discipline:?",
                            group,
                        )
                    )
                continue
            out.append((label, rows))
        return out

    def _evaluate_convention_scope(
        self,
        ctx: RuleContext,
        result: RuleResult,
        identities: list,
        scope_label: str = "",
    ) -> None:
        prefix_counts = collections.Counter()
        signature_counts = collections.Counter()
        for ident in identities:
            full = ident["full_identifier"]
            if not full:
                continue
            raw = _identity_raw_text(ident)
            parts = _convention_parts(full, raw)
            prefix_counts[parts[0]] += 1
            signature_counts[_convention_signature(parts)] += 1
        total_identified = sum(signature_counts.values())
        dominant_prefix = prefix_counts.most_common(1)[0][0] if prefix_counts else None
        dominant_signature = (
            signature_counts.most_common(1)[0][0] if signature_counts else ()
        )
        # A set may legitimately contain several discipline/series prefixes.
        # Treat the prefix as a convention only when one prefix is a clear
        # two-thirds majority of the identified pages.
        prefix_is_convention = bool(dominant_prefix) and (
            prefix_counts[dominant_prefix] * 3 >= total_identified * 2
        )
        # A real multi-discipline set can contain more than one established
        # numbering structure (for example architectural ``2.00.01`` and fire
        # ``U81.001``). A structure is established when at least two pages use
        # it and it accounts for at least a fifth of the identified set; only a
        # singleton/rare structure is an inconsistency worth asking about.
        structure_threshold = max(2, (total_identified + 4) // 5)
        established_signatures = {
            signature
            for signature, count in signature_counts.items()
            if count >= structure_threshold
        }
        if total_identified <= 1:
            established_signatures = set(signature_counts)
        arity_counts = collections.Counter(
            len(_convention_parts(ident["full_identifier"], _identity_raw_text(ident)))
            for ident in identities
            if ident["full_identifier"]
        )
        dominant_arity = arity_counts.most_common(1)[0][0] if arity_counts else 0

        for ident in identities:
            puid = ident["page_uid"]
            full = ident["full_identifier"]
            if not full:
                result.add_eval("drawing", puid, EVAL_NOT_APPLICABLE, examined=1,
                                reason="Ekkert auðkenni var lesið.")
                continue
            raw = _identity_raw_text(ident)
            parts = _convention_parts(full, raw)
            signature = _convention_signature(parts)
            if prefix_is_convention:
                # A shared project prefix is the convention. Suffix classes
                # (A41, ZZ1, D1, ...) legitimately vary by drawing type, so only
                # the component count is compared.
                structure_ok = len(parts) == dominant_arity
            else:
                structure_ok = signature in established_signatures
            prefix_ok = (not prefix_is_convention) or parts[0] == dominant_prefix
            if structure_ok and prefix_ok:
                result.add_eval("drawing", puid, EVAL_CLEAN, examined=1, applicable=1)
                continue
            result.add_eval("drawing", puid, EVAL_CANDIDATE, examined=1, applicable=1,
                            reason="Auðkennið fylgir ekki meirihluta safnsins.")
            if not structure_ok:
                detail = (
                    f"Blaðið {ctx.rel_path(puid)} ber auðkennið {full}, sem hefur aðra "
                    f"uppbyggingu ({len(parts)} hlutar: {'-'.join(signature)}) en "
                    f"meirihluti safnsins ({len(dominant_signature)} hlutir: "
                    f"{'-'.join(dominant_signature)})."
                )
            else:
                detail = (
                    f"Blaðið {ctx.rel_path(puid)} ber auðkennið {full}, sem passar ekki "
                    f"við ríkjandi verkefnaforskeyti safnsins ({dominant_prefix}), þótt "
                    f"uppbyggingin sé sú sama og meirihlutans."
                )
            result.candidates.append(
                make_candidate(
                    self,
                    confidence=CONF_POSSIBLE,
                    severity=SEV_INQUIRY,
                    title_is=self.title_is,
                    summary_is=(
                        f"Auðkenni teikningar {full} fylgir ekki verkefna-/sniðvenju safnsins."
                    ),
                    detail_is=detail,
                    reviewer_action_is="Staðfestu hvort auðkennið á blaðinu er rétt.",
                    source_identifier=full,
                    target_identifiers=[full],
                    comparison={
                        "full_identifier": full,
                        "prefix": parts[0] if parts else None,
                        "dominant_prefix": dominant_prefix,
                        "prefix_is_convention": prefix_is_convention,
                        "arity": len(parts),
                        "signature": "-".join(signature),
                        "dominant_signature": "-".join(dominant_signature),
                        **(
                            {"identity_scope": scope_label}
                            if scope_label
                            else {}
                        ),
                    },
                    fingerprint_seed=("set_convention", puid, norm_identifier(full)),
                    group_key=stable_hash(
                        "group",
                        self.rule_id,
                        dominant_prefix,
                        dominant_signature,
                        *((scope_label,) if scope_label else ()),
                    ),
                    drawings=[ctx.drawing_ref("source", puid, 0)],
                )
            )
        return result


# ---------------------------------------------------------------------------
# CR6: OCR documentary reference confirmation
# ---------------------------------------------------------------------------


class OcrDocumentaryReferenceConfirmation(Rule):
    """Ask a reviewer to confirm a repeat-observed OCR drawing reference.

    This is deliberately not a defect rule. It consumes the CR6 qualification
    of the CR5 advisory OCR documentary projection: two or more explicit,
    high-confidence OCR observations on distinct raster source pages that agree
    on one imported target. The target identity authority is reported separately
    (native or OCR); an OCR-supported target is never presented as native.

    The rule creates one advisory inquiry with exact source page/bbox/confidence
    provenance and the candidate target. It never creates a reference,
    relationship, comparison or missing-drawing claim; a reviewer must confirm
    the printed reference.
    """

    rule_id = "R-D2"
    rule_version = "1.2.0"
    category = CAT_OCR_DOCUMENTARY
    title_is = "Staðfesta þarf OCR-tilvísun úr skönnuðu blaði"
    description_is = (
        "Tvær eða fleiri óháðar OCR-athuganir á skönnuðum blaðsíðum vísa í sama "
        "prentaða teikningu sem er í safninu. Tilvísunin er OCR-heimild, ekki "
        "native-heimild, og er lögð fyrir yfirferð í stað þess að vera staðfest."
    )
    default_severity = SEV_INQUIRY
    requires = ("ocr_documentary",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        projection = build_ocr_documentary_qualification(ctx.db, ctx.run_id)
        status = str(projection.get("status") or "")
        if status != "evaluated":
            result.add_eval(
                "ocr_documentary",
                "run",
                EVAL_NOT_APPLICABLE,
                reason=(
                    "OCR drawing-body documentary evidence was not evaluated for "
                    "this run"
                ),
                details={"status": status or "unknown"},
            )
            return result

        qualified = list(projection.get("qualified") or ())
        refused = list(projection.get("not_qualified") or ())
        summary = dict(projection.get("summary") or {})
        if not qualified:
            examined = int(summary.get("candidate_codes") or 0)
            if examined == 0:
                # EV-9A-F: an OCR-confirmation rule that examined nothing is
                # not automatically "could not check". Only a run that actually
                # has raster/image-only pages has evidence the check would have
                # needed; a native-only run has nothing to examine and is
                # "not applicable", not a coverage limitation.
                if not run_has_raster_pages(ctx.db, ctx.run_id):
                    result.add_eval(
                        "ocr_documentary",
                        "run",
                        EVAL_NOT_APPLICABLE,
                        examined=0,
                        applicable=0,
                        reason=(
                            "No scanned/raster pages are present in this run; the "
                            "OCR documentary check is not applicable."
                        ),
                        details={
                            "could_not_check": False,
                            "status": status,
                            "raster_pages": False,
                        },
                    )
                    return result
                result.add_eval(
                    "ocr_documentary",
                    "run",
                    EVAL_INSUFFICIENT,
                    examined=0,
                    applicable=0,
                    reason=(
                        "The run has scanned/raster page(s), but no OCR "
                        "drawing-body documentary evidence was examined; the check "
                        "could not be performed. This is not a clean result."
                    ),
                    details={
                        "could_not_check": True,
                        "status": status,
                        "raster_pages": True,
                        "not_qualified": int(
                            summary.get("not_qualified_total") or 0
                        ),
                    },
                )
                return result
            result.add_eval(
                "ocr_documentary",
                "run",
                EVAL_CLEAN,
                examined=examined,
                applicable=0,
                reason=(
                    "No OCR documentary code met the repeat-observation "
                    "qualification; the advisory candidates remain advisory."
                ),
                details={"not_qualified": int(summary.get("not_qualified_total") or 0)},
            )
            return result

        # Record the refusals so the qualification boundary is auditable and a
        # reviewer can see why a candidate is not an inquiry. Bounded: the
        # projection itself is bounded.
        for item in refused[:50]:
            result.add_eval(
                "identifier",
                str(item.get("normalized_code") or ""),
                EVAL_INSUFFICIENT,
                examined=int(item.get("observation_count") or 0),
                applicable=0,
                reason=(
                    "OCR documentary code did not meet the qualification criteria: "
                    + str(item.get("reason") or "unknown")
                ),
                details={
                    "reason": item.get("reason"),
                    "distinct_pages": item.get("distinct_pages"),
                },
            )

        for entry in qualified:
            result.add_eval(
                "identifier",
                str(entry.get("normalized_code") or ""),
                EVAL_CANDIDATE,
                examined=int(entry.get("observation_count") or 0),
                applicable=1,
                reason=(
                    "Repeat-observed OCR documentary reference to one imported "
                    "target; reviewer confirmation is required."
                ),
                details={
                    "classification": entry.get("classification"),
                    "target_identity_authority": entry.get("target_identity_authority"),
                    "distinct_source_pages": entry.get("distinct_source_pages"),
                },
            )
            result.candidates.append(self._candidate_for(ctx, entry))
        return result

    def _candidate_for(self, ctx: RuleContext, entry: dict) -> FindingCandidate:
        code = str(entry.get("printed_code") or entry.get("normalized_code") or "")
        normalized = str(entry.get("normalized_code") or "")
        target_page = str(entry.get("target_page_uid") or "")
        target_row = ctx.identity_by_page.get(target_page)
        target_identity = None
        if target_row is not None:
            target_identity = (
                target_row["titleblock_identifier"]
                or target_row["full_identifier"]
            )
        authority = str(entry.get("target_identity_authority") or "unknown")
        source_pages = list(entry.get("source_page_uids") or ())
        source_list = join_is(sorted(set(ctx.rel_path(p) or p for p in source_pages)))
        target_name = ctx.rel_path(target_page) or target_page
        observation_count = int(entry.get("observation_count") or 0)

        evidence: list[EvidenceRef] = []
        for ordinal, observation in enumerate(entry.get("observations") or ()):
            bbox = list(observation.get("bbox") or (0.0, 0.0, 0.0, 0.0))
            evidence.append(
                EvidenceRef(
                    side=SIDE_SOURCE,
                    role="ocr_documentary_reference",
                    anchor_text=str(observation.get("printed_code") or code),
                    page_uid=observation.get("page_uid"),
                    rel_path=ctx.rel_path(observation.get("page_uid")),
                    target_identifier=normalized,
                    x0=bbox[0],
                    y0=bbox[1],
                    x1=bbox[2],
                    y1=bbox[3],
                    note=(
                        f"OCR confidence {float(observation.get('confidence') or 0.0):.4f}; "
                        f"cue {observation.get('cue_text')!r}; "
                        f"classification {observation.get('classification')}"
                    ),
                    ordinal=ordinal,
                )
            )
        if target_page:
            evidence.append(
                EvidenceRef(
                    side=SIDE_TARGET,
                    role="imported_target_identity",
                    anchor_text=target_identity or normalized,
                    page_uid=target_page,
                    rel_path=ctx.rel_path(target_page),
                    target_identifier=normalized,
                    note=(
                        f"target identity authority: {authority}; the target is "
                        "present in the imported set but this link is not admitted"
                    ),
                    ordinal=0,
                )
            )

        drawings = [
            ctx.drawing_ref("source", page, index)
            for index, page in enumerate(sorted(set(source_pages)))
        ]
        if target_page:
            drawings.append(ctx.drawing_ref("target", target_page, 0))

        return make_candidate(
            self,
            confidence=CONF_POSSIBLE,
            severity=SEV_INQUIRY,
            title_is=self.title_is,
            summary_is=(
                f"OCR-athuganir á {len(source_pages)} skönnuðum blaðsíðum vísa í "
                f"prentaða tilvísun „{code}“; markteikningin er í safninu "
                f"({target_name})."
            ),
            detail_is=(
                f"Tilvísunin „{code}“ fannst {observation_count} sinnum með "
                f"skýrri tilvísunarorðsmerkingu á {len(source_pages)} ólíkum "
                f"blaðsíðum: {source_list}. Hún passar við eina innflutta "
                f"teikningu ({target_name}), en auðkenni markteikningarinnar er "
                f"{authority}-heimild, ekki native-heimild. Þetta er beiðni um "
                f"yfirferð á prentuðu tilvísuninni; hvorki er fullyrt að hún sé "
                f"röng né að um vantar teikningu sé að ræða."
            ),
            reviewer_action_is=(
                "Opnaðu blaðsíðurnar, berðu saman prentaða tilvísunina við "
                "markteikninguna og staðfestu hvort hún er rétt túlkuð. Ef "
                "tilvísunin er ekki rétt er hún ekki notuð sem samskiptagagn."
            ),
            uncertainty_is=(
                "OCR-texti er ekki sjálfstæð vottuð heimild; auðkenni "
                "markteikningarinnar getur einnig verið OCR-stutt. Þetta er "
                "yfirferðarbeiðni, ekki staðfest villa eða vantar teikning."
            ),
            source_identifier=None,
            target_identifiers=[target_identity or normalized],
            comparison={
                "normalized_code": normalized,
                "printed_code": code,
                "classification": entry.get("classification"),
                "target_page_uid": target_page,
                "target_identity_authority": authority,
                "observation_count": observation_count,
                "distinct_source_pages": entry.get("distinct_source_pages"),
                "qualification_basis": list(entry.get("qualification_basis") or ()),
                "authority": entry.get("authority"),
                "admission": entry.get("admission"),
                "creates_reference": False,
                "creates_relationship": False,
                "comparison_admitted": False,
            },
            fingerprint_seed=(
                "ocr_documentary_reference",
                normalized,
                target_page,
            ),
            group_key=stable_hash(
                "group", self.rule_id, normalized, target_page
            ),
            drawings=drawings,
            evidence=evidence,
        )


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ALL_RULES: list[Rule] = [
    IdentitySourceDisagreement(),
    MarkerTargetConflict(),
    ViewMarkerIdentity(),
    UnresolvedReference(),
    DuplicateDrawingIdentity(),
    ConflictingTargetIdentification(),
    ReciprocalMarkerMismatch(),
    NumberingConsistency(),
    DrawingSetIdentityConvention(),
    # Adaptive Engine-1: the same measured extent must not carry two different
    # printed values. This is a general, geometry-grounded documentary check; it
    # is not a discipline-specific rule and does not need an element mark.
    DuplicateDimensionConsistency(),
    # CR6: a repeat-observed OCR documentary reference on raster sheets becomes
    # an advisory reviewer-confirmation item. It creates no admitted relationship,
    # comparison or finding of a defect.
    OcrDocumentaryReferenceConfirmation(),
    # CR7: a chain of consecutive termination-bounded printed dimensions must sum
    # to its parallel overall dimension. The chain is established from geometry,
    # view and scale, never from the printed values; a difference is advisory.
    DimensionChainClosure(),
    # CR8: a foundation-plan occurrence must match the footprint defined by its
    # dedicated foundation type drawing. Type-level geometry coordination; a
    # difference is advisory, never a confirmed design defect.
    FoundationPadTypeConsistency(),
    # CR10: a referenced door/window opening type must be defined by the
    # project's door/window schedule. Type-level documentary coordination
    # evidence, never a physical-instance claim and never a confirmed defect.
    OpeningScheduleCoverage(),
    # CR11: the same printed door/window type must carry the same measured
    # width/height in two independently identified views with one compatible
    # measurement basis. Type-level property coordination, never a confirmed
    # defect and never a physical-instance identity.
    OpeningPropertyConsistency(),
    # CR30: the same storey level (rank-aligned GK floor-level set) must carry
    # the same printed elevation on independently identified drawings of one
    # set/series. Type-level cross-drawing coordination, never a confirmed
    # defect and never a physical-instance or revision claim.
    LevelElevationConsistency(),
    # EV-3C: exactly one member of a geometry-qualified consecutive dimension
    # chain has a printed value that contradicts its own drawn length while the
    # rest of the chain and the overall agree. Advisory inquiry only; it never
    # says which value is correct and never claims a confirmed defect.
    ChainMemberContradiction(),
]

RULES_BY_ID: dict[str, Rule] = {r.rule_id: r for r in ALL_RULES}
