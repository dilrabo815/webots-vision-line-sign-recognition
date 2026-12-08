from controller import Robot
import cv2
import numpy as np
import csv
from pathlib import Path
from datetime import datetime
from collect_signs import SignCollector

robot = Robot()
timestep = int(robot.getBasicTimeStep())
dt = timestep / 1000.0

left_motor = robot.getDevice("left wheel motor")
right_motor = robot.getDevice("right wheel motor")

for motor in (left_motor, right_motor):
    motor.setPosition(float("inf"))
    motor.setVelocity(0.0)

camera = robot.getDevice("camera")
camera.enable(timestep)

width = camera.getWidth()
height = camera.getHeight()

# Image strip above the robot body visible in your camera.
ROI_TOP = int(height * 0.32)
ROI_BOTTOM = int(height * 0.55)

# Initial trial values; we will tune these later.
BASE_SPEED = 1.5
KP = 2.0
KI = 0.0
KD = 0.10

MAX_SPEED = min(
    left_motor.getMaxVelocity(),
    right_motor.getMaxVelocity()
)

moving = False
run_until = 0.0
integral = 0.0
previous_error = None
step = 0
collector = SignCollector()
# Save a separate CSV for each controller run.
log_folder = Path(__file__).resolve().parent / "logs"
log_folder.mkdir(exist_ok=True)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
log_path = log_folder / (
    f"pid_Kp{KP}_Ki{KI}_Kd{KD}_{stamp}.csv"
)

log_file = log_path.open("w", newline="")
writer = csv.writer(log_file)

writer.writerow([
    "time_s",
    "driving",
    "line_found",
    "error_px",
    "error_normalised",
    "left_rad_s",
    "right_rad_s",
    "estimated_forward_speed_m_s"
])

driving_errors_px = []
driving_speeds = []

print("Saving measurements to:", log_path, flush=True)

cv2.namedWindow("Line detection", cv2.WINDOW_NORMAL)
cv2.resizeWindow("Line detection", 640, 480)
cv2.namedWindow("Black line mask", cv2.WINDOW_NORMAL)

print("S = start a 5-second driving test")
print("SPACE = stop immediately")
print("Q = end controller")
print("Click the OpenCV image window before using these keys.",
      flush=True)

try:
    while robot.step(timestep) != -1:
        image = camera.getImage()
        if image is None:
            continue

        bgra = np.frombuffer(image, dtype=np.uint8)
        bgra = bgra.reshape(height, width, 4)
        frame = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
        raw_frame = frame.copy()

        # Detect the line using the original, unannotated image.
        roi = frame[ROI_TOP:ROI_BOTTOM, :]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        mask = cv2.inRange(
            hsv,
            np.array([0, 0, 0], dtype=np.uint8),
            np.array([179, 255, 80], dtype=np.uint8)
        )

        contours, _ = cv2.findContours(
            mask,
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE
        )

        valid = [
            contour for contour in contours
            if cv2.contourArea(contour) >= 20
        ]

        error = None
        cx = None

        if valid:
            contour = max(valid, key=cv2.contourArea)
            moments = cv2.moments(contour)

            if moments["m00"] > 0:
                cx = moments["m10"] / moments["m00"]
                cy = (
                    moments["m01"] / moments["m00"]
                    + ROI_TOP
                )

                # Normalised error: right is positive.
                error = (cx - width / 2) / (width / 2)

                cv2.circle(
                    frame,
                    (round(cx), round(cy)),
                    5,
                    (0, 0, 255),
                    -1
                )

        key = cv2.waitKey(1) & 0xFF
        collector.update(raw_frame, key, robot.getTime())

        if key == ord("q"):
            break

        if key == ord("s"):
            moving = True
            run_until = robot.getTime() + 180.0
            integral = 0.0
            previous_error = None

        if key == ord(" "):
            moving = False

        if robot.getTime() >= run_until:
            moving = False

        left_speed = 0.0
        right_speed = 0.0

        if moving and error is not None:
            integral = float(np.clip(
                integral + error * dt, -1.0, 1.0
            ))

            derivative = (
                0.0 if previous_error is None
                else (error - previous_error) / dt
            )

            correction = (
                KP * error
                + KI * integral
                + KD * derivative
            )

            left_speed = float(np.clip(
                BASE_SPEED + correction,
                -MAX_SPEED,
                MAX_SPEED
            ))

            right_speed = float(np.clip(
                BASE_SPEED - correction,
                -MAX_SPEED,
                MAX_SPEED
            ))

            previous_error = error
        else:
            integral = 0.0
            previous_error = None

        # Missing line: stop instead of driving blindly.
        if error is None:
            moving = False

        left_motor.setVelocity(left_speed)
        right_motor.setVelocity(right_speed)
        error_px = (
            None if error is None
            else error * width / 2
        )

        # Estimated speed from commanded wheel velocities.
        # Standard e-puck model wheel radius: 0.02 m.
        estimated_speed = (
            0.02 * (left_speed + right_speed) / 2
        )

        writer.writerow([
            round(robot.getTime(), 4),
            int(moving),
            int(error is not None),
            "" if error_px is None else error_px,
            "" if error is None else error,
            left_speed,
            right_speed,
            estimated_speed
        ])

        if moving and error_px is not None:
            driving_errors_px.append(error_px)
            driving_speeds.append(estimated_speed)

        if step % 30 == 0:
            log_file.flush()        

        cv2.rectangle(
            frame,
            (0, ROI_TOP),
            (width - 1, ROI_BOTTOM - 1),
            (0, 255, 255),
            1
        )

        cv2.line(
            frame,
            (width // 2, 0),
            (width // 2, height - 1),
            (0, 255, 0),
            1
        )

        if error is None:
            status = "LINE LOST - STOPPED"
        else:
            mode = "DRIVING" if moving else "STOPPED"
            status = f"{mode} | error={error:+.3f}"

        cv2.putText(
            frame, status, (5, 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42, (0, 0, 255), 1
        )

        cv2.imshow("Line detection", frame)
        cv2.imshow("Black line mask", mask)

        step += 1
        if step % 30 == 0:
            error_text = (
                "LOST" if error is None else f"{error:+.3f}"
            )
            print(
                f"Error={error_text} | "
                f"L={left_speed:.2f} R={right_speed:.2f}",
                flush=True
            )

finally:
    left_motor.setVelocity(0.0)
    right_motor.setVelocity(0.0)

    log_file.close()
    cv2.destroyAllWindows()

    if driving_errors_px:
        errors = np.array(driving_errors_px)

        print("\n--- PID RUN RESULTS ---")
        print(f"Driving samples: {len(errors)}")
        print(
            f"Mean absolute error: "
            f"{np.mean(np.abs(errors)):.3f} px"
        )
        print(
            f"Error variance: "
            f"{np.var(errors):.4f} px^2"
        )
        print(
            f"Error RMSE: "
            f"{np.sqrt(np.mean(errors ** 2)):.3f} px"
        )
        print(
            f"Mean estimated driving speed: "
            f"{np.mean(driving_speeds):.4f} m/s"
        )

    print("CSV saved:", log_path, flush=True)