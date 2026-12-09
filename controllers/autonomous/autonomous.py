"""Webots entry point for the two-junction camera course."""
import argparse
import math
import os
import json
import sys
from time import perf_counter
from pathlib import Path

import numpy as np
from PIL import Image
from controller import Supervisor
from sign_model import SignClassifier
from course_logging import CourseLogger, file_hash

STEP_SPEED = 1.5
RADIUS, AXLE = .020, .052


def line_error(image):
    roi = np.asarray(image)[int(image.height*.32):int(image.height*.55)]
    # Follow the contiguous dark run nearest the image centre on each scanline.
    centres = []
    for row in (roi.max(axis=2) <= 80)[::4]:
        boundaries = np.flatnonzero(np.diff(np.r_[False, row, False]))
        runs = [(l+r-1)/2 for l,r in boundaries.reshape(-1,2) if 3 <= r-l < image.width*.6]
        if runs:
            centres.append(min(runs, key=lambda x: abs(x-image.width/2)))
    if not centres:
        return None
    return float(np.median(centres)/(image.width/2)-1)


def drive():
    parser = argparse.ArgumentParser()
    parser.add_argument("--junction-spacing", type=float, default=.55,
                        help="Distance in metres between the two junction centres")
    parser.add_argument("--stop-on-each-leg", action="store_true",
                        help="Accept one confirmed stop per leg and require it for a successful run")
    parser.add_argument("--log-dir", type=Path, default=Path(__file__).resolve().parent / "logs",
                        help="Directory for automatic per-run CSV and JSON performance logs")
    parser.add_argument("--expected-turns", nargs=2, choices=("left", "right"), default=("left", "right"),
                        help="Ground-truth turn labels for response reporting only; does not steer")
    args = parser.parse_args()
    spacing = args.junction_spacing
    if not math.isfinite(spacing) or spacing <= .18:
        parser.error("junction spacing must exceed the 0.18 m alignment distance")
    legs = (.60, spacing)
    robot = Supervisor()
    dt = int(robot.getBasicTimeStep())
    wheels = [robot.getDevice(f"{side} wheel motor") for side in ("left","right")]
    enc = [robot.getDevice(f"{side} wheel sensor") for side in ("left","right")]
    camera = robot.getDevice("camera")
    camera.enable(dt)
    for wheel, sensor in zip(wheels, enc):
        wheel.setPosition(float("inf"))
        wheel.setVelocity(0)
        sensor.enable(dt)
    classifier = SignClassifier()
    state, turn = "follow", None
    leg = 0
    streaks = {}
    best_arrow_scores = {}
    longest_arrow_streak = 0
    blocked = {}
    events, timings = [], []
    hold_until = cooldown_until = 0
    origin = previous_error = None
    turn_origin = None
    stop_counts = [0] * (len(legs) + 1)
    fault_reason = None
    controller_dir = Path(__file__).resolve().parent
    world_path = getattr(robot, "getWorldPath", lambda: None)()
    metadata = dict(
        model_sha256=file_hash(controller_dir / "model/sign_cnn.keras"),
        settings_sha256=file_hash(controller_dir / "model/settings.json"),
        controller_sha256=file_hash(Path(__file__)),
        logger_sha256=file_hash(controller_dir / "course_logging.py"),
        world_path=world_path, world_sha256=file_hash(world_path) if world_path else None,
        timestep_s=dt/1000, camera_width=camera.getWidth(), camera_height=camera.getHeight(),
        expected_turns=list(args.expected_turns), one_stop_per_leg=args.stop_on_each_leg,
        junction_spacing_m=spacing,
    )
    performance = CourseLogger(args.log_dir, robot.getTime(), robot.getSelf().getPosition(),
                               metadata, args.expected_turns, args.stop_on_each_leg)
    try:
        while robot.step(dt) != -1:
            now = robot.getTime()
            pos = np.array([sensor.getValue() for sensor in enc])
            raw = camera.getImage()
            if raw is None or not np.isfinite(pos).all() or now > 100:
                fault_reason = "camera_unavailable" if raw is None else "invalid_encoders" if not np.isfinite(pos).all() else "timeout"
                performance.sample(now=now, position=robot.getSelf().getPosition(),
                                   state_before=state, state_after="fault", leg_before=leg+1, leg_after=leg+1,
                                   error=None, width=camera.getWidth(), commands=(0., 0.))
                state = "fault"
            if state in ("fault", "done"):
                break
            if origin is None:
                origin = pos.copy()
            distance = RADIUS * (pos-origin).mean()
            image = Image.frombytes("RGB", (camera.getWidth(), camera.getHeight()), bytes(raw), "raw", "BGRX")
            error = line_error(image)
            old_state = state
            leg_before = leg+1
            predictions = None
            inference_ms = None
            stop_suppressed = False
            left = right = 0.
            if state == "follow" or (state == "align" and turn is None):
                start = perf_counter()
                predictions = classifier.classify(image)
                for label, score, _ in predictions:
                    if label in ("left", "right"):
                        best_arrow_scores[label] = max(score, best_arrow_scores.get(label, 0))
                detections = [d for d in predictions if d[0] != "background" and d[1] >= .90]
                timings.append((perf_counter()-start)*1000)
                inference_ms = timings[-1]
                seen = {d[0] for d in detections}
                blocked = {label: (0 if label in seen else misses+1) for label, misses in blocked.items()
                           if label in seen or misses+1 < 10}
                # A stop and an arrow can both stay visible over the same three frames.
                streaks = {label: streaks.get(label, 0)+1 for label in seen if label not in blocked}
                longest_arrow_streak = max(longest_arrow_streak, streaks.get("left", 0), streaks.get("right", 0))
                arrows = [label for label in ("left", "right") if label in streaks]
                if leg < len(legs) and turn is None and len(arrows) == 1 and streaks[arrows[0]] >= 3:
                    turn = arrows[0]
                    blocked[turn] = 0
                    events.append(dict(time=now, selected_turn=turn, junction=leg+1,
                                       sign_action=turn, leg=leg+1,
                                       confidence=max(d[1] for d in detections if d[0] == turn)))
                    print(f"{now:.3f} confirmed {turn} for junction {leg+1}", flush=True)
                # This calibrated course has one stop board per leg. Confidence
                # gaps can rearm the same board, so latch its action for this leg.
                stop_allowed = not args.stop_on_each_leg or stop_counts[leg] == 0
                stop_suppressed = not stop_allowed and streaks.get("stop", 0) >= 3
                if (state == "follow" and stop_allowed
                        and streaks.get("stop", 0) >= 3 and now >= cooldown_until):
                    blocked["stop"] = 0
                    print(f"{now:.3f} confirmed stop on leg {leg+1}", flush=True)
                    stop_counts[leg] += 1
                    events.append(dict(time=now, sign_action="stop", leg=leg+1,
                                       confidence=max(d[1] for d in detections if d[0] == "stop")))
                    hold_until, state = now+3, "hold"
            if old_state == "follow":
                if state == "follow":
                    if leg < len(legs) and distance >= legs[leg]-.18:
                        state = "align"
                    elif leg == len(legs) and distance >= .25:
                        stops_complete = all(n == 1 for n in stop_counts) if args.stop_on_each_leg else any(stop_counts)
                        state = "done" if stops_complete else "fault"
                        if not stops_complete:
                            fault_reason = "stop_count_requirement_failed"
                    elif error is None:
                        state = "fault"
                        fault_reason = "line_lost"
                    else:
                        delta = 0 if previous_error is None else (error-previous_error)/(dt/1000)
                        correction = 2*error+.1*delta
                        left,right = np.clip([STEP_SPEED+correction,STEP_SPEED-correction], -6, 6)
                        previous_error = error
            elif state == "hold":
                if now >= hold_until:
                    events.append(dict(time=now, completed_action="stop", leg=leg+1,
                                       hold_duration_s=now-(hold_until-3)))
                    cooldown_until, state = now+2, "follow"
            elif state == "align":
                remaining = legs[leg]-distance
                if remaining <= .001:
                    state = "turn" if turn else "fault"
                    if turn is None:
                        fault_reason = "no_confirmed_arrow"
                        print(f"Junction {leg+1}: no confirmed arrow. Best arrow predictions: "
                              f"{best_arrow_scores or 'none'}. Longest eligible streak: "
                              f"{longest_arrow_streak} frames.", flush=True)
                    turn_origin = pos.copy()
                else:
                    left = right = min(STEP_SPEED, max(.25, remaining*80))
            elif state == "turn":
                direction = 1 if turn == "left" else -1
                yaw = RADIUS * np.diff(pos-turn_origin)[0]/AXLE
                remaining = math.pi/2-direction*yaw
                if remaining <= math.radians(.8):
                    events.append(dict(time=now, completed_action=turn, leg=leg+1,
                                       encoder_yaw_degrees=float(math.degrees(yaw))))
                    leg += 1
                    best_arrow_scores.clear()
                    longest_arrow_streak = 0
                    origin, turn, state = pos.copy(), None, "clear"
                else:
                    speed = min(1.2, max(.2, remaining*2))
                    left,right = -direction*speed,direction*speed
            elif state == "clear":
                if distance >= .035:
                    state = "follow"
                else:
                    left = right = STEP_SPEED
            if old_state != state:
                previous_error = None
                if (old_state, state) != ("follow", "align"):
                    streaks.clear()
                events.append(dict(time=now, state=state, position=robot.getSelf().getPosition()))
                print(f"{now:.3f} {old_state} -> {state}", flush=True)
            for wheel, command in zip(wheels, (left,right)):
                wheel.setVelocity(float(command))
            performance.sample(now=now, position=robot.getSelf().getPosition(), state_before=old_state,
                               state_after=state, leg_before=leg_before, leg_after=leg+1,
                               error=error, width=camera.getWidth(), commands=(left, right),
                               predictions=predictions, inference_ms=inference_ms, suppressed=stop_suppressed)
            if state in ("done", "fault"):
                break
    finally:
        for wheel in wheels:
            wheel.setVelocity(0)
        if sys.exc_info()[0] is not None:
            state = "fault"
            fault_reason = f"controller_exception: {sys.exc_info()[1]}"
        elif state not in ("done", "fault"):
            state = "interrupted"
        print(f"Course endpoint: {state}, junctions={leg}, stops_per_leg={stop_counts}, position={robot.getSelf().getPosition()}", flush=True)
        report = performance.finish(
            now=robot.getTime(), endpoint=state if state in ("done", "fault") else "interrupted",
            events=events, stop_counts=stop_counts, timed_frames=len(timings),
            median_inference_ms=float(np.median(timings)) if timings else None, fault_reason=fault_reason)
        if os.environ.get("WEBOTS_COURSE_REPORT"):
            Path(os.environ["WEBOTS_COURSE_REPORT"]).write_text(json.dumps(report, indent=2), encoding="utf-8")
    robot.step(dt)
    if os.environ.get("WEBOTS_COURSE_BATCH") == "1":
        robot.simulationQuit(0 if state == "done" else 1)


if __name__ == "__main__":
    drive()
