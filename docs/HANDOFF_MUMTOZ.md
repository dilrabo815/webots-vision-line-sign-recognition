# Handoff to Mumtoz

The camera line follower and separate encoder junction trials are implemented; CNN training and autonomous sign responses are not integrated.

## Dataset and review

Original images: `controllers/vision_controller/sign_dataset/`. A normal repository clone includes all 77 PNGs directly: stop 31, left 15, right 0, background 31. Session `20261208_175755` is the only populated session; three later sessions are empty. Read [dataset review](DATASET_REVIEW.md) and inspect the contact sheets before training. Preserve the images and original labels. Collect right signs, additional independent sessions, varied distances/views/lighting, and hard negatives. Inspect small/oblique stop crops and dark/side-view left crops. Colours currently assist labels and crop proposals; no trained classifier exists.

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
