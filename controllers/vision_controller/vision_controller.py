"""Camera line follower with separate baseline/PD recordings.

Run through Webots, not Terminal. Focus an OpenCV window for keys:
B: select P baseline; T: select working PD; S: start 180-second recording;
X: test a three-second sign stop, then resume.
SPACE: stop and save; Q: save and quit; C: optional dataset capture toggle.
Reset the simulation to the same saved starting pose before each comparison.
No lap detector is included: note lap completion yourself.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

from controller import Robot
import cv2
import numpy as np

try:
    from collect_signs import SignCollector
except ModuleNotFoundError as exc:
    if exc.name != "collect_signs":
        raise
    SignCollector = None

RUN_DURATION = 180.0             # simulation seconds
BASE_SPEED = 1.5                 # wheel rad/s
WHEEL_RADIUS = 0.02              # standard R2025a e-puck model, metres
PRESETS = {
    "baseline": {"kp": 1.0, "ki": 0.0, "kd": 0.0},
    "working_pd": {"kp": 2.0, "ki": 0.0, "kd": 0.10},
}


class Recording:
    def __init__(self, folder, preset, gains, start_time, dt):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        self.path = folder / f"{preset}_{stamp}.csv"
        self.file = self.path.open("w", newline="")
        self.writer = csv.writer(self.file)
        self.writer.writerow([
            "simulation_time_s", "elapsed_s", "preset", "kp", "ki", "kd",
            "line_found", "error_px", "error_normalised",
            "left_command_rad_s", "right_command_rad_s",
            "estimated_forward_speed_m_s", "state",
        ])
        self.preset = preset
        self.gains = dict(gains)
        self.start_time = start_time
        self.dt = dt
        self.errors = []
        self.speeds = []
        self.samples = 0
        self.missing = 0
        self.stop_samples = 0
        self.stop_requests = 0
        self.closed = False
        print(f"\nRECORDING: {preset} | {gains}", flush=True)
        print(f"CSV: {self.path}", flush=True)

    def add(self, now, error, width, left, right, state="FOLLOW_LINE"):
        error_px = None if error is None else error * width / 2
        speed = WHEEL_RADIUS * (left + right) / 2
        self.writer.writerow([
            now, now - self.start_time, self.preset,
            self.gains["kp"], self.gains["ki"], self.gains["kd"],
            int(error is not None),
            "" if error_px is None else error_px,
            "" if error is None else error,
            left, right, speed, state,
        ])
        self.samples += 1
        self.speeds.append(speed)
        if error_px is None:
            self.missing += 1
        elif state == "FOLLOW_LINE":
            self.errors.append(error_px)
        if state == "STOP_HOLD":
            self.stop_samples += 1
        if self.samples % 30 == 0:
            self.file.flush()

    def finish(self, now, reason):
        if self.closed:
            return
        self.closed = True
        self.file.close()
        summary = {
            "preset": self.preset,
            "gains": self.gains,
            "base_speed_rad_s": BASE_SPEED,
            "planned_duration_s": RUN_DURATION,
            "elapsed_s": max(0.0, now - self.start_time),
            "sampling_interval_s": self.dt,
            "stop_reason": reason,
            "reached_time_limit": reason == "time_limit",
            "lap_completed": None,
            "lap_note": "Observe manually; no lap detector is implemented.",
            "samples": self.samples,
            "line_missing_samples": self.missing,
            "accepted_test_stop_requests": self.stop_requests,
            "stop_hold_samples": self.stop_samples,
            "stop_hold_time_s": self.stop_samples * self.dt,
            "csv_file": self.path.name,
            "speed_note": "Estimated from commands over the whole recording, including sign stops; not measured displacement.",
            "error_note": "Image centroid error; metrics use FOLLOW_LINE, line-found samples only.",
        }
        if self.errors:
            errors = np.asarray(self.errors)
            summary.update({
                "mean_error_px": float(np.mean(errors)),
                "mean_absolute_error_px": float(np.mean(np.abs(errors))),
                "error_variance_px2": float(np.var(errors)),
                "error_rmse_px": float(np.sqrt(np.mean(errors ** 2))),
            })
        if self.speeds:
            summary["mean_estimated_forward_speed_m_s"] = float(
                np.mean(self.speeds)
            )
        result_path = self.path.with_suffix(".json")
        result_path.write_text(json.dumps(summary, indent=2) + "\n")
        print("\n--- PID RUN RESULTS ---", flush=True)
        print(json.dumps(summary, indent=2), flush=True)
        print(f"Summary saved: {result_path}\n", flush=True)


class StopBehavior:
    """Stop action only. No sign recognition or turning is implemented here.

    Future CNN integration should call request_stop(now) on a confirmed
    new stop-sign encounter. Keyboard X currently supplies that event.
    """
    def __init__(self):
        self.reset()

    def reset(self):
        self.state = "FOLLOW_LINE"
        self.stop_until = 0.0
        self.rearm_at = 0.0

    def request_stop(self, now):
        if self.state != "FOLLOW_LINE" or now < self.rearm_at:
            return False
        self.state = "STOP_HOLD"
        self.stop_until = now + 3.0
        print(f"STOP_HOLD at {now:.3f}s; resume at {self.stop_until:.3f}s", flush=True)
        return True

    def update(self, now):
        if self.state == "STOP_HOLD" and now >= self.stop_until:
            self.state = "FOLLOW_LINE"
            self.rearm_at = now + 2.0
            print(f"FOLLOW_LINE resumed at {now:.3f}s", flush=True)
            return True
        return False


robot = Robot()
timestep = int(robot.getBasicTimeStep())
dt = timestep / 1000.0
left_motor = robot.getDevice("left wheel motor")
right_motor = robot.getDevice("right wheel motor")
for motor in (left_motor, right_motor):
    motor.setPosition(float("inf"))
    motor.setVelocity(0.0)

max_speed = min(left_motor.getMaxVelocity(), right_motor.getMaxVelocity())
camera = robot.getDevice("camera")
camera.enable(timestep)
width, height = camera.getWidth(), camera.getHeight()
roi_top, roi_bottom = int(height * 0.32), int(height * 0.55)
log_folder = Path(__file__).resolve().parent / "logs"
log_folder.mkdir(exist_ok=True)
collector = SignCollector() if SignCollector is not None else None

behavior = StopBehavior()
selected = "working_pd"
recording = None
integral = 0.0
previous_error = None
step = 0

cv2.namedWindow("Line detection", cv2.WINDOW_NORMAL)
cv2.resizeWindow("Line detection", 640, 480)
cv2.namedWindow("Black line mask", cv2.WINDOW_NORMAL)
print("\nB = baseline | T = working PD | S = start 180-second recording")
print("X = three-second test stop | SPACE = stop/save | Q = save/quit | C = dataset")
print("Focus an OpenCV window; keep dataset capture OFF for PID comparisons.")
print("Reset the simulation before each run. Selected: WORKING PD", flush=True)
if collector is None:
    print("collect_signs.py not found: PID recording still works.", flush=True)

try:
    while robot.step(timestep) != -1:
        now = robot.getTime()
        image = camera.getImage()
        if image is None:
            left_motor.setVelocity(0.0)
            right_motor.setVelocity(0.0)
            if recording is not None:
                recording.finish(now, "camera_unavailable")
                recording = None
            continue

        bgra = np.frombuffer(image, dtype=np.uint8).reshape(height, width, 4)
        frame = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
        raw_frame = frame.copy()
        hsv = cv2.cvtColor(frame[roi_top:roi_bottom], cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (0, 0, 0), (179, 255, 80))
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        valid = [c for c in contours if cv2.contourArea(c) >= 20]
        error = None
        if valid:
            moments = cv2.moments(max(valid, key=cv2.contourArea))
            if moments["m00"] > 0:
                cx = moments["m10"] / moments["m00"]
                cy = moments["m01"] / moments["m00"] + roi_top
                error = (cx - width / 2) / (width / 2)
                cv2.circle(frame, (round(cx), round(cy)), 5, (0, 0, 255), -1)

        key = cv2.waitKey(1) & 0xFF
        if collector is not None:
            collector.update(raw_frame, key, now)

        if key == ord("q"):
            if recording is not None:
                recording.finish(now, "user_quit")
                recording = None
            break

        if key in (ord("b"), ord("t")):
            if recording is None:
                selected = "baseline" if key == ord("b") else "working_pd"
                print(f"Selected: {selected} | {PRESETS[selected]}", flush=True)
            else:
                print("Stop before changing presets.", flush=True)

        if key == ord(" ") and recording is not None:
            recording.finish(now, "user_stop")
            recording = None

        if key == ord("s") and recording is None:
            if error is None:
                print("Cannot start: line not detected.", flush=True)
            else:
                recording = Recording(log_folder, selected, PRESETS[selected], now, dt)
                integral, previous_error = 0.0, None
                behavior.reset()

        if recording is not None and now - recording.start_time >= RUN_DURATION:
            recording.finish(now, "time_limit")
            recording = None

        if recording is not None:
            if behavior.update(now):
                integral, previous_error = 0.0, None
            if key == ord("x") and error is not None:
                if behavior.request_stop(now):
                    recording.stop_requests += 1
                else:
                    print("Stop request ignored during hold/cooldown.", flush=True)
        else:
            behavior.reset()

        left_speed = right_speed = 0.0
        if recording is not None:
            if error is None:
                recording.add(now, None, width, 0.0, 0.0)
                recording.finish(now, "line_lost")
                recording = None
            elif behavior.state == "STOP_HOLD":
                integral, previous_error = 0.0, None
                recording.add(now, error, width, 0.0, 0.0, behavior.state)
            else:
                gains = recording.gains
                integral = float(np.clip(integral + error * dt, -1.0, 1.0))
                derivative = 0.0 if previous_error is None else (error - previous_error) / dt
                correction = gains["kp"] * error + gains["ki"] * integral + gains["kd"] * derivative
                left_speed = float(np.clip(BASE_SPEED + correction, -max_speed, max_speed))
                right_speed = float(np.clip(BASE_SPEED - correction, -max_speed, max_speed))
                previous_error = error
                recording.add(now, error, width, left_speed, right_speed)
        else:
            integral, previous_error = 0.0, None

        left_motor.setVelocity(left_speed)
        right_motor.setVelocity(right_speed)
        cv2.rectangle(frame, (0, roi_top), (width - 1, roi_bottom - 1), (0, 255, 255), 1)
        cv2.line(frame, (width // 2, 0), (width // 2, height - 1), (0, 255, 0), 1)
        mode = behavior.state if recording is not None else "STOPPED"
        err_text = "LOST" if error is None else f"{error:+.3f}"
        cv2.putText(frame, f"{selected} | {mode}", (5, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (0, 0, 255), 1)
        cv2.putText(frame, f"error={err_text} L={left_speed:.2f} R={right_speed:.2f}", (5, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (0, 0, 255), 1)
        cv2.imshow("Line detection", frame)
        cv2.imshow("Black line mask", mask)
        step += 1
        if recording is not None and step % 30 == 0:
            print(f"{selected} | {now-recording.start_time:.1f}s | error={err_text} | L={left_speed:.2f} R={right_speed:.2f}", flush=True)
finally:
    left_motor.setVelocity(0.0)
    right_motor.setVelocity(0.0)
    if recording is not None:
        recording.finish(robot.getTime(), "controller_ended")
    cv2.destroyAllWindows()
