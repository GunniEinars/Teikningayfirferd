# Third-party notices

The installed application bundles third-party components. This file records the
licensing obligations relevant to redistribution; it is not legal advice.

| Component | Version used | License | Notes |
|---|---|---|---|
| Python | 3.12.x | PSF License | Frozen private runtime. |
| PyMuPDF (MuPDF) | 1.27.2.3 | **AGPL-3.0 or commercial** | Existing redistributed component. A commercial licence is required for a closed-source redistribution that does not comply with AGPL-3.0. This is a pre-existing release/licensing question, not introduced by the spatial engine. |
| NumPy | 2.5.2 | BSD-3-Clause | Required by Shapely. |
| Shapely | 2.2.0 | BSD-3-Clause | Spatial operations layer. |
| GEOS | 3.14.1 (bundled in the Shapely Windows wheel) | LGPL-2.1-or-later | Dynamically linked shared library. The LGPL requires notice, the licence text, and the ability to replace the library. The DLLs are shipped unmodified in the engine bundle; the corresponding source is available from the GEOS project. |
| RapidOCR | 3.10.0 | Apache-2.0 | Stage 1 offline OCR adapter, reused by the Stage 3 experimental fusion path. Vendored/test-only; **not present in the 0.7.9 installer or frozen sidecar**. |
| ONNX Runtime | 1.31.0 | MIT | CPU-only inference runtime for the pinned OCR models. Not present in the current installer. |
| OpenCV (headless) | 5.0.0.93 | Apache-2.0 | Image preprocessing used by RapidOCR. Not present in the current installer. |
| Pillow | 13.0.0 | HPND | Image decoding/resizing for OCR crops. Not present in the current installer. |
| PyYAML | 6.0.3 | MIT | RapidOCR configuration. |
| OmegaConf | 2.4.0 | BSD-3-Clause | RapidOCR configuration. |
| pyclipper | 1.4.0 | MIT | RapidOCR polygon processing. |
| tqdm | 4.70.1 | MPL-2.0 AND MIT | Progress reporting in the OCR dependency stack. |
| requests | 2.34.2 | Apache-2.0 | Installed as a RapidOCR dependency; the OCR path never uses it for network access. |
| colorlog | 6.12.0 | MIT | RapidOCR logging. |
| protobuf | 7.36.2 | BSD-3-Clause | ONNX Runtime dependency. |
| flatbuffers | 25.12.19 | Apache-2.0 | ONNX Runtime dependency. |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | Python packaging dependency. |
| NetworkX | 3.7 | BSD-3-Clause | RapidOCR dependency. |
| tabulate | 0.10.0 | MIT | RapidOCR dependency. |
| certifi / charset-normalizer / idna / urllib3 | 2026.10.19 / 3.5.2 / 3.20 / 2.8.0 | MPL-2.0 / MIT / BSD-3-Clause / MIT | Transitive `requests` dependencies. |

The application does not modify Shapely or GEOS. No third-party component
receives drawing content; the spatial layer operates locally.

## Stage 1 offline OCR model bundle (vendored, not yet in an installer)

The Stage 1 OCR foundation vendors three ONNX model files, a versioned manifest
and the upstream notices under `bim_review_engine/bim_engine/ocr_models/`. They
are **not** part of the accepted 0.7.9 installer, the frozen sidecar or any
release artifact yet.

| Model | Bytes | SHA-256 | License / provenance |
|---|---:|---|---|
| `PP-OCRv6_det_small.onnx` | 9,929,594 | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` | Apache-2.0; PaddleOCR PP-OCRv6 small detection, repackaged by RapidOCR 3.10.0 from the RapidAI/RapidOCR ModelScope ONNX release v3.9.2. |
| `PP-OCRv6_rec_small.onnx` | 21,234,383 | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` | Apache-2.0; PaddleOCR PP-OCRv6 small recognition, same redistribution provenance. |
| `ch_ppocr_mobile_v2.0_cls_mobile.onnx` | 585,532 | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` | Apache-2.0; legacy PaddleOCR text-angle classifier, same redistribution provenance. |

Copyright in the upstream weights is held by Baidu and/or the applicable
Stage 3 native/OCR fusion adds **no new third-party dependency**; it uses the
same pinned RapidOCR/ONNX/OpenCV/Pillow/NumPy stack and the same three verified
models. Packaging and installer inclusion remain Stage 6 work and are **not**
claimed here.

PaddleOCR rights holders. RapidOCR does not claim ownership. Apache-2.0 permits
commercial redistribution subject to its notice/licence conditions. The complete
model notice is
`bim_review_engine/bim_engine/ocr_models/MODEL_LICENSES.md`; the Apache-2.0 text
is `bim_review_engine/bim_engine/ocr_models/LICENSE-APACHE-2.0.txt`. The manifest
is `bim_review_engine/bim_engine/ocr_models/manifest.json`.

When preparing a release that actually bundles OCR, include these notice/licence
files in the installer payload, verify the model hashes from the installed
sidecar, and record the resulting installer size and provenance.

**Stage 2 native generalisation introduces no new third-party component.** It
uses the existing PyMuPDF text/geometry path and Python standard library only.
The OCR dependency stack and model bundle remain Stage 1, feature-flagged OFF,
and are not part of the accepted 0.7.9 installer.

When preparing a release, include the full licence texts for every bundled
component in the installer payload and verify the PyMuPDF AGPL/commercial
position in `RELEASING.md`.
