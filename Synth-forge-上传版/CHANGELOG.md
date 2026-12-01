# Changelog

All notable changes to this project are documented here. The format follows
Keep a Changelog, and versions use semantic versioning.

## [1.1.0] - 2026-12-01

### Added

- Complete core, adapter, template, synthetic demo fixture, UI, and test suite implementation for Infinity Workbench.
- Standardized external extension SDK (`core/extensions.py`), plugin discovery under `workspace/plugins/`, and Settings UI configuration panel for M4/M7/M12 and custom user adapters.
- High-resolution custom DNA-infinity app icons (`docs/assets/app-icon.png` and multi-size `docs/assets/app.ico`).
- One-click Windows installer and Desktop shortcut creator (`一键部署与桌面快捷方式.cmd`) with icon binding, plus idempotent port-checking launcher (`启动 Infinity Workbench.cmd`).
- Automatic path anonymization in per-run logs (`<PROJECT_ROOT>`, `<USER_HOME>`).

## [1.0.0] - 2026-11-24

### Added

- Sixteen local modules: sequence analysis, codon optimization, primer design,
  metabolic analysis, lab calculations, design-rule checks, structure prediction,
  structure evaluation, sequencing verification, plasmid maps, assembly planning,
  circuit design, RBS candidates, resource library, construct diff, and batch runs.
- SQLite-backed projects, parts, constructs, strains, resources, runs, and
  artifacts, with an idempotent additive migration.
- Asynchronous run queue with queued/running/done/failed/partial/cancelled
  states, cancellation, retry, per-run logs, and SHA-256 artifact checksums.
- D1 multi-run HTML reports and D2 A4 protocol cards.
