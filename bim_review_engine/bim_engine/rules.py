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
    REF_CALLOUT,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    SEV_INQUIRY,
    SEV_WARNING,
    SIDE_SOURCE,
    SIDE_TARGET,
)
from .findings import (
    FindingCandidate,
    Rule,
    RuleContext,
    RuleResult,
    join_is,
    make_candidate,
)
from .duplicate_dimension import DuplicateDimensionConsistency
from .index_store import stable_hash
from .profiles import norm_identifier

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
    rule_version = "3.0.0"
    category = CAT_MARKER_TARGET
    title_is = "Sama merki vísar á fleiri en eina markteikningu"
    description_is = (
        "Innan eins blaðs og sama merkisgerðar er sama merki (t.d. sniðnúmer) "
        "notað fyrir fleiri en eina markteikningu sem auðkennd er á blaðinu. "
        "Þegar merkjagerð er óþekkt er aðeins flaggað innan sömu teikningaseríu."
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
            if kind_known:
                confidence, severity = CONF_STRONG, SEV_WARNING
                uncertainty = None
            else:
                series = {_series(t) for t in targets}
                if len(series) != 1:
                    result.add_eval(
                        "marker_group", scope_key, EVAL_NOT_APPLICABLE, examined=len(pairs),
                        applicable=0,
                        reason=(
                            "Merkið er óauðkennt og markteikningarnar tilheyra ólíkum "
                            "teikningaseríum; ekki er hægt að útiloka ólík merkjakerfi."
                        ),
                    )
                    continue
                confidence, severity = CONF_POSSIBLE, SEV_INQUIRY
                uncertainty = (
                    "Merkjagerð er ekki auðkennd með sérstöku tákni (SNIÐ/DEILI) í "
                    "textalaginu; ekki er hægt að útiloka ólík merkjakerfi fyrr en "
                    "blaðið er skoðað."
                )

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
    rule_version = "3.0.0"
    category = CAT_UNRESOLVED
    title_is = "Óleyst eða ytri tilvísun í markteikningu"
    description_is = (
        "Flokkar tilvísanir sem ekki leystust: ytri/annars verkefnis, vantandi "
        "teikning innan safnsins, stytt/ógilt auðkenni eða tvíræður markteikning. "
        "Ytri tilvísun er ekki villa; aðrar eru lagðar til yfirferðar."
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
            prefix = parts[0]
            foreign = prefix not in ctx.collection_prefixes
            canonical = len(parts) == ctx.canonical_arity
            if foreign:
                near = [p for p in ctx.collection_prefixes if _edit_distance_le1(prefix, p)]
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
        title = {
            "missing": "Tilvísun í teikningu sem finnst ekki í safninu",
            "malformed": "Stytt eða ógilt auðkenni í tilvísun",
            "foreign_typo": "Tilvísun með verkefnanúmeri sem passar ekki (hugsanleg prentvilla)",
        }[cls]
        summary = {
            "missing": f"Tilvísun „{ident}“ passar við verkefnið en engin slík teikning er í safninu.",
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
        return make_candidate(
            self,
            confidence=CONF_POSSIBLE,
            severity=SEV_INQUIRY,
            title_is=title,
            summary_is=summary,
            detail_is=(
                f"{reason} Tilvísunin kemur fyrir {count_word} í safninu, á eftirfarandi "
                f"blaði/blöðum: {page_list}. Túlkun er ekki staðfest; hvorki er fullyrt að "
                f"teikningunni sé ábótavant né að um raunverulega villu sé að ræða."
            ),
            reviewer_action_is=(
                "Athugaðu hvort teikningin er í öðru verkhönnunarsafni eða öðrum "
                "faggreinapakka, eða hvort auðkennið er rangt/stytt í heimildateikningunni."
            ),
            uncertainty_is=(
                "Vantandi markteikning er ekki sjálfkrafa villa; tilvísun getur átt rétt "
                "á sér utan safnsins."
            ),
            source_identifier=None,
            target_identifiers=[ident],
            comparison={"identifier": ident, "class": cls, "reference_count": len(refs)},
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
    rule_version = "3.1.0"
    category = CAT_DUPLICATE
    title_is = "Tvö blöð bera sama auðkenni teikningar"
    description_is = (
        "Tvö eða fleiri blöð í safninu hafa sama staðfærða auðkennisstreng. "
        "Slík endurtekning getur verið réttmæt (t.d. endurtekin blöð) en er "
        "óyggjandi auðkennisárekstur sem þarf að staðfesta."
    )
    default_severity = SEV_WARNING
    requires = ("drawing_identities",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        by_id: dict[str, list] = collections.defaultdict(list)
        for ident in ctx.identities:
            norm = ident["normalized_identifier"]
            if norm:
                by_id[norm].append(ident)
        for norm in sorted(by_id):
            rows = by_id[norm]
            pages = sorted({r["page_uid"] for r in rows})
            if len(pages) < 2:
                result.add_eval("identifier", norm, EVAL_CLEAN, examined=len(rows), applicable=1)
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
                    norm,
                    EVAL_CLEAN,
                    examined=len(rows),
                    applicable=1,
                    reason=(
                        "Sama prentaða teikninganúmer er safnvítt en hvert blað ber "
                        "sérstakt aukakóða í sama reiti; ekki tvítekið blað."
                    ),
                )
                continue
            result.add_eval("identifier", norm, EVAL_CANDIDATE, examined=len(rows), applicable=1,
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
                    ),
                    reviewer_action_is="Staðfestu hvort um endurtekningu eða auðkennisárekstur er að ræða.",
                    source_identifier=norm,
                    target_identifiers=[norm],
                    comparison={"normalized_identifier": norm, "pages": pages},
                    fingerprint_seed=("duplicate_identity", norm),
                    group_key=stable_hash("group", self.rule_id, norm),
                    drawings=drawings,
                )
            )
        return result


class ConflictingTargetIdentification(Rule):
    rule_id = "R-E2"
    rule_version = "3.0.0"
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
    rule_version = "3.1.0"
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
        prefix_counts = collections.Counter()
        signature_counts = collections.Counter()
        for ident in ctx.identities:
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
            for ident in ctx.identities
            if ident["full_identifier"]
        )
        dominant_arity = arity_counts.most_common(1)[0][0] if arity_counts else 0

        for ident in ctx.identities:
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
                    },
                    fingerprint_seed=("set_convention", puid, norm_identifier(full)),
                    group_key=stable_hash(
                        "group", self.rule_id, dominant_prefix, dominant_signature
                    ),
                    drawings=[ctx.drawing_ref("source", puid, 0)],
                )
            )
        return result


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
]

RULES_BY_ID: dict[str, Rule] = {r.rule_id: r for r in ALL_RULES}
