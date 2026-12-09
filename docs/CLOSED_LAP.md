# Eight-junction closed-lap test

Open [closed_lap_course.wbt](../worlds/closed_lap_course.wbt) in Webots R2025a, reset/reload to the saved pose, and press **Play**. The existing `directional_brightness` model is loaded from `controllers/autonomous/model/`; no model copying or retraining is required. Keep the complete project directory intact.

We completed this course in Webots in 448.064 simulated seconds, with 16/16 expected actions and a return-position error of 0.65 mm. The [measured summary](../controllers/closed_lap/logs/course_20261209T173448_751660Z_summary.json) records the lap checks, and the [demo video](https://youtu.be/z2UlKEjSDVQ) accompanies the project.

## Layout

![Closed route with stop and arrow boards](closed_lap_layout.svg)

- 11.8 m of continuous closed line with a deep inward section.
- Eight junctions, each with two short dead-end branches as alternative directions.
- Eight stop boards and eight directional boards, using the existing textures and emissive materials.
- Turn order: **left, left, left, right, right, left, left, left**.
- Straight lengths vary from 0.8 to 2.4 m. The grey start/finish marker leaves the black centre line continuous.
- Boards are textured only on the approach face, with grey backs to reduce recognition of signs meant for other legs. This uses a new board mesh and must be checked in the actual camera view.

The start is `[-0.5, -1.2, 0]`, facing east. The robot visits these eight corners in order and then continues east back to its start:

| Corner | X (m) | Y (m) | Turn |
| --- | ---: | ---: | --- |
| 1 | 1.3 | -1.2 | Left |
| 2 | 1.3 | 1.2 | Left |
| 3 | 0.4 | 1.2 | Left |
| 4 | 0.4 | 0.3 | Right |
| 5 | -0.4 | 0.3 | Right |
| 6 | -0.4 | 1.2 | Left |
| 7 | -1.3 | 1.2 | Left |
| 8 | -1.3 | -1.2 | Left |

## What success means

The separate [closed-lap controller](../controllers/closed_lap/closed_lap.py) uses the shared CNN, image steering, and performance logger. CNN detections still choose every turn at ≥90% confidence for three consecutive frames. Configured expected labels grade actions and never substitute for predictions. Each corner approach allows one stop; the final return stretch has no additional stop board.

After all eight turns, the finish check requires:

- The completed turn order matches all eight expected arrow actions.
- Exactly eight completed stops, one on each corner approach.
- The robot returns within **0.06 m** of its original position and **8°** of its original heading.
- Measured XY travel is at least 90% of the nominal 11.8 m, preventing a short return from being counted as a lap.

The controller has a 650 simulated-second timeout. At the existing slow wheel speed, expect several simulated minutes rather than the five-sign course's roughly 78 seconds. Faster Webots execution can reduce wall-clock time if your machine keeps up with camera inference.

Expected console ending:

```text
Closed-lap endpoint: done, turns=8/8, stops_per_leg=[1, 1, 1, 1, 1, 1, 1, 1, 0]
Lap verification: {"completed": true, ...}
```

The ninth entry is the final return stretch, which deliberately has no stop. The summary should report **16/16 completed expected responses**. A `done` message by itself is insufficient if visual inspection shows a response to the wrong board; verify intended encounters as with the smaller course.

## Logs and verification

Each attempt writes frames, crop detections, and a summary under `controllers/closed_lap/logs/`. The summary includes a `lap` section with closure residuals and checks, plus hashes of the model, source, world, and route configuration. Save failed runs as well as successful ones. No change is made to the existing five-sign world/controller or its reference logs.

After a successful run, validate that evidence explicitly:

```sh
python scripts/validate.py --course-summary controllers/closed_lap/logs/course_<timestamp>_summary.json
```

The normal validation command still checks the earlier measured five-sign reference while separately checking the new world's geometry. It does not claim that the new lap has run.

## Calibrated junction distances

[closed_lap_route.json](../worlds/closed_lap_route.json) contains geometry and expected labels. The controller uses leg distances for junction timing. Supervisor position and orientation only verify the start/finish; they do not steer. This remains a known-course system rather than arbitrary visual junction discovery.

To alter geometry, edit the route JSON and rebuild both world and map:

```sh
python scripts/build_closed_lap_world.py
python scripts/validate.py
python -m unittest discover -s scripts -p "test_*.py"
```

Geometry and fake-device tests supplement our measured Webots lap. They do not reproduce rendering, sign confidence, wheel slip, or actual line visibility. We report one measured lap; further trials would be needed to assess repeatability.
