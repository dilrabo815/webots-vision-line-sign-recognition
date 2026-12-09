"""CSV measurements and JSON summaries; no steering or classifier decisions."""
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path


def file_hash(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


class CourseLogger:
    FIELDS = [
        'frame', 'simulation_time_s', 'state_before', 'state_after', 'leg_before', 'leg_after',
        'interval_state', 'x_m', 'y_m', 'z_m', 'interval_s', 'distance_xy_m', 'speed_xy_m_s',
        'line_found', 'error_normalized', 'error_px', 'tracking_sample',
        'left_command_rad_s', 'right_command_rad_s', 'classifier_ran', 'inference_ms',
        'proposal_count', 'best_stop_score', 'best_left_score', 'best_right_score',
        'best_background_score', 'stop_request_suppressed',
    ]

    def __init__(self, folder, start_time, position, metadata, expected_turns, expect_stops):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime('course_%Y%m%dT%H%M%S_%fZ')
        self.csv_path = folder / f'{stamp}_frames.csv'
        self.detections_path = folder / f'{stamp}_detections.csv'
        self.summary_path = folder / f'{stamp}_summary.json'
        self.csv_file = self.csv_path.open('w', newline='', encoding='utf-8')
        self.writer = csv.DictWriter(self.csv_file, fieldnames=self.FIELDS)
        self.writer.writeheader()
        self.detections_file = self.detections_path.open('w', newline='', encoding='utf-8')
        self.detection_writer = csv.writer(self.detections_file)
        self.detection_writer.writerow(['frame', 'simulation_time_s', 'leg', 'label', 'confidence',
                                        'qualifies_at_90', 'x1', 'y1', 'x2', 'y2'])
        self.start_time = self.previous_time = float(start_time)
        self.previous_position = self.valid_position(position)
        self.previous_state = 'idle'
        self.metadata = metadata
        self.expected = [(leg + 1, turn) for leg, turn in enumerate(expected_turns)]
        if expect_stops:
            self.expected += [(leg, 'stop') for leg in range(1, len(expected_turns) + 2)]
        self.frame = 0
        self.errors = []
        self.follow_frames = self.missing_follow_frames = 0
        self.valid_speed_seconds = self.total_distance = 0.
        self.moving_seconds = self.moving_distance = self.max_speed = 0.
        self.invalid_position_frames = 0
        self.state_seconds = {}
        self.last_position = self.previous_position
        self.last_report = None
        print(f'Performance frames: {self.csv_path}', flush=True)
        print(f'CNN detections: {self.detections_path}', flush=True)
        print(f'Performance summary: {self.summary_path}', flush=True)

    @staticmethod
    def valid_position(position):
        if position is None or len(position) != 3:
            return None
        values = [float(v) for v in position]
        return values if all(math.isfinite(v) for v in values) else None

    def sample(self, *, now, position, state_before, state_after, leg_before, leg_after,
               error, width, commands, predictions=None, inference_ms=None, suppressed=False):
        position = self.valid_position(position)
        interval = float(now) - self.previous_time
        if interval <= 0:
            raise ValueError('Simulation time must increase between performance samples.')
        distance = speed = None
        interval_state = self.previous_state
        self.state_seconds[interval_state] = self.state_seconds.get(interval_state, 0.) + interval
        if position is not None and self.previous_position is not None:
            distance = math.hypot(position[0] - self.previous_position[0],
                                  position[1] - self.previous_position[1])
            speed = distance / interval
            self.total_distance += distance
            self.valid_speed_seconds += interval
            self.max_speed = max(self.max_speed, speed)
            if speed > .001:
                self.moving_distance += distance
                self.moving_seconds += interval
        if position is None:
            self.invalid_position_frames += 1
        error_px = None if error is None else float(error) * width / 2
        following = state_before == state_after == 'follow'
        if state_before == 'follow':
            self.follow_frames += 1
            self.missing_follow_frames += error is None
        tracking = following and error_px is not None and any(abs(c) > 0 for c in commands)
        if tracking:
            self.errors.append(error_px)
        scores = {}
        for label, score, box in predictions or []:
            scores[label] = max(float(score), scores.get(label, 0.))
            self.detection_writer.writerow([self.frame, now, leg_before, label, float(score),
                                             label != 'background' and score >= .90, *box])
        row = dict(frame=self.frame, simulation_time_s=now, state_before=state_before,
                   state_after=state_after, leg_before=leg_before, leg_after=leg_after,
                   interval_state=interval_state, x_m=position[0] if position else None,
                   y_m=position[1] if position else None, z_m=position[2] if position else None,
                   interval_s=interval, distance_xy_m=distance, speed_xy_m_s=speed,
                   line_found=error is not None, error_normalized=error, error_px=error_px,
                   tracking_sample=tracking, left_command_rad_s=commands[0], right_command_rad_s=commands[1],
                   classifier_ran=predictions is not None, inference_ms=inference_ms,
                   proposal_count=len(predictions) if predictions is not None else None,
                   stop_request_suppressed=suppressed)
        row.update({f'best_{label}_score': scores.get(label) for label in ['stop', 'left', 'right', 'background']})
        self.writer.writerow(row)
        # Preserve frame evidence even if Webots terminates the controller abruptly.
        self.csv_file.flush()
        self.detections_file.flush()
        self.frame += 1
        self.previous_time, self.previous_position = float(now), position
        self.previous_state, self.last_position = state_after, position

    def finish(self, *, now, endpoint, events, stop_counts, timed_frames, median_inference_ms,
               fault_reason=None):
        if self.last_report is not None:
            return self.last_report
        self.csv_file.close()
        self.detections_file.close()
        errors = self.errors
        confirmations = [e for e in events if 'sign_action' in e]
        rows, duplicates, matched_ids = [], [], set()
        for leg, label in self.expected:
            matches = [(i, e) for i, e in enumerate(confirmations)
                       if e['leg'] == leg and e['sign_action'] == label]
            completions = [e for e in events if e.get('completed_action') == label and e.get('leg') == leg]
            matched_ids.update(i for i, e in matches)
            duplicates.extend(e for i, e in matches[1:])
            first = matches[0][1] if matches else None
            completion = completions[0] if completions else None
            rows.append(dict(leg=leg, expected=label, confirmation_count=len(matches),
                             confirmed_at_s=first['time'] if first else None,
                             confidence=first.get('confidence') if first else None,
                             completed_at_s=completion['time'] if completion else None,
                             hold_duration_s=completion.get('hold_duration_s') if completion else None,
                             result='correct' if len(matches) == 1 and completion else
                                    'duplicate' if len(matches) > 1 else 'missed_or_incomplete'))
        unexpected = [e for i, e in enumerate(confirmations) if i not in matched_ids]
        correct = sum(row['result'] == 'correct' for row in rows)
        duration = max(0., float(now) - self.start_time)
        report = dict(
            endpoint=endpoint, fault_reason=fault_reason, events=events, stops_per_leg=stop_counts,
            position=self.last_position, timed_frames=timed_frames, median_inference_ms=median_inference_ms,
            metadata=self.metadata, duration_s=duration, frames=self.frame,
            files=dict(frames_csv=str(self.csv_path), detections_csv=str(self.detections_path)),
            tracking=dict(samples=len(errors), follow_frames=self.follow_frames,
                          line_missing_follow_frames=self.missing_follow_frames,
                          mae_px=sum(abs(e) for e in errors)/len(errors) if errors else None,
                          rmse_px=math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
                          max_abs_error_px=max(map(abs, errors)) if errors else None,
                          note='Camera centroid error in pixels, not metres. Only moving FOLLOW frames; transitions, align, turns and holds excluded.'),
            speed=dict(distance_xy_m=self.total_distance, measured_duration_s=self.valid_speed_seconds,
                       measurement_coverage=self.valid_speed_seconds/duration if duration else None,
                       overall_mean_m_s=self.total_distance/self.valid_speed_seconds if self.valid_speed_seconds else None,
                       moving_mean_m_s=self.moving_distance/self.moving_seconds if self.moving_seconds else None,
                       moving_duration_s=self.moving_seconds, max_m_s=self.max_speed,
                       invalid_position_frames=self.invalid_position_frames,
                       moving_threshold_m_s=.001, state_duration_s=self.state_seconds,
                       note='Measured planar XY displacement / simulation time; overall mean includes holds. Moving mean uses intervals above 0.001 m/s.'),
            sign_responses=dict(expected_count=len(rows), correct_completed=correct,
                                completion_rate=correct/len(rows) if rows else None,
                                missed_or_incomplete=sum(r['result'] == 'missed_or_incomplete' for r in rows),
                                duplicate_confirmations=len(duplicates), unexpected_confirmations=unexpected,
                                responses=rows,
                                note='Course action check against configured turns and one stop per leg, not image-classification accuracy or board-position ground truth. Suppressed repeat requests are not accepted actions.'),
        )
        self.summary_path.write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
        self.last_report = report
        print(f'Performance saved: {self.summary_path}', flush=True)
        print(f'Tracking MAE/RMSE (px): {report["tracking"]["mae_px"]}, {report["tracking"]["rmse_px"]}', flush=True)
        print(f'Measured overall/moving speed (m/s): {report["speed"]["overall_mean_m_s"]}, {report["speed"]["moving_mean_m_s"]}', flush=True)
        print(f'Completed expected sign responses: {correct}/{len(rows)}; duplicates: {len(duplicates)}; unexpected: {len(unexpected)}', flush=True)
        return report
