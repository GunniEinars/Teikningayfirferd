# EV-15B-8B — coverage limitation sentences are bilingual

Status: AWAITING_REVIEW. Coded by DeepSeek on 2026-11-17 for 0.10.1. Unreleased;
self-acceptance only. No build, install or USB copy was made.

## Scope

`analysis_coverage.build_coverage_summary` still produced 29 limitation sentences as
English literals. In an Icelandic run they appeared in English in the coverage data,
the Results panel, both PDFs and the assistant's limitation data. This slice moves
those sentences into `bim_engine/messages/cat_coverage.py` (32 new keys: 29 sentences
plus three measurement-subject fragments), merges them with the existing
`locale` parameter, and leaves every count, status, stored value and claim
unchanged. The English bytes are unchanged.

Not converted (declared gaps, outside this file):

- stored `reasons_json` text and the stored-row filter that matches it;
- `extra_limitations` from `detection.py` / `adaptive_analysis.py`;
- the R-D2 `could_not_check` sentence produced by
  `ocr_documentary_qualification.py` and carried through
  `limitations.append(limitation)`. It is already an Icelandic literal (so an
  Icelandic run is unaffected); making it render in English is another slice's
  problem, not an unconverted English sentence here.

## Converted sentences (32 keys)

- read/extraction: failed native extraction, alternative read, not indexed,
  failed indexing, non-final coverage pass (5);
- identity: unresolved, ambiguous, competing title block, stale, insufficient (5);
- references: unresolved/ambiguous, document completeness (2);
- measurement subjects: grid, feature, generic fragments; the qualified sentence
  with its conditional description; withheld subjects (5);
- geometry: geometry-first correspondence, scale contradiction (2);
- local OCR: recovered, geometry corroborated, comparison admitted, stale, stale
  comparison admitted, regions with no text, regions inspected with no text (7);
- completeness/status: raster/OCR partial coverage, merged missing pages, missing
  pages, no page recorded, overall incomplete, task not evaluated (6).

| key | English (unchanged bytes) | Icelandic (new) |
|---|---|---|
| `cov.extraction.failed_native` | {n} page(s) failed native extraction | Fjöldi blaðsíðna þar sem ekki tókst að draga út innbyggðan texta: {n} |
| `cov.extraction.alternative_read` | {n} page(s) required an alternative read | Fjöldi blaðsíðna sem þurftu annan lestur: {n} |
| `cov.index.not_indexed` | {n} page(s) were not indexed | Fjöldi blaðsíðna sem ekki voru skráðar fyrir greiningu: {n} |
| `cov.index.failed` | {n} page(s) failed indexing | Fjöldi blaðsíðna þar sem skráning fyrir greiningu mistókst: {n} |
| `cov.pass.not_final` | the current coverage pass is {status}; coverage is not final | Núverandi þekjukeyrsla er {status}; þekjan er ekki endanleg |
| `cov.identity.unresolved` | {n} page(s) have no resolved or explicitly ambiguous drawing identity | Fjöldi blaðsíðna án leysts eða skýrt tvíræðs teikningaauðkennis: {n} |
| `cov.identity.ambiguous` | {n} page(s) retain an explicitly ambiguous drawing identity | Fjöldi blaðsíðna með skýrt tvírætt teikningaauðkenni: {n} |
| `cov.identity.competing_titleblock` | {n} page(s) have competing title-block identifiers; the selected identity is retained but is not independently confirmed | Fjöldi blaðsíðna með fleiri en eitt auðkenni í titilblokk: {n}; valda auðkenninu er haldið en það er ekki staðfest sjálfstætt |
| `cov.identity.stale` | {n} page(s) retain a historical identity that the current coverage pass did not resolve or revalidate | Fjöldi blaðsíðna með sögulegu auðkenni sem núverandi þekjukeyrsla leysti ekki eða endursannreyndi: {n} |
| `cov.identity.insufficient` | {n} page(s) have insufficient evidence to classify as drawing-like or non-drawing | Fjöldi blaðsíðna þar sem ekki eru næg gögn til að flokka þær sem teikningu eða ekki teikningu: {n} |
| `cov.reference.unresolved` | {n} reference(s) are unresolved or ambiguous | Fjöldi tilvísana sem eru óleystar eða tvíræðar: {n} |
| `cov.reference.document_completeness` | {n} reference(s) point to drawings that are not present in the supplied collection. That is recorded as document completeness information, not as an engineering defect and not as proof that the reference is wrong | Fjöldi tilvísana sem benda á teikningar sem eru ekki í afhenta safninu: {n}. Það er skráð sem upplýsingar um skjalheild, ekki sem verkfræðilegur galli og ekki sem sönnun þess að tilvísunin sé röng |
| `cov.measurement.grid_subjects` | {n} native grid-axis span subject(s) | Fjöldi innbyggðra grid-ásviðfanga: {n} |
| `cov.measurement.feature_subjects` | {n} native feature-line span subject(s) | Fjöldi innbyggðra eiginleikaviðfanga: {n} |
| `cov.measurement.subjects` | {n} native measurement subject(s) | Fjöldi innbyggðra viðfangsefna: {n} |
| `cov.measurement.subjects_qualified` | {described} ({identities} distinct identities) were qualified as value-independent subject evidence. A subject is not a comparison: a grid subject requires a confirmed cross-page grid-system correspondence, and a feature-span subject is a generic geometric spacing that asserts no building-element class and has no cross-page identity | Viðföng voru metin sem verðmætisóháð viðfangssönnun ({described}; ólík auðkenni: {identities}). Viðfang er ekki samanburður: grid-viðfang krefst staðfestrar samsvörunar á grid-kerfi milli síðna, og eiginleikabil er almennt rúmfræðilegt bil sem fullyrðir enga byggingareiningu og hefur ekkert auðkenni milli síðna |
| `cov.measurement.withheld` | {n} measurement-subject candidate(s) were withheld from admission; their exact refusal reasons are preserved in the annotation evidence | Fjöldi viðfangsefna mælinga sem haldið var frá samþykki: {n}; nákvæmar ástæður synjunar eru varðveittar í sönnunargögnum víddarákvarðana |
| `cov.geometry_first.used` | {n} annotation(s) used a geometry-first correspondence: the printed text centre and reading-side placement fixed the dimension line and measured extent independently of the printed value. The value was used only to corroborate the measured span | Fjöldi víddarmerkinga sem byggja á rúmfræðilegri samsvörun: {n}; miðja prentaða textans og staðsetning hans við mælilínuna festu mælilínuna og mælda lengd óháð prentuðu gildi. Gildið var aðeins notað til að staðfesta mælda lengdina |
| `cov.scale.contradicted` | {n} printed value(s) disagree with an independently measured extent at the declared scale. The disagreement is recorded with both values and is not a confirmed construction defect | Fjöldi prentaðra gilda sem stangast á við óháða mælda lengd á tilgreindum kvarða: {n}. Misræmið er skráð með báðum gildum og er ekki staðfestur byggingargalli |
| `cov.ocr.recovered` | {n} printed dimension annotation(s) were recovered by local OCR; an OCR value is advisory unless independent native vector geometry and scale corroborate it | Fjöldi prentaðra víddarmerkinga sem fundust með staðbundnu OCR: {n}; OCR-gildi er ráðgefandi nema sjálfstæð innbyggð vektorrúmfræði og mælikvarði staðfesti það |
| `cov.ocr.geometry_corroborated` | {n} OCR-derived annotation(s) have independent native geometry and scale agreement; they remain candidates for human review, not confirmed defects | Fjöldi OCR-víddarmerkinga með sjálfstæða innbyggða rúmfræði og samræmi við mælikvarða: {n}; þær eru áfram efni til mannlegrar yfirferðar, ekki staðfestir gallar |
| `cov.ocr.comparison_admitted` | {n} OCR-derived value(s) were also corroborated by an existing admitted element-bound chain and entered the existing deterministic V1 type-level comparison; each remains an advisory candidate, not a confirmed native text reading or a confirmed defect | Fjöldi OCR-gilda sem einnig voru staðfest með fyrirliggjandi samþykktri keðju bundinni byggingarhluta og gengu í fyrirliggjandi ákvörðunarbundinn V1-samanburð á gerðarstigi: {n}; hvert þeirra er áfram ráðgefandi tillaga, ekki staðfestur lestur innbyggðs texta og ekki staðfestur galli |
| `cov.ocr.stale` | {n} OCR-derived annotation(s) carry an older engineering-admission contract and are excluded from current engineering coverage; their derived comparison is deferred until the page is revalidated. Raw OCR observations remain reusable and are not re-inferred merely because this interpretation changed | Fjöldi OCR-víddarmerkinga sem bera eldri skilmála um verkfræðilegt samþykki og eru ekki taldar með í núverandi verkfræðilegri þekju: {n}; samanburður sem leiddur er af þeim bíður endursannprófunar blaðsíðunnar. Hráar OCR-athuganir eru áfram endurnýtanlegar og eru ekki endurleiddar eingöngu vegna þess að þessi túlkun breyttist |
| `cov.ocr.comparison_admitted_stale` | {n} stale OCR value(s) were historically comparison-eligible but are NOT currently admitted to a valid engineering comparison; they are awaiting revalidation, not a current result | Fjöldi úreltra OCR-gilda sem voru áður samanburðarhæf en eru EKKI samþykkt í gildan verkfræðilegan samanburð núna: {n}; þau bíða endursannprófunar og eru ekki núverandi niðurstaða |
| `cov.ocr.regions_no_text` | {n} required OCR region(s) contained visible content but OCR recognized no text; they remain unread (inspection status content_no_text), not confidently blank | Fjöldi OCR-svæða sem þurfti að lesa og innihéldu sýnilegt efni en OCR fann engan texta: {n}; þau eru áfram ólesin (skoðunarstaða content_no_text), ekki með vissu auð |
| `cov.ocr.regions_inspected_no_text` | {n} required OCR region(s) were confidently blank and inspected without inference (inspection status inspected_no_text); that is an accounted-for inspection, not a text read | Fjöldi OCR-svæða sem þurfti að lesa og voru með vissu auð og skoðuð án ályktunar (skoðunarstaða inspected_no_text): {n}; það er skoðun sem gerð er skil, ekki lestur texta |
| `cov.raster.partial` | {n} page(s) required a raster/OCR read but no scale-corroborated dimension annotation or qualified geometric measurement was established on those pages. Raster engineering coverage is partial and the absence of findings is not a clean result | Fjöldi blaðsíðna sem þurftu raster/OCR-lestur án mælikvarðastaðfestrar víddarmerkingar eða hæfrar rúmfræðilegrar mælingar: {n}. Rasterverkfræðileg þekja er hlutaþekja og fjarvera niðurstaðna jafngildir ekki hreinni niðurstöðu |
| `cov.pages.merged_missing` | {n} page(s) have no completed read-coverage result under the current index policy | Fjöldi blaðsíðna án fullbúinnar lestrarþekju samkvæmt núverandi skráningarreglum: {n} |
| `cov.pages.missing` | {n} page(s) were not evaluated in the current coverage pass | Fjöldi blaðsíðna sem ekki voru metnar í núverandi þekjukeyrslu: {n} |
| `cov.pages.none_recorded` | no page has a recorded read-coverage result; coverage is not evaluated | Engin blaðsíða hefur skráða lestrarþekju; þekjan er ekki metin |
| `cov.overall.incomplete` | overall analysis coverage is incomplete; absence of findings is not evidence of a clean drawing | Heildarþekja greiningarinnar er ófullnægjandi; fjarvera niðurstaðna er ekki sönnun þess að teikningin sé hrein |
| `cov.overall.not_evaluated` | task completion does not establish that the drawings were read or engineering-assessed | Lok vinnslu staðfesta ekki að teikningarnar hafi verið lesnar eða verkfræðilega metnar |

Old → new line numbers of the converted call sites (`analysis_coverage.py`, HEAD → this tree): extraction failed 747→752, alternative read 750→756, not indexed 753→761, failed indexing 755→763, pass not final 758→766; identity unresolved 1073→1080, ambiguous 1077→1084, competing 1083→1088, stale 1088→1094, insufficient 1094→1098; unresolved reference 1103→1107, document completeness 1132→1136; qualified subjects 1461→1453, withheld 1470→1466; geometry-first 1478→1475, scale contradiction 1487→1480; OCR recovered 1495→1485, corroborated 1501→1491, comparison admitted 1507→1497, stale 1515→1503, stale comparison admitted 1524→1509, regions no text 1530→1515, regions inspected 1537→1519; raster partial 1795→1777; merged missing 1811→1791, missing pages 1816→1794, none recorded 1826→1801; overall incomplete 1878→1851, not evaluated 1882→1853. The three measurement-subject fragments are new messages with no old call site.

The measurement description is composed as a nested message
(`measurement_subjects_description` uses the existing `gl.list.and` key), and the
qualified sentence takes it as a parameter. The English form is exactly the former
`X and Y` composition; the Icelandic form is a "Fjöldi ...: {n}" label list.

Icelandic style: every page/annotation/reference count sentence starts with
`Fjöldi <noun>` and puts the count after a colon, so the noun form is correct for
every count. No "síða/síður", "blaðsíða/blaðsíður" or `page(s)` slash form is used
in Icelandic. No claim was strengthened or weakened in translation.

## English-byte proof

Before editing, `tests/_ev15b8b_cases.py` and `tests/_ev15b8b_capture.py` captured
`locale="en"` output for 16 synthetic branch cases into
`tests/golden/ev15b8b_text_en.json`. Every one of the 32 sentence fragments
(including the three measurement-subject forms) is present in the golden; the test
asserts that, so a branch that stops firing fails the slice's own test. A 17th case
(`many_counts`) exercises several sentences at once with counts above one and one
zero group; it was added after the conversion and its English was compared against
the HEAD producer (`git show HEAD:…analysis_coverage.py`) running on the same
synthetic state (`equal True`), so it also pins pre-conversion bytes. The golden is
now 10,655 bytes, SHA-256
`17C507656B0A60E750510174BD2ECD769B9707D7806E5558875B7A51BFFE4B78`.

After the conversion, the original 16 cases produced byte-identical English:
verified directly before any golden was touched (`mismatches []`) and pinned by
`tests/test_ev15b8b_text.py` (39 tests). The capture script was re-run only after
that comparison and produced the same bytes for those 16 cases.

## Rule 3 audit (no code branches on these sentences)

Searched the engine, bridge, desktop and Rust sources for each sentence and its
distinctive fragments:

- no rule, finding, contract, scheduler, bridge or desktop code matches these
  strings; they are terminal display text only;
- the two stored-text filters (`reasons_json` English prefixes) touch stored text,
  not these sentences, and were not changed;
- the PDF timeout filter matches "hard wall-clock" / "OCR inference exceeded",
  produced by the OCR runtime, not by these sentences;
- the only matches were test assertions (listed below), golden files and comments.

## Tests changed (each with a one-line reason)

- `test_adaptive_engine_2a_measurement_subject.py`: asserts `grid-ásviðfanga`
  instead of "grid-axis span subject" — the coverage limitation is now Icelandic.
- `test_construction_review_17_feature_span.py`: asserts `eiginleikaviðfanga`
  instead of "feature-line span" — same reason.
- `test_construction_review_19_geometry_first.py`: asserts
  `stangast á við óháða mælda lengd` instead of "disagree with an independently" —
  same reason.
- `test_ocr_integration.py`: asserts `raster/OCR-lestur` instead of "required a
  raster/OCR read but" — same reason.
- `test_offline_core1.py`: asserts `annan lestur` instead of "alternative read" — same
  reason.
- `test_offline_core1_fixture.py`: asserts `annan lestur` / `staðbundnu ocr` instead
  of "alternative read" / "local ocr" — same reason.
- `test_construction_review_26_raster_coverage_truth.py`: the pinned fragment is
  `raster/OCR-lestur` — same reason.
- `test_core3af_failure_propagation.py`: asserts the Icelandic overall-incomplete
  sentence — same reason.
- version pins updated in eight files (`COVERAGE_VERSION`, `CONTRACT_VERSION`,
  `REPORT_VERSION`).

Goldens updated, all synthetic fixtures:

- `ev15b2_text_is.json`: three coverage cases and three contract cases (their
  coverage limitation lists), only the converted lines; verified line by line;
- `ev15b2b_text_is.json`: two adaptive-contract cases, one line each;
- `ev15b3a/b/c/d_report_is.json`: both report kinds on the phase-5D fixture; only
  the final-limitations sentence and its line wrapping changed.

`test_wp6_review_assistant.py` builds its own literal limitation list as fixture
input and is not our producer; it was left unchanged.

## Versions and catalogue

`COVERAGE_VERSION` 1.31.0 → 1.32.0; `CONTRACT_VERSION` 1.69.1 → 1.69.2;
`REPORT_VERSION` 1.5.43 → 1.5.44. `ASSISTANT_VERSION` stays 1.4.0: the assistant
answer text is built from counts in `cat_assistant_coverage.py`; the converted
sentences reach it only as the pass-through `technical_limitations` data layer.
`INDEX_RULE_VERSION` 2.9.23, schema v19 and `bim_engine/constants.py` are unchanged
(the version constants live in their modules). Catalogue 1,849 → 1,881 keys;
snapshot re-frozen with `tools/ev15b_catalogue_snapshot.py --write` (no existing key
hash changed; `--check` is clean).

No phase-5H/5I rebaseline was needed: `test_phase5i_frozen_artifacts.py`,
`test_phase5j1_corrections.py` and `test_phase5h_quality_safeguards.py` pass
unchanged.

## Verification (commands actually run, each file in a fresh process)

`cd bim_review_engine`:

- `python tests/_ev15b8b_capture.py` (captured 16 cases; pre-conversion);
- `python -m pytest tests/test_ev15b8b_text.py -q` — 39 passed;
- `tests/test_ev15b2_text.py` 41, `test_ev15b2b_adaptive_text.py` 23,
  `test_ev15b2_locale_plumbing.py` 7, `test_ev15b0_catalogue_integrity.py` 9,
  `test_ev15b0_end_to_end.py` 3;
- `test_ev11a_identity_coverage.py` 4,
  `test_construction_review_26_raster_coverage_truth.py` 2,
  `test_ocr_integration.py` 10, `test_offline_core1.py` 11,
  `test_offline_core1_fixture.py` 3,
  `test_construction_review_17_feature_span.py` 11,
  `test_construction_review_19_geometry_first.py` 7,
  `test_adaptive_engine_2a_measurement_subject.py` 12,
  `test_core3af_failure_propagation.py` 10;
- reports: `test_ev15b3a_report_pdf.py` 4, `3b` 4, `3c` 5, `3d` 4;
- assistant goldens: `test_ev15b4a_assistant_english.py` 117,
  `4b` 258 passed / 4 skipped, `4c` 205 / 18 skipped, `4d` 153;
- neighbours: `test_core_q7_comparison_relationship_truth.py` 17,
  `test_ev14b_review_probes.py` 24 / 1 skipped, `test_ev9f_identity_guard.py` 16,
  `test_stage4b_p1_provenance.py` 9, `test_core_reports_1_consistency.py` 7,
  `test_construction_review_8_foundation.py` 19,
  `test_construction_review_9_issue_grouping.py` 1 / 10 skipped,
  `test_phase4e4_contracts.py` 25 / 1 skipped, `test_review_carry.py` 27,
  `test_adaptive_analysis.py` 6, `test_construction_review_5_ocr_documentary.py` 9,
  `test_construction_review_6_ocr_documentary.py` 13,
  `test_construction_review_7_dimension_chain.py` 17,
  `test_core3b_cross_revision.py` 39, `test_core_ai_6_context_assistant.py` 21,
  `test_dimension_chain_member.py` 24,
  `test_v2_corrective_localized_contract.py` 16,
  `test_wp6_review_assistant.py` 54, `test_ev15b1c_finding_text.py` 43,
  `test_ev15b1b_finding_text.py` 61;
- frozen guards: `test_phase5i_frozen_artifacts.py` 4,
  `test_phase5j1_corrections.py` 28, `test_phase5h_quality_safeguards.py` 17;
- `python tools/ev15b_catalogue_snapshot.py --check` — clean (1,881 keys).

`cd desktop`: `npm run test:i18n-parity` — OK, 1,725 keys in both languages.

All checks above passed on the final tree. The full `python -m pytest tests -q`
suite was **not** run: the phase's gate list names the focused files, the
catalogue, the assistant/report goldens and i18n parity, and the change is
engine-text-only with no rule, schema or desktop code touched.

## Not verified

- Native GUI and a real 0.10.1 package (no build was authorized or made).
- A real client drawing: the branch set is synthetic and deterministic; no census
  on real data was performed for a text-only change.
- The declared gaps above remain English in Icelandic output.

## Workspace note

The first `write` of `tests/_ev15b8b_cases.py` resolved into the stale accented
sibling directory (`…númera sníða`, not the authoritative `…númera sniða`). It was
copied into the authoritative repository and the stray file was removed; the stale
sibling is not a git repository and no tracked source there was read or changed.
All later file operations used the authoritative root's 8.3 short path to avoid the
accented-path ambiguity.
