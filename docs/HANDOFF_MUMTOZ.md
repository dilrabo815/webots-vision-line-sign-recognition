# Handoff to Mumtoz

The camera line follower and separate encoder junction trials are implemented; CNN training and autonomous sign responses are not integrated.

## Dataset and review

Original images: `controllers/vision_controller/sign_dataset/`. A normal clone includes all **288 PNGs** directly: **stop 92, left 66, right 24, background 106**. Four of 12 sessions contain images; the other eight are empty. Latest session `20261208_195014` has 31 stop, 14 left, 22 right and 31 background. Preserve all prior sessions and labels. Read [dataset review](DATASET_REVIEW.md), [per-image manifest](../results/dataset/manifest.json) and the contact sheets before training.

The latest 22 right crops show readable arrows. Review the two older right crops `20261208_193913/right/00000.png` and `00001.png`, which lack a readable directional arrow. Four exact background duplicate groups cross sessions, and many sign views are visually repetitive. No images have been deleted or relabeled. Collect more independent viewpoints/lighting, balanced classes and hard negatives. Session-level splitting remains required, with an additional overlap audit across sessions; repeated simulated scenes can leak across nominal session boundaries.

The saved loop world moves the right sign to `-0.35 0.56 0.035` and uses `textures/right.png` in its emissive map, retaining the original artwork. Saved `emissiveIntensity` is omitted and uses the R2025a default 1. Collector and control code/thresholds are unchanged. Reported screenshot V≈48 versus the collector V≥70 threshold was diagnostic, not a direct original camera-buffer measurement. The user confirmed capture after the fix, and new images are present on disk; no fresh agent-run simulation was performed. See [README fix details](../README.md#right-sign-visibility-and-brightness-fix). Emissive appearance does not establish performance under other lighting. CNN training/evaluation and autonomous integration remain pending.

## CNN work

1. Agree on the deployment crop/proposal method and class semantics (`stop`, `left`, `right`, `background`). The collector tuple is in that order, but **it is not a saved model class-index mapping**. Training libraries may sort classes differently. Save the actual class order with the model.
2. Split by session after collecting enough sessions. Do not randomly split adjacent frames; near-duplicate leakage would overstate accuracy. Keep a truly held-out test set. Do not mirror left/right images unless labels are swapped.
3. Define and save image size, colour order (OpenCV is BGR), normalisation, aspect-ratio policy and other preprocessing with the model. Retain raw data. Assess per-class precision/recall, confusion matrix, background false positives, confidence/calibration and latency.
4. Choose a model/runtime only after checking deployment dependencies in Webots' configured Python interpreter. No TensorFlow/PyTorch dependency or model file is currently required or included.

## Behaviour integration

`vision_controller` runs the loop and exposes `StopBehavior.request_stop(now)` for a future confirmed encounter; keyboard `x` supplies the current test event. `junction_controller` is separate and uses keyboard `l`/`r` to select turns at a known calibrated junction. It does not receive CNN predictions or visually detect a junction. Do not replace either active controller with an older backup.

Connect confirmed CNN predictions to explicit behaviour requests with temporal confirmation, encounter tracking/rearm logic and safe background/uncertain handling. Retain the stop hold and resume semantics. Build a combined course/controller and automatic junction handling; the calibrated standalone junction trial is not an integrated autonomous navigation solution. Check expected starting pose, wheel radius/axle assumptions and steering after transitions.

## Final validation and delivery

Re-run comparable P/PD trials from identical poses, independently observe full laps, measure sign-response accuracy and false responses across sessions, and test full-course stop/left/right behaviour. Encoder estimates are not external pose truth. Record failures and recovery, save final models/configuration, then finish the report and demo. Existing logs establish individual tests only. Fresh Webots smoke tests were unavailable during packaging; see [validation](VALIDATION.md).
