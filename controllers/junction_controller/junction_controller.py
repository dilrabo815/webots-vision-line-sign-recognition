"""Encoder-guided T-junction test, not CNN deployment.

World: approach x=-0.8..0, y=0; crossbar x=0, y=-0.6..0.6.
Start e-puck at (-0.6, 0, 0), rotation (0, 0, 1, 0).
Select L/R then S. Reset simulation between tests. SPACE stops; Q quits.
Junction location is calibrated from the starting pose, not detected visually.
Camera PD is used on approach and exit; wheel encoders align and turn.
"""

import csv
import json
import math
from datetime import datetime
from pathlib import Path

from controller import Robot
import cv2
import numpy as np

WHEEL_RADIUS = 0.020
AXLE_LENGTH = 0.052
JUNCTION_DISTANCE = 0.600
ALIGN_DISTANCE = 0.420
EXIT_DISTANCE = 0.250
FORWARD_SPEED = 1.5
MAX_TURN_SPEED = 1.2
KP, KD = 2.0, 0.10
TIMEOUT = 60.0


def encoder_distance(current, reference):
    return WHEEL_RADIUS * (
        current[0] - reference[0] + current[1] - reference[1]
    ) / 2


def encoder_yaw(current, reference):
    return WHEEL_RADIUS * (
        (current[1] - reference[1]) - (current[0] - reference[0])
    ) / AXLE_LENGTH


robot = Robot()
timestep = int(robot.getBasicTimeStep())
dt = timestep / 1000
left = robot.getDevice("left wheel motor")
right = robot.getDevice("right wheel motor")
for motor in (left, right):
    motor.setPosition(float("inf"))
    motor.setVelocity(0)
max_speed = min(left.getMaxVelocity(), right.getMaxVelocity())
enc_left = robot.getDevice("left wheel sensor")
enc_right = robot.getDevice("right wheel sensor")
enc_left.enable(timestep)
enc_right.enable(timestep)
camera = robot.getDevice("camera")
camera.enable(timestep)
width, height = camera.getWidth(), camera.getHeight()
top, bottom = int(height * 0.32), int(height * 0.55)

folder = Path(__file__).resolve().parent / "logs"
folder.mkdir(exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
csv_path = folder / f"junction_{stamp}.csv"
stream = csv_path.open("w", newline="")
writer = csv.writer(stream)
writer.writerow([
    "time_s", "state", "selected_turn", "approach_distance_m",
    "turn_angle_deg", "exit_distance_m", "line_found", "error_normalised",
    "left_command_rad_s", "right_command_rad_s",
])

state = "IDLE"
choice = "left"
start_reference = turn_reference = exit_reference = None
previous_error = None
started_at = None
events = []
turn_angle = 0.0
approach_distance = exit_distance = 0.0


def transition(new_state, now):
    global state, previous_error
    state = new_state
    previous_error = None
    events.append({"time_s": now, "state": state})
    print(f"{now:.3f}s -> {state}", flush=True)


def pd_speeds(error):
    global previous_error
    derivative = 0.0 if previous_error is None else (error - previous_error) / dt
    previous_error = error
    correction = KP * error + KD * derivative
    return (
        float(np.clip(FORWARD_SPEED + correction, -max_speed, max_speed)),
        float(np.clip(FORWARD_SPEED - correction, -max_speed, max_speed)),
    )


cv2.namedWindow("Junction test", cv2.WINDOW_NORMAL)
cv2.resizeWindow("Junction test", 640, 480)
cv2.namedWindow("Junction mask", cv2.WINDOW_NORMAL)
print("L = select LEFT | R = select RIGHT | S = start")
print("SPACE = emergency stop | Q = save and quit")
print("Reset to (-0.6, 0, 0), yaw 0 before EVERY trial.")
print("This test uses the known 0.6 m approach distance, not sign recognition.")
print("Log:", csv_path, flush=True)

try:
    while robot.step(timestep) != -1:
        now = robot.getTime()
        enc = (enc_left.getValue(), enc_right.getValue())
        if not all(math.isfinite(v) for v in enc):
            left.setVelocity(0)
            right.setVelocity(0)
            continue

        image = camera.getImage()
        if image is None:
            left.setVelocity(0)
            right.setVelocity(0)
            if state not in ("IDLE", "DONE", "FAULT"):
                transition("FAULT", now)
            continue

        bgra = np.frombuffer(image, dtype=np.uint8).reshape(height, width, 4)
        frame = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
        hsv = cv2.cvtColor(frame[top:bottom], cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (0, 0, 0), (179, 255, 80))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        valid = [c for c in contours if cv2.contourArea(c) >= 20]
        error = None
        if valid:
            m = cv2.moments(max(valid, key=cv2.contourArea))
            if m["m00"]:
                cx, cy = m["m10"] / m["m00"], m["m01"] / m["m00"] + top
                error = (cx - width / 2) / (width / 2)
                cv2.circle(frame, (round(cx), round(cy)), 4, (0, 0, 255), -1)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            if state not in ("IDLE", "DONE", "FAULT"):
                transition("ABORTED", now)
            break
        if state == "IDLE" and key in (ord("l"), ord("r")):
            choice = "left" if key == ord("l") else "right"
            print("Selected:", choice, flush=True)
        if key == ord("s") and state == "IDLE":
            if error is None:
                print("Cannot start: line not detected.", flush=True)
            else:
                start_reference = enc
                started_at = now
                transition("APPROACH", now)
        if key == ord(" ") and state not in ("IDLE", "DONE", "FAULT", "ABORTED"):
            transition("ABORTED", now)

        vl = vr = 0.0
        if started_at is not None and state in ("APPROACH", "ALIGN", "TURN", "EXIT"):
            if now - started_at >= TIMEOUT:
                transition("FAULT", now)
                print("Test timeout. Reset before retrying.", flush=True)

        if state == "APPROACH":
            approach_distance = encoder_distance(enc, start_reference)
            if approach_distance >= ALIGN_DISTANCE:
                transition("ALIGN", now)
            elif error is None:
                transition("FAULT", now)
                print("Line lost on approach.", flush=True)
            else:
                vl, vr = pd_speeds(error)

        if state == "ALIGN":
            approach_distance = encoder_distance(enc, start_reference)
            remaining = JUNCTION_DISTANCE - approach_distance
            if remaining <= 0.001:
                turn_reference = enc
                transition("TURN", now)
            else:
                # Slow near the calibrated junction centre.
                vl = vr = min(FORWARD_SPEED, max(0.25, remaining * 80))

        if state == "TURN":
            turn_angle = encoder_yaw(enc, turn_reference)
            direction = 1 if choice == "left" else -1
            remaining = math.pi / 2 - direction * turn_angle
            if remaining <= math.radians(0.8):
                exit_reference = enc
                transition("EXIT", now)
                print(f"Encoder turn: {math.degrees(turn_angle):.2f} degrees", flush=True)
            else:
                speed = min(MAX_TURN_SPEED, max(0.20, remaining * 2.0))
                vl, vr = -direction * speed, direction * speed

        if state == "EXIT":
            exit_distance = encoder_distance(enc, exit_reference)
            if exit_distance >= EXIT_DISTANCE:
                transition("DONE", now)
                print("Test finished. Check that the robot is on the selected branch.", flush=True)
            elif exit_distance < 0.035:
                # Clear the intersection before resuming camera steering.
                vl = vr = FORWARD_SPEED
            elif error is None:
                transition("FAULT", now)
                print("Could not reacquire the exit line. Reset before retrying.", flush=True)
            else:
                vl, vr = pd_speeds(error)

        if state in ("IDLE", "DONE", "FAULT", "ABORTED"):
            vl = vr = 0.0
        left.setVelocity(vl)
        right.setVelocity(vr)
        writer.writerow([
            now, state, choice, approach_distance, math.degrees(turn_angle),
            exit_distance, int(error is not None),
            "" if error is None else error, vl, vr,
        ])
        if len(events) and int(now / dt) % 30 == 0:
            stream.flush()

        cv2.rectangle(frame, (0, top), (width - 1, bottom - 1), (0, 255, 255), 1)
        cv2.line(frame, (width // 2, 0), (width // 2, height - 1), (0, 255, 0), 1)
        cv2.putText(frame, f"{state} | selected: {choice}", (5, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (0, 0, 255), 1)
        cv2.putText(frame, f"travel={approach_distance:.3f}m turn={math.degrees(turn_angle):.1f}deg", (5, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (0, 0, 255), 1)
        cv2.imshow("Junction test", frame)
        cv2.imshow("Junction mask", mask)
finally:
    left.setVelocity(0)
    right.setVelocity(0)
    stream.close()
    summary = {
        "selected_turn": choice, "final_state": state,
        "encoder_turn_deg": math.degrees(turn_angle),
        "approach_distance_m": approach_distance,
        "exit_distance_m": exit_distance,
        "events": events,
        "note": "Calibrated T-junction manoeuvre test. No CNN or visual junction detector. Encoder estimates assume no slip; verify branch visually.",
    }
    csv_path.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n")
    cv2.destroyAllWindows()
    print("Saved:", csv_path, flush=True)
    print(json.dumps(summary, indent=2), flush=True)
