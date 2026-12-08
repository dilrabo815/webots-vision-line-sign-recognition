from pathlib import Path
from datetime import datetime
import cv2
import numpy as np


class SignCollector:
    def __init__(self):
        session = datetime.now().strftime("%Y%m%d_%H%M%S")

        self.root = (
            Path(__file__).resolve().parent
            / "sign_dataset"
            / session
        )

        self.labels = ("stop", "left", "right", "background")
        self.counts = {label: 0 for label in self.labels}

        for label in self.labels:
            (self.root / label).mkdir(parents=True, exist_ok=True)

        self.enabled = False
        self.last_save = -1.0
        self.rng = np.random.default_rng(42)

        print("\nC = toggle dataset collection")
        print("Dataset folder:", self.root, flush=True)

    def save(self, label, crop):
        if crop.size == 0:
            return

        number = self.counts[label]
        path = self.root / label / f"{number:05d}.png"

        if cv2.imwrite(str(path), crop):
            self.counts[label] += 1

    def update(self, frame, key, simulation_time):
        if key == ord("c"):
            self.enabled = not self.enabled
            print(
                "Collection:",
                "ON" if self.enabled else "OFF",
                flush=True
            )

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        masks = {
            "stop": (
                cv2.inRange(hsv, (0, 110, 70), (10, 255, 255))
                | cv2.inRange(
                    hsv, (170, 110, 70), (179, 255, 255)
                )
            ),
            "left": cv2.inRange(
                hsv, (95, 110, 70), (135, 255, 255)
            ),
            "right": cv2.inRange(
                hsv, (35, 110, 70), (90, 255, 255)
            )
        }

        height, width = frame.shape[:2]
        preview = frame.copy()
        proposals = []

        kernel = np.ones((3, 3), dtype=np.uint8)

        for label, mask in masks.items():
            # Join coloured regions around white text/arrows.
            mask = cv2.morphologyEx(
                mask, cv2.MORPH_CLOSE, kernel
            )

            contours, _ = cv2.findContours(
                mask,
                cv2.RETR_EXTERNAL,
                cv2.CHAIN_APPROX_SIMPLE
            )

            for contour in contours:
                x, y, w, h = cv2.boundingRect(contour)

                if cv2.contourArea(contour) < 60:
                    continue

                if w < 10 or h < 10:
                    continue

                if not 0.35 < w / h < 3.0:
                    continue

                # Skip boards clipped by the image boundary.
                if (
                    x <= 1 or y <= 1
                    or x + w >= width - 1
                    or y + h >= height - 1
                ):
                    continue

                # Include a little surrounding context.
                pad = max(2, int(0.08 * max(w, h)))
                x1 = max(0, x - pad)
                y1 = max(0, y - pad)
                x2 = min(width, x + w + pad)
                y2 = min(height, y + h + pad)

                proposals.append((label, x1, y1, x2, y2))

                cv2.rectangle(
                    preview, (x1, y1), (x2, y2),
                    (0, 255, 255), 1
                )
                cv2.putText(
                    preview, label, (x1, max(12, y1 - 3)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4, (0, 255, 255), 1
                )

        if self.enabled and simulation_time - self.last_save >= 0.5:
            self.last_save = simulation_time

            # Save at most one crop per sign class per interval.
            for label in self.labels[:3]:
                candidates = [
                    p for p in proposals if p[0] == label
                ]

                if candidates:
                    best = max(
                        candidates,
                        key=lambda p: (p[3] - p[1]) * (p[4] - p[2])
                    )

                    _, x1, y1, x2, y2 = best
                    self.save(label, frame[y1:y2, x1:x2])

            # Background crops without strongly coloured regions.
            colour_union = (
                masks["stop"] | masks["left"] | masks["right"]
            )

            for _ in range(20):
                w, h = 64, 48

                if width < w or height < h:
                    break

                x = int(self.rng.integers(0, width - w + 1))
                y = int(self.rng.integers(0, height - h + 1))

                region = colour_union[y:y+h, x:x+w]

                if np.count_nonzero(region) == 0:
                    # Avoid accumulating far more backgrounds.
                    largest_class = max(
                        self.counts[label]
                        for label in self.labels[:3]
                    )

                    if self.counts["background"] < largest_class:
                        self.save(
                            "background",
                            frame[y:y+h, x:x+w]
                        )
                    break

        status = "COLLECTING" if self.enabled else "COLLECTION OFF"

        cv2.putText(
            preview, status, (5, height - 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45, (0, 255, 255), 1
        )

        totals = " ".join(
            f"{label}:{self.counts[label]}"
            for label in self.labels
        )

        cv2.putText(
            preview, totals, (5, height - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35, (0, 255, 255), 1
        )

        cv2.imshow("Dataset collection", preview)