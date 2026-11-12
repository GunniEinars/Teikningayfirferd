# CONSTRUCTION REVIEW-15 — Source Research

Date: 2026-11-09
Scope: independent acquisition of legally usable external construction drawing
material and a reproducible, provenance-controlled benchmark. This document
records what was actually attempted and obtained, not what was merely published.

All attempts below are `PROVEN FROM SOURCE` at the HTTP layer on 2026-11-09 from
this development host. Public availability is **not** treated as a reuse license.

## 1. Method

For each candidate the following were established before any use:

- publisher and authoritative URL;
- actual download availability (HTTP status, content type, byte length);
- license or permitted-use statement (or its absence);
- whether the content is real professional documentation, student BIM, or
  generated test data;
- redistribution restrictions and attribution obligations.

Downloaded bytes are untrusted inputs. Signature, size and SHA-256 are recorded
before any parser touches them. All rights-restricted source bytes live **outside
Git** under:

```
C:\Users\goe\Build\_teikningayfirferd_benchmarks\
```

## 2. Source registry (result of the acquisition attempt)

| id | publisher | URL | HTTP result | obtained | license status |
|----|-----------|-----|-------------|----------|----------------|
| A | Western Carolina University + McMillan Pazdan Smith / Kloesel / RVE | `https://www.wcu.edu/_files/UPPER-CAMPUS-EVENT-CENTER-DWG.pdf` | 200, `application/pdf`, 54,284,756 bytes | **YES** | publicly accessible, **copyright retained**, local evaluation only |
| B | City of Poughkeepsie, NY | `https://cityofpoughkeepsie.gov/DocumentCenter/View/4536` | 404 (canonical and alternate path) | NO | unverified |
| C | City of Fairfax, VA | `.../old-town-hall-renovation/6-oth-final-design.pdf` | 403 Forbidden | NO | copyright explicitly reserved by architect |
| D | Mendocino County, CA | `.../showpublisheddocument/32825/...` | 403 Forbidden | NO | unverified |
| E | buildingSMART Community (Sixty5 / S1) | GitHub `.../SDK - S1/README.md` | README 200; drawing PDFs are Trimble-hosted | NO (not fetched) | CC BY 4.0 |
| F | TU Munich GNI BIM Dataset | `https://zenodo.org/api/records/19722012/files/2026_BIMprojects.zip` | 200, `application/zip`, 221,053,555 bytes | **YES** | CC BY 4.0 |

Acquired hashes:

- Source A: SHA-256 `BEC1AD27AC7EE869CAA67425E6BF3E9463484904844E128CCE55632306FE82AF`
- Source F archive: SHA-256 `72AA9C584D1CCBC8CCC69DCCBB32D91047CC15CC2631F4A6FCAC3BEF89E34781`
  (16 IFC models; full per-model hashes in `manifests/gni_hashes.json`)

## 3. Rights determinations

### Source A — Western Carolina University Upper Campus Event Center

- Real professional bid set, issue `BID SET 04/13/2026`, project `025638.00`,
  marked `NOT FOR CONSTRUCTION`.
- Architect: McMillan Pazdan Smith Architecture. Structural: Kloesel Engineering,
  PA. Mechanical/electrical/plumbing: RVE, Inc. Copyright retained by producers.
- **Permitted local use** is limited to local, non-distributed, read-only
  engineering evaluation in an isolated benchmark root. No drawing bytes, page
  rasters or extracted text are committed, packaged, distributed, uploaded to any
  external service, or placed in any installer. Only identifiers, hashes, counts
  and structural measurements are recorded in sanitized evidence.
- `redistribution_allowed: false`.

### Source F — TUM GNI BIM Dataset

- CC BY 4.0, attribution required.
- IFC models, **not** original construction drawings. Any model-derived drawings
  must be reported as model-derived synthetic representations, never as
  professional documentation.
- The PDF review engine must receive only PDF inputs and must never receive IFC
  GUIDs, object ids or oracle data.

### Sources B/C/D/E

Not acquired. B/C/D were blocked by HTTP 404/403 from this host; E's drawing files
sit behind a third-party host and were not needed for the Lane A baseline. They are
recorded as unacquired, not as completed acquisitions.

## 4. Failure honesty

The prior slice (CR14) stopped because no newly supplied authorized package
existed in the owner's local folders. CR15 instead attempted the researched public
and open-licensed sources above. Two sources were genuinely obtained (A and F).
Two of the four real-drawing sources (B, C, D) could not be fetched from this host;
this is recorded as `BLOCKED BY SOURCE EVIDENCE` for a second real professional
holdout, not hidden and not used as an excuse to stop the entire slice.

## 5. Reproducibility

A non-production acquisition helper is kept **outside Git** at
`_teikningayfirferd_benchmarks\tools\acquire_sources.ps1`. It performs no parsing;
it only re-fetches the recorded URLs and re-verifies hashes. It is not imported by
the application and is not a second ingestion system.
