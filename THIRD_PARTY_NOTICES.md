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

The application does not modify Shapely or GEOS. No third-party component
receives drawing content; the spatial layer operates locally.

When preparing a release, include the full licence texts for every bundled
component in the installer payload and verify the PyMuPDF AGPL/commercial
position in `RELEASING.md`.
