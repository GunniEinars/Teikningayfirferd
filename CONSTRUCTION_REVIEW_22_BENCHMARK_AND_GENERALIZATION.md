# CONSTRUCTION REVIEW-22 — BENCHMARK AND GENERALIZATION

Date: 2026-11-10

## 1. Benchmark sources preserved

CR22 did not acquire a new professional PDF corpus. It reused the sources
already registered and licensed by CR15–CR21:

| Source | Licence / provenance | Role in CR22 | Classification |
|---|---|---|---|
| 44-sheet Icelandic structural reference collection | Preserved real project evidence; bytes are not in Git | V1/V2 integration regression; 18 V1 current comparisons / 10 claims | Real project, not independent holdout (non-blind) |
| 116-sheet structural collection | Preserved real project evidence | R-J1/R-J2 regression only; not re-run for V2 | Real project, non-blind |
| 19-family Icelandic corpus | Preserved `drawing-corpus/generalization-1`; manifests 2026-11-06 | Not re-indexed for CR22 | Real project family, non-blind |
| WCU Upper Campus Event Center (49 pages, 7 disciplines) | Real Bluebeam bid set; copyright retained; bytes outside Git under `C:\Users\goe\Build\_teikningayfirferd_benchmarks\` | Existing imperial benchmark; not re-run for V2 | Real professional set, no shared engineering subject found in CR15–CR17; **not** an engineering-verified comparison holdout |
| Farmhouse Drawing Set V-001 (25 pages) | Wikimedia/Amatect, CC BY-SA 3.0 | View/scale audit below | Educational architectural set, **not** a professional multi-discipline construction set |
| BIM4LCA Office Timber IFC models | CC BY-SA 4.0; hash-verified outside Git | Existing CR20 model-derived ARCH/STRUCT alignment and one equal `TYPELEVEL:K1` comparison | Model-derived controlled demonstration, not independently authored PDF sheets |
| TUM GNI IFC models | CC BY 4.0 | Existing Lane B model ground truth; not used as professional drawings | Model dataset |
| Controlled synthetic fixtures | In-repo `tests/_pdf_fixture.py` and CR fixtures | V2 equal/different/refusal controls | Synthetic; never a real construction defect |

Poughkeepsie, Fairfax and Mendocino remained unacquirable from this host
(HTTP 404/403), as recorded by CR15. The buildingSMART/IfcOpenShell route is
benchmark-preparation tooling, not a professional drawing holdout.

## 2. Farmhouse view and scale audit (Phase G)

The persisted farmhouse run was audited read-only from the isolated CR21 database
(`drawing_views`, 50 rows). The counts reproduce CR21:

| Quantity | Value |
|---|---|
| Pages | 25 |
| Detected views | **50** |
| `scale_status=explicit` | **45** |
| `unresolved` | 4 |
| `ambiguous` | 1 |
| View scope | 32 `view`, 18 `page` |
| Region basis | 18 `declaration_anchor`, 14 `page_scope_single_declaration`, 14 `geometry_cluster`, 4 `page_scope_no_declaration` |
| Pages with one view | 18 |
| Pages with 2–7 views | 7 |
| Exact duplicate view regions | **0** |
| High-overlap pairs (IoU > 0.5) | **0** |
| Pages with zero views | 0 |
| Explicit declarations | `SCALE: 1/4" =1'-0"` (16), `1/2"` (13), `1-1/2"` (12), `3/4"` (7), `1/16"` (1) |

The 25 → 50 increase is therefore genuine additional view structure, not duplicate
view creation. The ambiguous case is `MANTLE DETAIL`, which carries two local
scale declarations (`3/4"` and `1-1/2"`); it is correctly `ambiguous` rather than
choosing one. Four pages have no recognized declaration and remain
`page_scope_no_declaration`/`unresolved`; that is truthful.

No global scale ceiling was raised and no civil/site subsystem was created. A
1:1200 site plan is not silently admitted; it remains unresolved unless an
explicit recognisable declaration and a supported view/evidence contract exist.
No production change was made by this audit.

## 3. Generalization claims

CR22 can claim:

- the V2 integration works on the **known 44-sheet structural reference**;
- a controlled synthetic changed-value case reaches the V2 checker;
- the existing cross-drawing and shared-section authorities are reused without a
  value-derived shortcut.

CR22 cannot claim:

- a new real professional multi-discipline project was analysed;
- a real different-value cross-section/cross-discipline comparison was found;
- the V2 result generalizes to unfamiliar producers;
- the WCU imperial set produces a comparable V2 subject;
- a model-derived IFC projection is an independently authored construction sheet.

The real professional generalization gate remains **PARTIAL/BLOCKED BY SOURCE
EVIDENCE**, not ACCEPTABLE.
