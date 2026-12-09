# Dataset review — current local captures

> Historical review of the original 288-image collection. The project now has 414 images; see the [current README](../README.md) and [export evidence](../results/cnn_directional_brightness/README.md) for the present splits and exclusions.

All **288 PNGs** were fully decoded. All 211 newly added images were inspected through exhaustive labeled contact sheets; the original 77 were reviewed previously and remain byte-identical. There are zero corrupt images. No original was deleted, relabeled or overwritten. Counts below are valid decoded images.

| Original session | stop | left | right | background | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| 20261208_175755 | 31 | 15 | 0 | 31 | 77 |
| 20261208_182536 | 0 | 0 | 0 | 0 | 0 |
| 20261208_182854 | 0 | 0 | 0 | 0 | 0 |
| 20261208_184244 | 0 | 0 | 0 | 0 | 0 |
| 20261208_193348 | 0 | 0 | 0 | 0 | 0 |
| 20261208_193913 | 30 | 23 | 2 | 30 | 85 |
| 20261208_194251 | 0 | 0 | 0 | 0 | 0 |
| 20261208_194317 | 0 | 0 | 0 | 0 | 0 |
| 20261208_194504 | 0 | 0 | 0 | 0 | 0 |
| 20261208_194516 | 0 | 0 | 0 | 0 | 0 |
| 20261208_194634 | 0 | 14 | 0 | 14 | 28 |
| 20261208_195014 | 31 | 14 | 22 | 31 | 98 |
| **Total** | **92** | **66** | **24** | **106** | **288** |

## Label and quality findings

- Latest `20261208_195014/right/00000.png` through `00021.png`: 22 visible green boards with readable white right arrows. Variation is limited, with repeated similar views and small/oblique early crops; this is not evidence of recognition accuracy.
- **Questionable labels/content:** `20261208_193913/right/00000.png` and `00001.png` show green board fragments without a readable right arrow. They may be side/partial views or colour-only proposals; no definitive directional visual label can be established from these crops. Preserve the original `right` labels and have the team review them before training. The audit counts them as valid image files, not as manually approved training examples.
- Stop crops show red STOP boards; left crops show blue left arrows. No obvious wrong label was found in the reviewed stop/left/background sheets. Early stop views are small and oblique, while left arrows are often dark and viewed from the side. Backgrounds include floor, line, walls and sky/horizon.
- Eight sessions are entirely empty; 35 class folders are empty overall. Startup creates folders even when collection is off. Empty folders are preserved with `.gitkeep`.

## Duplicate and leakage findings

The exact-byte audit finds **four background duplicate groups**, containing 15 files total (11 repeated copies beyond one per group), with matches across sessions. Exact paths are listed in [audit.json](../results/dataset/audit.json). No sign image is byte-identical to another image.

The stop/left sequences repeat very similar board views both within and across sessions; for example compare `20261208_193913/left/00000.png` through `00013.png` with `20261208_194634/left/00000.png` through `00013.png` and `20261208_195014/left/00000.png` through `00013.png`. These ranges are visually repetitive and should not be treated as independent scene diversity. Timestamps/robot-pose traces are not embedded in PNGs, so stationary capture cannot be established from the files alone. An automated conservative screen found zero adjacent RGB-resized (32×32) mean-difference pairs below 1.0/255; this does not invalidate the visual low-diversity concern or rule out broader near-duplicates. No duplicate was removed.

Use **session-level train/validation/test splitting**, then check exact and visual duplicates across partitions. Deterministic background sampling and repeated simulated trajectories can leak even across sessions. Collect independently varied sessions before claiming generalisation. No split was created. Do not mirror left/right without changing their labels.

## Dimensions, provenance and collection fix

[Audit JSON](../results/dataset/audit.json) gives exact dimensions by session/class, valid counts, corrupt-image findings and duplicate paths. [Image manifest](../results/dataset/manifest.json) records each original image's path, label, session, dimensions, bytes and SHA-256. Total original image bytes: 453,486.

Known synthetic board colours assist labels and crop proposals; these are not CNN predictions or human annotations. See the [README troubleshooting fix](../README.md#right-sign-visibility-and-brightness-fix) for saved right-sign position/material evidence, unchanged collector thresholds and the distinction between screenshot brightness and the original camera buffer. The latest session has 22 readable right crops following the user's reported successful fix; older session material history is not independently recoverable. Emissive rendering is a simulation choice, and other lighting still needs evaluation.

## Contact sheets

Every nonempty session/class has an exhaustive sheet:

- [20261208_175755 / stop: 31 images](../results/dataset/20261208_175755_stop.jpg)
- [20261208_175755 / left: 15 images](../results/dataset/20261208_175755_left.jpg)
- [20261208_175755 / background: 31 images](../results/dataset/20261208_175755_background.jpg)
- [20261208_193913 / stop: 30 images](../results/dataset/20261208_193913_stop.jpg)
- [20261208_193913 / left: 23 images](../results/dataset/20261208_193913_left.jpg)
- [20261208_193913 / right: 2 images](../results/dataset/20261208_193913_right.jpg)
- [20261208_193913 / background: 30 images](../results/dataset/20261208_193913_background.jpg)
- [20261208_194634 / left: 14 images](../results/dataset/20261208_194634_left.jpg)
- [20261208_194634 / background: 14 images](../results/dataset/20261208_194634_background.jpg)
- [20261208_195014 / stop: 31 images](../results/dataset/20261208_195014_stop.jpg)
- [20261208_195014 / left: 14 images](../results/dataset/20261208_195014_left.jpg)
- [20261208_195014 / right: 22 images](../results/dataset/20261208_195014_right.jpg)
- [20261208_195014 / background: 31 images](../results/dataset/20261208_195014_background.jpg)
