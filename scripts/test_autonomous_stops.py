"""Exercise the real course state machine with fake devices, without Webots/TF.

These checks cover stop scheduling, not camera recognition or track physics.
Run with: python -m unittest discover -s scripts -p test_autonomous_stops.py
"""
import contextlib
import csv
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np


class Wheel:
    def __init__(self):
        self.velocity = self.position = 0.0

    def setPosition(self, value):
        pass

    def setVelocity(self, value):
        self.velocity = value

    def enable(self, timestep):
        pass

    def getValue(self):
        return self.position


class Camera:
    def enable(self, timestep):
        pass

    def getWidth(self):
        return 320

    def getHeight(self):
        return 240

    def getImage(self):
        return bytes([255]) * (320 * 240 * 4)


class Robot:
    def __init__(self):
        self.wheels = [Wheel(), Wheel()]
        self.time = 0.0
        self.turning = False
        self.completed_turns = 0
        self.x = self.y = self.heading = 0.

    def getDevice(self, name):
        if name == 'camera':
            return Camera()
        return self.wheels[0 if name.startswith('left') else 1]

    def getBasicTimeStep(self):
        return 32

    def step(self, timestep):
        left, right = [wheel.velocity for wheel in self.wheels]
        duration = timestep / 1000
        yaw = .020 * (right-left) / .052 * duration
        distance = .020 * (left+right) / 2 * duration
        self.x += distance * math.cos(self.heading + yaw/2)
        self.y += distance * math.sin(self.heading + yaw/2)
        self.heading += yaw
        turning = left * right < 0
        if self.turning and not turning:
            self.completed_turns += 1
        self.turning = turning
        for wheel in self.wheels:
            wheel.position += wheel.velocity * timestep / 1000
        self.time += timestep / 1000
        return 0 if self.time < 101 else -1

    def getTime(self):
        return self.time

    def getSelf(self):
        return self

    def getPosition(self):
        return [self.x, self.y, 0.]


class StopSchedulingTests(unittest.TestCase):
    def run_course(self, one_per_leg=True, missing_stop_leg=None, fail_camera=False):
        robot = Robot()

        class Classifier:
            def classify(self, image):
                leg = robot.completed_turns
                predictions = []
                if leg < 2:
                    predictions.append(('left' if leg == 0 else 'right', .99, (0, 0, 20, 20)))
                # One board flickers out for >10 frames every two seconds.
                # At .6 seconds it returns below threshold, then recovers.
                if leg != missing_stop_leg and robot.time % 2 >= .4:
                    confidence = .7 if robot.time % 2 < .6 else .99
                    predictions.append(('stop', confidence, (30, 0, 50, 20)))
                return predictions

        controller = types.ModuleType('controller')
        controller.Supervisor = lambda: robot
        sign_model = types.ModuleType('sign_model')
        sign_model.SignClassifier = Classifier
        path = Path(__file__).resolve().parents[1] / 'controllers/autonomous/autonomous.py'
        spec = importlib.util.spec_from_file_location('course_under_test', path)
        module = importlib.util.module_from_spec(spec)
        argv = ['autonomous.py', '--junction-spacing=1.0']
        if one_per_leg:
            argv.append('--stop-on-each-leg')
        with tempfile.TemporaryDirectory() as folder:
            report_path = Path(folder) / 'report.json'
            argv += ['--log-dir', folder]
            with patch.dict(sys.modules, {'controller': controller, 'sign_model': sign_model}), \
                 patch.object(sys, 'argv', argv), \
                 patch.object(sys, 'path', [str(path.parent), *sys.path]), \
                 patch.dict(os.environ, {'WEBOTS_COURSE_REPORT': str(report_path), 'WEBOTS_COURSE_BATCH': '0'}), \
                 contextlib.redirect_stdout(io.StringIO()):
                spec.loader.exec_module(module)
                # Isolate recognition/scheduling from line-tracking physics.
                module.line_error = lambda image: 0.0
                if fail_camera:
                    def fail_after_a_few_frames(image):
                        if robot.time > .5:
                            raise RuntimeError('injected camera processing failure')
                        return 0.0
                    module.line_error = fail_after_a_few_frames
                    with self.assertRaisesRegex(RuntimeError, 'injected camera processing failure'):
                        module.drive()
                else:
                    module.drive()
            report = json.loads(report_path.read_text())
            with Path(report['files']['frames_csv']).open(newline='', encoding='utf-8') as stream:
                self.frames = list(csv.DictReader(stream))
            with Path(report['files']['detections_csv']).open(newline='', encoding='utf-8') as stream:
                self.detections = list(csv.DictReader(stream))
            return report

    def test_flickering_board_triggers_once_on_each_leg(self):
        report = self.run_course()
        self.assertEqual(report['endpoint'], 'done')
        np.testing.assert_array_equal(report['stops_per_leg'], [1, 1, 1])
        turns = [event['selected_turn'] for event in report['events'] if 'selected_turn' in event]
        self.assertEqual(turns, ['left', 'right'])
        events = report['events']
        holds = [event['time'] for event in events if event.get('state') == 'hold']
        resumes = [next(event['time'] for event in events
                        if event.get('state') == 'follow' and event['time'] > start)
                   for start in holds]
        self.assertEqual(len(holds), 3)
        for start, end in zip(holds, resumes):
            self.assertTrue(math.isclose(end - start, 3.008, abs_tol=1e-6))
        self.assertEqual(report['sign_responses']['correct_completed'], 5)
        self.assertEqual(report['sign_responses']['duplicate_confirmations'], 0)
        self.assertEqual(report['tracking']['mae_px'], 0.)
        self.assertEqual(report['tracking']['rmse_px'], 0.)
        self.assertGreater(report['speed']['distance_xy_m'], 1.8)
        self.assertGreater(report['speed']['moving_mean_m_s'], report['speed']['overall_mean_m_s'])
        self.assertAlmostEqual(report['speed']['moving_mean_m_s'], .03, delta=.002)
        self.assertAlmostEqual(report['speed']['measurement_coverage'], 1.)
        self.assertEqual(len(self.frames), report['frames'])
        self.assertTrue(self.detections)
        self.assertTrue(any(row['stop_request_suppressed'] == 'True' for row in self.frames))
        for row in self.frames:
            if row['tracking_sample'] == 'True':
                self.assertEqual(row['state_before'], 'follow')
                self.assertEqual(row['state_after'], 'follow')
                self.assertEqual(row['error_px'], '0.0')

    def test_missing_middle_stop_still_fails(self):
        report = self.run_course(missing_stop_leg=1)
        self.assertEqual(report['endpoint'], 'fault')
        self.assertEqual(report['stops_per_leg'], [1, 0, 1])
        self.assertEqual(report['sign_responses']['correct_completed'], 4)
        self.assertEqual(report['sign_responses']['missed_or_incomplete'], 1)

    def test_general_mode_still_allows_multiple_stops(self):
        report = self.run_course(one_per_leg=False)
        self.assertGreater(max(report['stops_per_leg']), 1)

    def test_exception_preserves_partial_logs_and_stops_wheels(self):
        report = self.run_course(fail_camera=True)
        self.assertEqual(report['endpoint'], 'fault')
        self.assertIn('injected camera processing failure', report['fault_reason'])
        self.assertGreater(len(self.frames), 0)
        self.assertLess(report['duration_s'], 1.)


if __name__ == '__main__':
    unittest.main()
