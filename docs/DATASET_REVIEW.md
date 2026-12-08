# Dataset review

All 77 original PNGs in session `20261208_175755` were decoded and inspected using exhaustive contact sheets. No corrupt image or obvious class-label mismatch was found. No image was removed or relabeled. There are no byte-identical duplicates, but sequential images are visually very similar.

| Class | Count | Observed dimensions (width × height) | Review |
| --- | ---: | --- | --- |
| stop | 31 | 36–61 × 26–48 px | Red STOP boards; early frames are small and oblique |
| left | 15 | 42–43 × 45–51 px | Blue left arrows; narrow/oblique views and dark arrow contrast |
| right | 0 | none | Missing class; collect before four-class training |
| background | 31 | 64 × 48 px | Line, floor, walls and sky/horizon; no obvious sign included |

Review candidates before training (paths relative to `controllers/vision_controller/sign_dataset/20261208_175755/`): `stop/00000.png` through `stop/00010.png` have small/oblique boards and tight context; all `left/00000.png` through `left/00014.png` share a narrow range of side views with dark arrows. These are data-quality/diversity concerns, not established mislabels. Background `00000.png` and `00026.png` contain sky/horizon, which should be represented in deployment or considered during review. Preserve these examples pending team review.

Contact sheets include every image with its filename:

- [Stop: 31 images](../results/dataset/20261208_175755_stop.jpg)
- [Left: 15 images](../results/dataset/20261208_175755_left.jpg)
- [Background: 31 images](../results/dataset/20261208_175755_background.jpg)

[Audit JSON](../results/dataset/audit.json) contains exact per-size distributions, per-session/class counts, empty classes, corrupt-image results and duplicate groups. Three later sessions are entirely empty. Their creation is consistent with the collector constructing folders at startup even with capture disabled; no successful captures are claimed for them.

Known synthetic board colours assist automatic labels/crop proposals. These are cropped colour-derived labels, not hand-annotated full frames or CNN predictions. This tiny single-session dataset cannot establish four-class accuracy. Collect multiple independent sessions and right signs before designing session-held-out train/validation/test partitions. No split was created. Do not mirror directional signs without changing their labels.
