# Vision-Based Line Following and Sign Recognition

**Team: Dilrabo and Mumtoz. Platform: e-puck, Webots R2025a.**

The e-puck follows a black line and uses a trained camera classifier to stop, resume, turn left, and turn right on a two-junction Webots course. The original loop and keyboard-selected junction trials are also available for comparison.

## Run the autonomous demo

Open [autonomous_course.wbt](worlds/autonomous_course.wbt) in Webots R2025a, reset to the saved pose, and press **Play**. Install the project requirements in Webots' configured Python interpreter. The [controller](controllers/autonomous/autonomous.py) loads Mumtoz's [Keras model](controllers/autonomous/model/sign_cnn.keras) and [exported settings](controllers/autonomous/model/settings.json) once at startup. Each proposed camera crop is converted to RGB, resized to 24 × 24 with bilinear interpolation, and scaled to [0, 1]. The saved class order maps each prediction to a behaviour.

The camera proposes fully visible saturated regions. The CNN classifies each crop. Three consecutive predictions with confidence ≥0.90 can request an action. After a stop the robot holds for three simulated seconds. A ten-frame absence rearms an encountered class, and a two-second cooldown follows the hold. A confirmed arrow selects the next turn. Wheel encoders measure the approach, rotation and clearance before camera steering resumes. The two junction distances (0.60 m and 0.55 m) are calibrated to this world. An unknown turn at the junction or loss of the line during following stops the robot. The supervisor pose is recorded for verification and does not steer the robot.

### Five-sign course

Open [five_sign_course.wbt](worlds/five_sign_course.wbt) from disk and reset to the saved pose. The second stop board sits halfway along the 1 m middle leg, on the opposite side of the line from the right arrow. The deployed CNN completed the route twice in Webots. It stopped, turned left, stopped, turned right and stopped again. Each hold lasted 3.008 simulated seconds. The five-sign world requires exactly one stop per leg to report success. The [verified event log](results/five_sign_verified.json) records the turns, holds and final position.

## CNN dataset and evaluation

### New shared training notebook

Open [CNN experiments in Google Colab](https://colab.research.google.com/github/dilrabo815/webots-vision-line-sign-recognition/blob/main/scripts/cnn_signs_experiments.ipynb) and choose **Runtime → Run all**. The [notebook](scripts/cnn_signs_experiments.ipynb) downloads all input data from the fixed GitHub revision `12d220cdbabe4b6bd5689b5ce7ce0d37f9a940f5`; no uploads, Drive mounts, or machine-specific paths are required. A GPU is optional.

It inspects the images, excludes ambiguous crops and duplicate pixels, splits by recording session, and compares seven equal-size training conditions: baseline, dim, bright, mixed brightness, directional mirroring, direction plus brightness, and direction plus brightness and blue-shade variation. Mirrored arrows swap left/right labels. Validation selects the candidate; the exported and reloaded model receives the final test evaluation. The output ZIP includes model/settings, predictions, evaluation, and data provenance. It does not overwrite the deployed model.

The pinned data has right arrows in every split. Interval-sampled crops cannot establish three consecutive camera-frame confirmations; the notebook marks temporal and complete-course Webots tests as not evaluated. Those runs remain required before accepting the candidate. The historical results below refer to the earlier notebook/checkpoint.

[Mumtoz's training notebook](scripts/cnn_signs_train.ipynb) uses the 288 original handoff images. It excludes two unreadable right-arrow crops and 11 duplicate background copies. The remaining 275 images are split by capture session into 119 training, 79 validation and 77 test crops. All 22 readable right arrows belong to one training session.

The exported Keras model reproduced the notebook's 77/77 correct test predictions in the local Windows Python environment. The notebook also verified identical predicted classes after model reload. Its test set contains 31 stop, 15 left and 31 background crops. Held-out right-arrow accuracy and performance under different board colours or lighting remain unmeasured.

### Earlier Webots run with the original notebook checkpoint

On the saved autonomous course the controller confirmed right at 0.096 s, missed the stop, and took the right branch at the first junction, where the sign calls for left. It entered its fault state at 43.136 simulated seconds. In a saved starting camera frame from this course, the red stop crop scored highest as background (0.52) and the blue left-arrow crop scored highest as right (0.97). The first-run evidence points to a recognition problem on the course images. Compare these views with the notebook training crops before changing steering or turn timing.

## Setup and environment

Install Webots R2025a and configure its Python command to an interpreter with `numpy` and GUI-enabled `opencv-python` installed:

```sh
/path/to/configured/python -m pip install -r requirements.txt
```

`from controller import Robot` is supplied by Webots; do not install a similarly named PyPI package. Run the controllers through Webots, not directly from Terminal. A graphical desktop is needed for OpenCV windows and keyboard input. External R2025a PROTO URLs in the worlds require network access or Webots' existing asset cache.

Evidence: all three world headers specify R2025a; the installed app identifies R2025a. Original user-run CSV/JSON recordings are included. Packaging analysis ran using Python 3.9, NumPy 2.0.2, OpenCV 4.13.0, Matplotlib 3.9.4 and Pillow 11.1.0 on macOS. Those are analysis-environment observations, not a claim about the historical simulation interpreter or minimum supported versions. Fresh Webots execution failed in the packaging environment; see [validation](docs/VALIDATION.md).

## Repository structure

```text
worlds/                  Autonomous course, original test worlds and sign textures
controllers/
  autonomous/            Course controller and Mumtoz's exported Keras model/settings
  vision_controller/     Active controller, collect_signs.py, logs/, sign_dataset/
  junction_controller/   Separate junction controller and logs/
backups/vision_controller/ Original older controllers, inactive
scripts/                 Mumtoz's training notebook, metric/plot and dataset audit scripts
results/plots/           Tracking error, metric comparison, junction progression
results/dataset/         Exhaustive labeled contact sheets and integrity audit
results/metrics.json     Recomputed measurements
docs/                    Results, handoff, validation, original-file hash manifest
```

The originals remain in the source Webots project. Only the two relevant controller folders, three relevant worlds and their three textures were copied. All available project-specific Webots GUI settings and world previews are included, including hidden `.wbproj` and `.jpg` files. Unrelated labs, caches and Finder metadata are excluded. Older controllers were relocated to `backups/vision_controller/` without modifying their contents; no source behaviour, gains, geometry, signs, or images were changed. No licence has been added: permission to license team/third-party material has not been established. Preserve upstream notices and obtain permission before redistribution under a new licence.

## Worlds and saved poses

| World | Actual layout | Controller | Saved robot translation (m) | Rotation |
| --- | --- | --- | --- | --- |
| [vision_loop_world.wbt](worlds/vision_loop_world.wbt) | Circular black annulus, radius about 0.6 m, width 0.03 m; three sign boards | `vision_controller` | `0 -0.6 0` | omitted, e-puck default `0 0 1 0` |
| [vision_sign_world.wbt](worlds/vision_sign_world.wbt) | Straight 2 m × 0.025 m line, no sign boards | `vision_controller` | `-0.7 0 0` | omitted, e-puck default `0 0 1 0` |
| [junction_test.wbt](worlds/junction_test.wbt) | Approach x=-0.8..0, y=0; crossbar x=0, y=-0.6..0.6; sign boards also present | `junction_controller` | `-0.6 0 0` | omitted, e-puck default `0 0 1 0` |

`vision_loop_signs.wbt` was not found. The actual loop already includes signs. Each saved world has camera width 320, height 240, field of view 1.2 rad and camera rotation `0 1 0 0.35`. Do not modify the saved starting poses for comparisons. Junction manoeuvres assume the calibrated start, a junction 0.6 m ahead, wheel radius 0.02 m and axle length 0.052 m.

## Run the loop and record P/PD

1. Open `worlds/vision_loop_world.wbt` from this repository in Webots; retain the saved controller assignment and pose.
2. Start simulation, then focus an OpenCV window. The robot remains stopped until a recording starts.
3. Press lowercase `b` for baseline (`Kp=1.0, Ki=0, Kd=0`) or `t` for working PD (`Kp=2.0, Ki=0, Kd=0.1`), then `s` to start. Base wheel speed is 1.5 rad/s.
4. Recording stops after 180 simulated seconds, on line loss, on camera failure, or on a stop/quit command. CSV and JSON are saved beside the controller in `logs/`.
5. Reset simulation to the same saved starting pose before each comparison. Keep dataset capture off. Do not change presets during an active recording. Observe lap completion separately: no lap detector exists.

The controller converts camera BGRA to BGR, thresholds HSV black `(0,0,0)`..`(179,255,80)` in image rows `int(height*0.32)`..`int(height*0.55)` (76..131 at 240 px), retains contours of at least 20 px² and uses the largest contour centroid. Normalised error is `(cx-width/2)/(width/2)`. Integral code exists but both supplied presets use Ki=0. Motors receive clipped `BASE_SPEED ± correction` commands.

### Exact active key mappings

The code uses lowercase ASCII via `cv2.waitKey(1) & 0xFF`; capital letters in window instructions are labels. Focus an OpenCV window, not the Webots 3D view.

| Controller | Key | Action/condition |
| --- | --- | --- |
| vision | `b` / `t` | Select baseline / working PD only when no recording is active |
| vision | `s` | Start recording if idle and a line is detected; resets control/stop state |
| vision | `x` | Request 3 simulated second stop only during active recording with a line; ignored in hold or 2 s cooldown |
| vision | Space | Stop/save active recording; wheels then stop |
| vision | `q` | Save active recording and quit |
| vision | `c` | Toggle colour-assisted dataset capture, independent of recording |
| junction | `l` / `r` | Select left / right only in IDLE; default left |
| junction | `s` | Start only in IDLE with line detected |
| junction | Space | Abort active trial; wheels stop |
| junction | `q` | Save and quit; active trial becomes ABORTED |

## Three-second stop/resume test

Reset the loop, start a recording (`t`, `s`), then press `x` with the line visible. The robot holds zero wheel commands for about three simulated seconds and automatically resumes line following. Requests are suppressed during the hold and for two seconds after resumption. Space stops/saves; `q` saves/quits. This was **manually verified by the user**; the included `working_pd_20261208_184247_069562.csv` additionally records one hold of 94 × 0.032 = 3.008 simulated seconds and subsequent FOLLOW_LINE samples. This is a keyboard behaviour test, not camera/CNN sign recognition.

## Original loop dataset collection

Open the loop with `vision_controller`, run simulation and focus an OpenCV window. `c` toggles capture; `s` starts motion/recording if desired. Capture itself can run while stationary. A session directory is created on every controller startup even if capture stays off. New captures go to `controllers/vision_controller/sign_dataset/YYYYMMDD_HHMMSS/{stop,left,right,background}/`.

The collector uses known synthetic red/blue/green board colours for labels and crop proposals, not a CNN: HSV red → stop, blue → left, green → right. Morphological closing joins coloured regions; contours under 60 px², small/ill-shaped boxes and boundary-clipped proposals are rejected. The largest proposal per sign class is saved at most every 0.5 simulated seconds with surrounding padding. A 64×48 background crop without strongly coloured pixels is sampled, capped relative to the largest sign-class count. Original variable-resolution crops are retained, with no resize/normalisation or train/test split imposed.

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

All **288 PNGs decode successfully**, occupying **453,486 bytes**. Four byte-identical background groups contain 15 files (11 copies beyond one per group), including matches across sessions. See [integrity/dimension/duplicate details](results/dataset/audit.json), [per-image manifest](results/dataset/manifest.json) and [visual review](docs/DATASET_REVIEW.md). All 35 empty class folders retain `.gitkeep` markers. Dataset images are committed directly; a normal clone retrieves every image without Git LFS or a separate download.

All four labels now have captures, but class balance, view/lighting diversity and crop quality remain limited. The two earlier right-labeled images need review. Split by session to prevent adjacent-frame leakage, then audit duplicate/near-duplicate overlap across sessions as well; recurring deterministic scenes and repeated background crops can still leak between session-held-out partitions. No random frame-level split was created. Do not mirror left/right without swapping labels. Save class order and preprocessing with the eventual model.

### Right-sign visibility and brightness fix

The saved `worlds/vision_loop_world.wbt` now places `right_sign` at **`-0.35 0.56 0.035`** (previously `-0.25 0.72 0.045`). Position adjustment made the board fully visible, according to the user's investigation, but the collector initially still produced zero right crops. Screenshot pixels were reported around HSV V=48, below the collector's V≥70 green-mask threshold. That screenshot brightness is diagnostic evidence, **not a direct measurement from the original camera buffer**, and was not independently remeasured during this update.

The saved right-board PBRAppearance now uses `textures/right.png` for both `baseColorMap` and `emissiveColorMap`. **`emissiveIntensity` is omitted in the saved text and inherits R2025a's default of 1**; no explicit line was invented or added. The default was checked against the installed node definition and [upstream R2025a definition](https://raw.githubusercontent.com/cyberbotics/webots/R2025a/resources/nodes/PBRAppearance.wrl). `right.png`, all other textures, `collect_signs.py` and both active controller files match the previous commit byte-for-byte. Thus the arrow artwork and collector HSV thresholds are preserved.

The user confirmed collection worked after the fix. The latest session `20261208_195014` contains stop 31, left 14, right 22 and background 31 (98 images). Across all local sessions there are 24 right-labeled crops: 22 clear arrows in the latest session, plus two questionable earlier crops in `20261208_193913`; the precise material state during each older session is not recorded. This update adds 211 images in total and preserves all prior images. Emissive appearance is a **simulation setup choice**; recognition under other lighting still requires evaluation. No new CNN training, deployment or accuracy result is claimed.

## Junction trials

Open `worlds/junction_test.wbt` and keep `junction_controller`, translation `-0.6 0 0`, yaw 0. Run simulation, focus the Junction OpenCV window, select `r` or `l`, then `s`. Reset simulation between every trial (including after DONE/ABORTED/FAULT); there is no in-controller restart key. Space aborts and `q` saves/quits. Logs are created at controller startup and include IDLE and post-DONE rows.

The controller uses camera PD on approach and on exit after clearing the first 0.035 m. Alignment and turning use wheel encoders and a known junction distance. APPROACH changes to ALIGN at 0.42 m; alignment reaches within 0.001 m of the known 0.6 m centre, turning stops within 0.8° of 90°, then EXIT drives approximately 0.25 m. Timeout is 60 simulated seconds. It neither detects the junction visually nor accepts CNN predictions. The original loop and junction trials use keyboard commands. Open the autonomous course to run the CNN-driven behaviours.

## Results and reproduction

| Run | Kp / Ki / Kd | Simulated duration | Samples | Missing line | MAE (px) | Variance (px²) | RMSE (px) | Estimated mean speed (m/s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline P | 1 / 0 / 0 | 180 s | 5625 | 0 | 11.5173014293 | 0.9074698815 | 11.5566302223 | 0.03 |
| Working PD | 2 / 0 / 0.1 | 180 s | 5625 | 0 | 5.7866906752 | 0.8396513137 | 5.8587917085 | 0.03 |

MAE decreased 49.7565% and population error variance decreased 7.4734%. Both Kp and Kd changed, so the improvement cannot be attributed solely to the derivative term. Speed is estimated from commanded wheel velocities, not measured displacement; tracking errors are image pixels, not metres. Zero line-missing samples alone does not prove lap completion.

A repeat right-turn trial now includes both [CSV](controllers/junction_controller/logs/junction_20261208_193155_753337.csv) and [controller-generated JSON](controllers/junction_controller/logs/junction_20261208_193155_753337.json), with matching DONE results. The earlier 19:01 trial still has no original JSON.

Right and left trials both reached APPROACH → ALIGN → TURN → EXIT → DONE. Encoder turn estimates are -89.262417° and +89.262417°, respectively; approach distance is 0.599112 m and exit distance 0.2505092 m, with zero missing-line samples in approach/exit. These are encoder estimates, not external ground truth.

See [full evidence and raw-log links](docs/TEST_RESULTS.md), [tracking plot](results/plots/tracking_error.png), [MAE/variance plot](results/plots/error_comparison.png), and [junction progression](results/plots/junction_progression.png).

```sh
python -m pip install -r requirements-analysis.txt
python scripts/analyze.py
python scripts/audit_dataset.py
python scripts/validate.py
```

Run these in a suitable Python environment. Analysis uses the exact original filenames under controller `logs/`, retains startup transients, applies no extra trimmed PID analysis, and plots junction samples only through the first DONE. Raw logs remain complete. `results/metrics.json` is derived evidence; the missing original right-turn JSON has not been invented. Earlier `pid_*.csv` files remain as historical exploratory recordings, not substitutes for the designated comparison pair.

## Completed and pending

- [x] Camera capture, HSV black-line ROI/centroid and P/PD control.
- [x] Circular track, sign textures, colour-assisted capture and original recordings.
- [x] Keyboard stop/resume manually verified, with recorded hold evidence.
- [x] Separate keyboard-selected left/right encoder manoeuvres recorded through DONE.
- [x] Exclude ambiguous crops and exact duplicates and split the original captures by session.
- [x] Train and evaluate a four-class CNN and package the preprocessing and model.
- [x] Load Mumtoz's model and exercise the combined controller in Webots.
- [ ] Complete the stop/left/right course with this checkpoint.
- [ ] Validate across additional courses and distractors, independently verify full loop laps, and prepare the final report and presentation.

See the [original Mumtoz handoff](docs/HANDOFF_MUMTOZ.md) for the project state before CNN integration.

## Troubleshooting

- **No camera windows / GUI error:** use a desktop session and GUI-enabled `opencv-python`, not a headless-only build. Verify the camera is enabled and 320×240; controllers stop on missing frames. In the packaging environment Webots could not launch, so GUI operation must be checked on the working machine.
- **Missing cv2/NumPy:** install requirements with Webots' configured Python interpreter, not another Terminal Python. Webots supplies `controller`; its import normally fails outside Webots unless its controller-library path is configured.
- **Missing textures:** open worlds from the intact checkout; keep `worlds/textures/{stop,left,right}.png` with its relative paths. Do not move only a `.wbt` file. Check network/cache for upstream PROTO URLs.
- **Keys do nothing:** focus an OpenCV window, use lowercase keys, and verify the current state. `s` requires a visible line; motors stay stopped until recording starts. `x` works only during an active loop recording. Reset the junction world after a completed or aborted test.
- **Logs/data not written:** ensure the checkout is writable. Do not run from a read-only archive. Quit cleanly to write summaries; the absent right-turn JSON shows why a CSV can survive without a matching summary.
