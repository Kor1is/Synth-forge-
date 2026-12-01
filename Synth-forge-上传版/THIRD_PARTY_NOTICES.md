# Third-Party Notices

Infinity Workbench is distributed under the MIT License. The source tree does
**not** vendor, copy, or redistribute third-party source code, artwork, sequence
records, or model files. Dependencies are installed separately through
`requirements.txt`; their licenses continue to apply.

The released source package contains no prebuilt runtime or bundled binaries.
Optional GPL tooling is never bundled.

## Direct runtime dependencies

| Package | Version Constraint | License | Upstream |
| --- | --- | --- | --- |
| Streamlit | >=1.40.0 | Apache-2.0 | https://github.com/streamlit/streamlit |
| pandas | >=2.2.0 | BSD-3-Clause | https://github.com/pandas-dev/pandas |
| NumPy | >=2.0.0 | BSD-3-Clause | https://github.com/numpy/numpy |
| Matplotlib | >=3.9.0 | PSF-based Matplotlib License | https://github.com/matplotlib/matplotlib |
| Biopython | >=1.84 | BSD-3-Clause | https://github.com/biopython/biopython |
| Jinja2 | >=3.1.4 | BSD-3-Clause | https://github.com/pallets/jinja |
| openpyxl | >=3.1.5 | MIT | https://foss.heptapod.net/openpyxl/openpyxl |
| Pillow | >=10.4.0 | HPND | https://github.com/python-pillow/Pillow |
| Biotite | >=1.0.0 | BSD-3-Clause | https://github.com/biotite-dev/biotite |

Development dependency: pytest >=8.0.0 (MIT). It is used only for the test suite
and is not required at runtime.

## Optional dependencies

These are deliberately excluded from the default MIT runtime bundle:

| Package / tool | License | Purpose |
| --- | --- | --- |
| COBRApy | GPL-3.0 | M4 SBML / flux analysis. Optional; M4 returns `E_DEP_MISSING` when absent. |
| WeasyPrint | BSD-3-Clause | Optional PDF export. Reports print from HTML without it. |
| ColabFold | MIT (upstream) | Optional external executable for M7. Invoked via `subprocess` only. |
| Cello | BSD-3-Clause (upstream) | Optional external Java tool for M12. Invoked via `subprocess` only. |
| DNA Weaver | MIT (upstream) | Optional M11 assembly library. A built-in overlap fallback is used when absent. |

## Data, fonts, and visual assets

- All sequences under `data/` are original synthetic strings generated for this
  project. They are not derived from Addgene, iGEM, GenBank, or any publication.
- The SBML model under `data/demo/m4/` is a minimal synthetic toy model.
- PDB and GenBank fixtures are synthetic coordinates/records created locally.
- `docs/assets/app-icon.png` and `docs/assets/app.ico` are original generated assets.
- No third-party screenshots, icons, illustrations, or datasets are included.
