# Current project validation — 9 December 2026

Run `python scripts/validate.py`. Paths resolve relative to the repository, checks print as JSON, and failures produce a nonzero exit. The script reads files only and requires Pillow for image decoding, but neither TensorFlow nor Webots. It does not access the network, refresh hashes, modify results, or run simulation.

## Current files

- Compile Python files and notebook code cells in memory; parse JSON and consistent-width CSVs.
- Check local Markdown targets, including the replacement notebook. Remote/Colab availability is not tested; local edits still need publishing.
- Discover all current `.wbt` worlds dynamically; check headers, delimiters, local controller entrypoints, camera fields, and textures. There are six worlds, including the new closed-lap challenge.
- Exclude Git internals, caches, generated training runs, notebook download caches, and virtual environments. Normal `__pycache__` files are not validation errors.

## Training evidence

The [export evidence](../results/cnn_directional_brightness/README.md) is included in the repository, so checking it does not depend on Downloads or a notebook session.

- Check deployed model hash, deployment settings, and Keras archive input/output configuration.
- Decode images and compare their RGB pixel hashes with the exported audit.
- Verify retained/excluded paths, session assignments, split/class counts, and no identical retained pixels.
- Recompute saved argmax labels, confidence, correctness, class recall at ≥0.90, and confusion matrix.
- Check the selected model's saved validation direction-pair result.

This checks saved-result consistency without rerunning inference. Reload equivalence is reported by the training environment, not independently repeated here. Export files retain their original selection-rule wording and pre-Webots `NOT_EVALUATED` status; the provenance note explains the manual directional override and later course evidence.

## Measured course evidence

Default reference: [course_20261209T170631_509929Z_summary.json](../controllers/autonomous/logs/course_20261209T170631_509929Z_summary.json), with neighbouring frame and detection CSVs. Companion paths resolve locally rather than from the original user's absolute paths, making the evidence portable.

- Recompute tracking inclusion, pixel conversion, MAE/RMSE/max error, and missing-line counts.
- Check frame intervals, supervisor XY displacements, speed/distance arithmetic, moving threshold, coverage, and inference counts/timing.
- Match crop detections with frames; verify three consecutive ≥0.90 detections per accepted action.
- Reconcile expected/confirmed/completed actions, hold durations, missing/duplicate/unexpected responses, and stop counts.
- Require a successful expected-action reference and match its model/settings/controller/logger/world hashes against current artifacts. Changed artifacts need matching new run evidence rather than a silent hash refresh.

To validate a later successful reference:

```sh
python scripts/validate.py --course-summary controllers/autonomous/logs/course_<timestamp>_summary.json
```

This does not prove intended board encounter locations, a closed lap, or reliability across repeated runs. The [README](../README.md) reports the current measured values and limitations.

## Closed-lap validation

The additional `closed_lap_world` check regenerates the closed world/map in memory and compares them with the saved files. It verifies the eight-corner geometry and 16-sign count without claiming a successful simulator lap. When `--course-summary` selects a closed-lap run, evidence checks use the configured stop legs and the new controller/world/route hashes, and independently reconcile its final position, heading, ordered turns, travel distance, and lap result. See [closed-lap instructions](CLOSED_LAP.md).

## Historical packaging manifest

[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) remains an unchanged original packaging snapshot. Entries are reported as matched, changed, or missing for provenance. Expected historical source evolution does not fail current validation. An old `.wbproj` mismatch is not evidence of a steering defect; hashes from the measured run identify the relevant current artifacts.

## Regression tests

```sh
python -m unittest discover -s scripts -p "test_*.py"
```

Fake-device tests exercise controller stop scheduling and partial logs after exceptions. Logger tests check known errors/distances, response grading, and missing positions. Validator tests reject altered metrics and broken temporal evidence. We use these checks alongside our measured Webots runs.

The [original results](TEST_RESULTS.md) and [dataset review](DATASET_REVIEW.md) describe the earlier project. Their old counts and pending-work statements are not current status.
