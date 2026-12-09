"""Webots entry point for the two-junction camera course."""
import argparse
import math
import os
import json
from time import perf_counter
from pathlib import Path

import numpy as np
from PIL import Image
from controller import Supervisor
from sign_model import SignClassifier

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
                        help="Require one confirmed stop per leg for a successful run")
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
    while robot.step(dt) != -1:
        now = robot.getTime()
        pos = np.array([sensor.getValue() for sensor in enc])
        raw = camera.getImage()
        if raw is None or not np.isfinite(pos).all() or now > 100:
            state = "fault"
        if state in ("fault", "done"):
            break
        if origin is None:
            origin = pos.copy()
        distance = RADIUS * (pos-origin).mean()
        image = Image.frombytes("RGB", (camera.getWidth(), camera.getHeight()), bytes(raw), "raw", "BGRX")
        error = line_error(image)
        old_state = state
        left = right = 0.
        if state == "follow" or (state == "align" and turn is None):
            start = perf_counter()
            predictions = classifier.classify(image)
            for label, score, _ in predictions:
                if label in ("left", "right"):
                    best_arrow_scores[label] = max(score, best_arrow_scores.get(label, 0))
            detections = [d for d in predictions if d[0] != "background" and d[1] >= .90]
            timings.append((perf_counter()-start)*1000)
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
                events.append(dict(time=now, selected_turn=turn, junction=leg+1))
                print(f"{now:.3f} confirmed {turn} for junction {leg+1}", flush=True)
            if state == "follow" and streaks.get("stop", 0) >= 3 and now >= cooldown_until:
                blocked["stop"] = 0
                print(f"{now:.3f} confirmed stop on leg {leg+1}", flush=True)
                stop_counts[leg] += 1
                hold_until, state = now+3, "hold"
        if old_state == "follow":
            if state == "follow":
                if leg < len(legs) and distance >= legs[leg]-.18:
                    state = "align"
                elif leg == len(legs) and distance >= .25:
                    stops_complete = all(n == 1 for n in stop_counts) if args.stop_on_each_leg else any(stop_counts)
                    state = "done" if stops_complete else "fault"
                elif error is None:
                    state = "fault"
                else:
                    delta = 0 if previous_error is None else (error-previous_error)/(dt/1000)
                    correction = 2*error+.1*delta
                    left,right = np.clip([STEP_SPEED+correction,STEP_SPEED-correction], -6, 6)
                    previous_error = error
        elif state == "hold":
            if now >= hold_until:
                cooldown_until, state = now+2, "follow"
        elif state == "align":
            remaining = legs[leg]-distance
            if remaining <= .001:
                state = "turn" if turn else "fault"
                if turn is None:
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
    for wheel in wheels:
        wheel.setVelocity(0)
    print(f"Course endpoint: {state}, junctions={leg}, stops_per_leg={stop_counts}, position={robot.getSelf().getPosition()}", flush=True)
    if os.environ.get("WEBOTS_COURSE_REPORT"):
        report = dict(endpoint=state, events=events, stops_per_leg=stop_counts, position=robot.getSelf().getPosition(),
                      timed_frames=len(timings), median_inference_ms=float(np.median(timings)) if timings else None)
        Path(os.environ["WEBOTS_COURSE_REPORT"]).write_text(json.dumps(report, indent=2))
    robot.step(dt)
    if os.environ.get("WEBOTS_COURSE_BATCH") == "1":
        robot.simulationQuit(0 if state == "done" else 1)


if __name__ == "__main__":
    drive()
