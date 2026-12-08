# Packaging validation — 2026-12-08

## Project preservation and scope

No applicable AGENTS.md was found at the source project or its ancestor directories. The source Webots folder has no project Git repository or remote; the only nested repository belongs to an unrelated maze-generator lab and was excluded. A separate clean copy was created. All 322 included original files match SHA-256 hashes in [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json), which records their original relative locations. Packaging does not alter source controller behaviour, gains, saved starting poses, data labels or image contents. The later saved user-authored right-sign position/material update is included verbatim, as described below. Two older controllers were moved into the documented backups folder only. Source files and unrelated parent-folder labs were not altered.

Packaging adds documentation, dependency lists, analysis/audit/validation scripts, derived plots/JSON and `.gitkeep` markers in 35 empty dataset class directories. Finder metadata, Python caches, virtual environments and unrelated labs are excluded. No licence was chosen for team or third-party material.

## Checks executed now

- Python source syntax compiled in memory for active controllers, collector, historical backups and analysis scripts; no controller was imported/executed for this check.
- Imports inspected: active code uses Webots `controller`, NumPy, OpenCV and the standard library; collector is a local module. Analysis additionally uses Matplotlib/Pillow. Dependencies are documented separately; no CNN framework is implied.
- Three world headers, balanced delimiters, assigned local controller entrypoints, camera fields and local texture references checked. All three required PNG textures exist. External PROTO references are pinned to R2025a, but this static check does not prove a successful world load or network resolution of every upstream asset.
- All CSV rows checked for consistent column counts and JSON files parsed. Designated baseline/PD and stop-run metrics were recalculated from CSV and matched available JSON values, including counts, gains and speed calculations. Junction state sequences and encoder endpoints were derived from CSV; the left summary matches its CSV. The earlier 19:01 right summary JSON remains missing; the repeat 19:31 original summary exists and matches its CSV.
- All 288 dataset PNGs fully decoded and dimensions/hashes audited. Zero corrupt images; four exact background duplicate groups. New contact sheets reviewed for all added images. Two early right-labeled crops lack a readable arrow and are flagged, with repetitive sign views documented in DATASET_REVIEW.md; originals remain intact.
- Git whitespace review identified original CSV CRLF endings and one trailing-space line in a historical backup; both were intentionally preserved to retain original bytes. New packaging text passed whitespace checks.
- Local Markdown link targets checked. Original-file hashes rechecked after packaging. Staged paths and content reviewed for unrelated files and credential/private-key patterns; no such material found. Standard Git ignore rules retain PNGs, CSVs, JSONs, plots and assets.
- Dataset is 453,486 image bytes and is delivered directly in Git. Largest project files are below GitHub's 100 MiB block threshold; [GitHub hosting limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github) were checked before commit. No large-file indirection is necessary.

Run `python scripts/validate.py` to repeat static checks and `python scripts/analyze.py` / `python scripts/audit_dataset.py` to reproduce derived evidence. Validation is not a substitute for running Webots.

## Simulation limitation

Webots R2025a is installed, confirmed by app metadata. Attempting its executable failed with “Incompatible processor. This Qt build requires ... neon”. An x86_64 launch attempt also exited with code 134 and macOS pasteboard/service connection errors. Thus no fresh world-load, GUI, controller smoke run or full end-to-end simulation is claimed. Saved worlds were never opened/resaved or modified during these attempts. Previous user-run CSV/JSON files and the user's manual stop/resume confirmation are distinct from the static/data checks executed now.

## Known gaps

`vision_loop_signs.wbt` does not exist (the actual loop world already has three boards). The earlier 19:01 right-junction JSON is absent; the repeat 19:31 trial now includes a validated original CSV/JSON pair. The dataset now has 24 right-labeled crops across two sessions; two early examples need review, class balance/diversity remain limited and cross-session duplicates need split-aware handling. CNN training/classification, automatic junction detection/handling, combined course/controller, autonomous sign-triggered responses, independent lap completion evidence and final report/demo remain unfinished.

## Complete project-file inclusion

A second source-to-repository audit included all six available project-specific hidden Webots settings/previews: `.junction_test.jpg`, `.vision_loop_world.jpg`, `.vision_loop_world.wbproj`, `.vision_sign_project.wbproj`, `.vision_sign_world.jpg` and `.vision_sign_world.wbproj`, under `worlds/`. All actual project controllers, source modules, backups, world files, textures, recordings and dataset images are represented by byte-preserved files in the manifest. Missing expected filenames described above are absent from the source itself, not omitted uploads.

## Repeat right-turn validation

Added the original `junction_20261208_193155_753337.csv` and `.json` from the user's repeat test. Verified direction right, DONE endpoint, full state transition timestamps, encoder angle/distances, and zero missing-line samples during approach/exit. Updated derived metrics and the junction plot to include this repeat trial. Both original files are hash-verified in the source manifest. Dataset collection was not part of this repeat test.

## Right-sign visibility/material and dataset update

Rechecked source/repository AGENTS.md locations, clean worktree, origin and main branch; synced without rewriting history. Saved loop diff changes only right-sign translation (`-0.25 0.72 0.045` → `-0.35 0.56 0.035`) and adds `emissiveColorMap` using the existing right-arrow texture. Saved text omits `emissiveIntensity`; installed and upstream R2025a node defaults were checked as 1. No source material line was invented. All controller/collector source files and three textures match the prior commit exactly. Referenced local textures exist and decode. Loop track geometry, robot pose and camera fields are unchanged.

Added 211 PNGs without replacing any existing capture. All 288 originals decode and are represented in both the per-image audit manifest and source hash manifest. Session/class counts, empty folders and duplicates were checked; contact sheets include every new image. Screenshot V≈48 is user-reported diagnostic evidence rather than a verified camera-buffer measurement. Collection success is user-reported and supported by saved crops; no fresh simulation or CNN test is claimed. Only the saved loop, new dataset files/folder markers, audit script/results and related documentation were selected for this update. New unrelated logs and GUI state were not copied.
