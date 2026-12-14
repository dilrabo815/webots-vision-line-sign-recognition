# Vision-Based Line Following and Sign Recognition

**Authors: Dilrabo and Mumtoz**

**Platform: e-puck robot in Webots R2025a**

We developed a camera-based line-following system that recognises stop, left-arrow, and right-arrow signs with a convolutional neural network. Our robot follows the track with PD control, stops for three seconds when it detects a stop sign, and uses arrow predictions to choose turns at calibrated junctions.

We tested the system on a five-sign route and an 11.8 m closed course with eight junctions and 16 signs. It completed both courses with every expected action and returned to the closed course's starting position and heading.

**[Watch our demo video](https://youtu.be/z2UlKEjSDVQ)**

## Run the project

Install Webots R2025a and configure its Python interpreter with the project dependencies:

```sh
python -m pip install -r requirements.txt
```

Open [closed_lap_course.wbt](worlds/closed_lap_course.wbt), reset/reload to the saved starting pose, and press **Play**. The controller loads the trained model automatically and records performance throughout the run.

The closed course includes eight junctions, eight stop boards, and eight arrow boards. Short dead-end branches provide alternative directions at each junction. The turn sequence is **left, left, left, right, right, left, left, left**. At the configured speed, the recorded lap took approximately seven and a half simulated minutes; the timeout is 650 seconds.

Successful completion produces:

```text
Closed-lap endpoint: done, turns=8/8, stops_per_leg=[1, 1, 1, 1, 1, 1, 1, 1, 0]
```

The final zero represents the return stretch, which has no stop board. The JSON summary also records `lap.completed: true` and 16 completed expected responses.

For the shorter demonstration, open [five_sign_course.wbt](worlds/five_sign_course.wbt). Its expected result is `done`, two completed junctions, and `stops_per_leg=[1, 1, 1]`.

Webots supplies the Python `controller` module. Run the robot controllers through Webots. External PROTO references require an internet connection or Webots' asset cache. Data collection uses separate OpenCV windows and requires GUI-enabled OpenCV.

## Measured results

We recorded position, tracking error, speed, camera predictions, and accepted actions during both courses on 9 December 2026.

| Measurement | Closed lap | Five-sign route |
| --- | ---: | ---: |
| Completion | Successful | Successful |
| Junctions completed | 8 | 2 |
| Expected actions completed | 16/16 | 5/5 |
| Missed or incomplete actions | 0 | 0 |
| Accepted duplicate / unexpected actions | 0 / 0 | 0 / 0 |
| Simulation duration | 448.064 s | 78.432 s |
| Measured planar distance | 11.7951 m | 1.8492 m |
| Overall mean speed | 0.02632 m/s | 0.02358 m/s |
| Mean moving speed | 0.02944 m/s | 0.02911 m/s |
| Tracking MAE | 0.6499 pixels | 1.1270 pixels |
| Tracking RMSE | 4.0343 pixels | 5.3400 pixels |
| Maximum absolute tracking error | 57.5 pixels | 57 pixels |
| Missing-line frames during following | 0 | 0 |
| Tracking samples | 10,501 | 1,480 |
| Total frames | 14,002 | 2,451 |
| Each stop duration | 3.008 s | 3.008 s |
| Median classifier processing time | 10.78 ms | 13.71 ms |

The closed lap finished **0.65 mm** from its starting position with a heading difference of **0.0065°**. All 16 accepted actions met the confidence rule of at least 90% for three consecutive camera frames. We store model, controller, route, and world hashes with the measurements to identify the tested configuration.

We calculate tracking error as the camera line-centre offset in pixels. MAE and RMSE include moving line-following samples and exclude alignment, turns, stops, and state-transition frames. Larger errors occur when line following resumes after turns. These image measurements are not physical distances from the track centre.

Speed comes from supervisor XY displacement divided by simulation time. Overall speed includes stops and in-place turns; moving speed includes intervals above 0.001 m/s. Position-measurement coverage was 100% in both runs. Action counts describe completed course responses, rather than per-frame recognition accuracy.

The recorded evidence is available here:

| Course | Summary | Frame measurements | Sign detections |
| --- | --- | --- | --- |
| Closed lap | [JSON](controllers/closed_lap/logs/course_20261209T173448_751660Z_summary.json) | [CSV](controllers/closed_lap/logs/course_20261209T173448_751660Z_frames.csv) | [CSV](controllers/closed_lap/logs/course_20261209T173448_751660Z_detections.csv) |
| Five-sign route | [JSON](controllers/autonomous/logs/course_20261209T170631_509929Z_summary.json) | [CSV](controllers/autonomous/logs/course_20261209T170631_509929Z_frames.csv) | [CSV](controllers/autonomous/logs/course_20261209T170631_509929Z_detections.csv) |

## How the system works

The camera proposes fully visible saturated regions. The CNN classifies each crop as `stop`, `left`, `right`, or `background`. We convert crops to RGB, resize them to 24×24 pixels with Pillow bilinear interpolation, and divide pixel values by 255.

The controllers maintain separate confirmation streaks for each action. Three consecutive predictions at confidence ≥0.90 can confirm a sign. A stop holds the robot for three simulated seconds, followed by a two-second cooldown. Each course approach accepts one stop, preventing confidence gaps from triggering repeated stops for the same board. Suppressed repeat requests remain visible in the logs.

PD control steers from the camera's line-centre error. Wheel encoders measure approach distance, rotation, and clearance at junctions. The CNN supplies the turn direction; the expected turn labels only grade the results. Supervisor position and orientation measure performance and verify lap completion without steering the robot.

The closed-lap finish check requires the complete turn sequence, one stop on each of the eight approaches, at least 90% of the nominal travel distance, and a return within 0.06 m and 8° of the start. Missing arrows, line loss during following, invalid sensor input, timeout, or failed finish checks produce a fault.

## CNN training and evaluation

Our [training notebook](scripts/cnn_signs_experiments.ipynb) includes image inspection, brightness analysis, duplicate removal, session-based splits, model comparisons, learning curves, feature maps, and export evaluation. It runs in Jupyter or Google Colab and downloads its input images from fixed GitHub revision `12d220cdbabe4b6bd5689b5ce7ce0d37f9a940f5`.

We collected 414 images: 92 stop, 66 left, 87 right, and 169 background. We excluded two ambiguous right-arrow crops and 25 duplicate copies, leaving 387 images. Entire recording sessions stay together in each split.

| Split | Stop | Left | Right | Background | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training | 31 | 28 | 32 | 50 | 141 |
| Validation | 30 | 23 | 22 | 43 | 118 |
| Test | 31 | 15 | 31 | 51 | 128 |

We compared seven training conditions using the same small CNN architecture and equal-sized augmented training sets:

- Original images with repeated copies as the baseline.
- Dim-image augmentation.
- Bright-image augmentation.
- Mixed brightness augmentation.
- Directional augmentation with mirrored arrows and swapped left/right labels.
- Directional augmentation combined with brightness variation.
- Directional and brightness augmentation with additional blue-board shade variation.

We selected **`directional_brightness`** after checking both brightness robustness and mirrored-arrow predictions on validation data. The brightness-only winner failed the direction-pair diagnostic. The selected model passed every validation pair at ≥90% confidence and correctly classified **128/128 test images**, all at ≥90% confidence at original brightness.

Across the tested brightness factors, all test labels remained correct. At factor 0.4, macro recall at ≥90% confidence fell to 92.74%. We also verified that saving and reloading preserved model outputs, then tested the exported model in both Webots courses.

The deployment files are [sign_cnn.keras](controllers/autonomous/model/sign_cnn.keras) and [settings.json](controllers/autonomous/model/settings.json). The model SHA-256 is `a92f86f6ad21f17091a49f90210787533f07908ca017573c26e3ae163d813574`.

The [evaluation directory](results/cnn_directional_brightness/README.md) contains test predictions, split membership, image audits, and comparison results. Its provenance note explains the manual directional selection and the export metadata recorded before the Webots tests. We preserve those original evaluation files alongside the later course logs.

## Course layout and repository structure

![Closed course layout](docs/closed_lap_layout.svg)

| Location | Contents |
| --- | --- |
| `worlds/closed_lap_course.wbt` | Eight-junction closed course |
| `worlds/closed_lap_route.json` | Route geometry and evaluation criteria |
| `worlds/five_sign_course.wbt` | Shorter course with three stops and two turns |
| `controllers/closed_lap/` | Closed-lap controller and performance logs |
| `controllers/autonomous/` | Five-sign controller, shared classifier/logger, and deployed model |
| `controllers/vision_controller/` | Original P/PD controller, image collector, and dataset |
| `controllers/junction_controller/` | Separate keyboard-selected junction trials |
| `scripts/` | Training notebook, analysis, world generation, validation, and tests |
| `results/` | Model evaluation, earlier analysis, image audits, and plots |
| `docs/` | Course instructions, validation details, and earlier experiment records |

The [closed-lap guide](docs/CLOSED_LAP.md) describes the layout and finish checks. The route JSON supplies calibrated leg distances. To regenerate the world and diagram after editing that geometry, run `python scripts/build_closed_lap_world.py`.

## Reproduce the checks

Validate the recorded closed lap:

```sh
python scripts/validate.py --course-summary controllers/closed_lap/logs/course_20261209T173448_751660Z_summary.json
```

Validate the five-sign reference and run the automated tests:

```sh
python scripts/validate.py
python -m unittest discover -s scripts -p "test_*.py"
```

Validation checks current files, dataset splits, saved prediction arithmetic, course measurements, three-frame confirmations, and artifact hashes. It requires Pillow but does not rerun TensorFlow inference or Webots. The controller tests use simulated devices and require NumPy and Pillow. Details are in [VALIDATION.md](docs/VALIDATION.md).

The original P/PD and keyboard-junction experiments are documented in [TEST_RESULTS.md](docs/TEST_RESULTS.md). We reduced P/PD tracking MAE from 11.5173 to 5.7867 pixels over matched 180-second runs. Those experiments used a different course and command-estimated speed, so we report them separately from the measured autonomous-course results. Their plots can be regenerated with `python scripts/analyze.py` after installing [requirements-analysis.txt](requirements-analysis.txt).

## Collect additional images

Open [vision_loop_world.wbt](worlds/vision_loop_world.wbt), press Play, and focus an OpenCV window. Lowercase `c` toggles image capture, `t` selects working PD, `s` starts movement, Space stops/saves movement, and `q` quits. Captures save to `controllers/vision_controller/sign_dataset/<session>/{stop,left,right,background}/`.

The collector labels red boards as stop, blue as left, and green as right. It saves at most one crop per class every 0.5 simulated seconds. We inspect crop quality and labels, split by recording session, and exclude duplicate overlap. Arrow mirroring must swap the corresponding labels. Capture images are sampled too slowly to establish the controller's consecutive-frame rule; the course detection logs provide that evidence.

The saved loop contains the capture-session pose and adjusted sign placement. Original P/PD comparisons require identical starting poses and setup between runs; their results and measurement methods are described in [TEST_RESULTS.md](docs/TEST_RESULTS.md).

### Right-sign visibility and brightness fix

We moved the right board into the camera view and added its existing texture as an emissive map to make it detectable during collection. We varied its position and angle in later sessions. The saved world defines the current geometry; the two ambiguous early right-arrow crops remain on disk but are excluded from training and evaluation.

## Scope and limitations

Our system uses known course distances to locate junctions. It recognises signs and chooses turns, but it does not discover arbitrary junction locations. Stops begin after visual confirmation rather than at a specified distance from a board, and the one-stop-per-approach rule assumes the configured course layout.

We report one measured run per course. These results demonstrate completion of both routes, while repeated trials and testing under additional lighting, views, and distractors would be needed to assess broader reliability. The dataset is small, similar simulator views remain across sessions, and the test results have already been inspected.

We have not assigned a licence to the project. Existing notices for Webots assets and other external material remain applicable.

## 14 December update and iPhone control

The current report is [Webots Research Report, 14 December](docs/Webots_Research_Report_2026-12-14.pdf). Earlier evidence and teammate content remain preserved. Presentation slides are excluded from this update at the author's request.

The closed-lap world now matches the route builder's canonical clean start. Source hash validation accepts only LF/CRLF differences in Python files; other artifacts remain byte-exact. The training notebook pins TensorFlow 2.21.0. The working macOS deployment uses Python 3.12.12, TensorFlow 2.22.0 and Keras 3.15.1; [requirements-lock-macos.txt](requirements-lock-macos.txt) records deployment packages separately from training.

Open [mobile_closed_lap.wbt](worlds/mobile_closed_lap.wbt) in Webots using the project's `.venv/bin/python` and normal Play. Import the current fixed app [WebotsTiltFix.aia](webots_mobile_addon/WebotsTiltFix.aia) into MIT App Inventor and use the iPhone Companion, foreground and unlocked. Connect the Mac to the iPhone Personal Hotspot and enter the Mac's current hotspot IPv4 address with HTTP port 8765; `172.20.10.2` is only an example.

Manual/Calibrate saves neutral pitch/roll; pitch drives forward/reverse and roll steers, with direction reversal checkboxes. Manual commands override autonomous motion. STOP latches zero commands. The app sends updates every 250 ms, one request at a time; Python stops stale manual commands after 0.8 real seconds. AUTO ends the interrupted trial and reloads the saved clean world for a new autonomous trial. It does not resume from an arbitrary manual position. The interface exits when the autonomous run reaches done; reload for another phone demo.

See the [mobile setup guide](webots_mobile_addon/START_HERE.md) and [checks and evidence notes](docs/UPDATE_CHECKS.md). The user confirmed working fixed-app controls; this is not an automated device test or a quantified mobile reliability result. Historical 9 December metrics above remain unchanged. Mobile logs include interrupted and incomplete trials, which are not successful laps.
