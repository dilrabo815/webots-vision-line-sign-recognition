"""Closed geometry, sign layout, finish guards and complete fake-device lap."""
import contextlib
import importlib.util
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from test_autonomous_stops import Robot
from build_closed_lap_world import build, diagram, geometry, ROOT

CONFIG = json.loads((ROOT/'worlds/closed_lap_route.json').read_text(encoding='utf-8'))


class LapRobot(Robot):
    def __init__(self):
        super().__init__()
        self.x, self.y = CONFIG['start_xy_m']

    def step(self, timestep):
        super().step(timestep)
        return 0 if self.time < 700 else -1

    def getOrientation(self):
        c, s = math.cos(self.heading), math.sin(self.heading)
        return [c, -s, 0., s, c, 0., 0., 0., 1.]


class ClosedLapTests(unittest.TestCase):
    def test_generated_world_matches_route(self):
        world, route, boards = build(CONFIG)
        self.assertEqual(world, (ROOT/'worlds/closed_lap_course.wbt').read_text(encoding='utf-8'))
        self.assertEqual(diagram(route, boards), (ROOT/'docs/closed_lap_layout.svg').read_text(encoding='utf-8'))
        self.assertEqual(route['turns'].count('left'), 6)
        self.assertEqual(route['turns'].count('right'), 2)
        self.assertAlmostEqual(route['total_length_m'], 11.8)
        self.assertEqual(len(boards), 16)
        self.assertEqual(sum(b['label'] == 'stop' for b in boards), 8)
        self.assertEqual(world.count('name "dead_end_'), 16)
        self.assertEqual(world.count('solid TRUE'), 16)
        for i in range(8):
            signs = [b for b in boards if b['leg'] == i+1]
            self.assertEqual([b['label'] for b in signs], ['stop', route['turns'][i]])
            self.assertGreater(math.dist(signs[0]['xy'], signs[1]['xy']), .25)

    def test_finish_requires_actual_return_and_every_action(self):
        route = geometry.prepare_route(CONFIG)
        good = dict(route=route, config=CONFIG, position=[*CONFIG['start_xy_m'], 0.], heading=0.,
                    completed_turns=route['turns'], stop_counts=[1]*8+[0], measured_distance=11.8)
        self.assertTrue(geometry.finish_check(**good)['completed'])
        for change in [dict(position=[0., 0., 0.]), dict(heading=.3), dict(completed_turns=route['turns'][:-1]),
                       dict(stop_counts=[1]*7+[0, 0]), dict(measured_distance=.1)]:
            with self.subTest(change=change):
                self.assertFalse(geometry.finish_check(**{**good, **change})['completed'])

    def run_fake_lap(self, wrong_sign=False, missing_stop=False):
        robot = LapRobot()
        route = geometry.prepare_route(CONFIG)

        class Classifier:
            def __init__(self):
                self.leg, self.changed_at = 0, 0.

            def classify(self, image):
                leg = robot.completed_turns
                if leg != self.leg:
                    self.leg, self.changed_at = leg, robot.time
                # Boards disappear during/after turns before the next approach.
                if leg >= 8 or robot.time-self.changed_at < .65:
                    return []
                label = CONFIG['expected_turns'][leg]
                if wrong_sign and leg == 3:
                    label = 'left'
                result = [(label, .99, (0, 0, 20, 20))]
                if not (missing_stop and leg == 4):
                    result.append(('stop', .99, (30, 0, 50, 20)))
                return result

        controller = types.ModuleType('controller')
        controller.Supervisor = lambda: robot
        sign_model = types.ModuleType('sign_model')
        sign_model.SignClassifier = Classifier
        path = ROOT/'controllers/closed_lap/closed_lap.py'
        spec = importlib.util.spec_from_file_location('closed_lap_under_test', path)
        module = importlib.util.module_from_spec(spec)
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder)/'report.json'
            with patch.dict(sys.modules, {'controller': controller, 'sign_model': sign_model}), \
                 patch.object(sys, 'path', [str(path.parent), str(ROOT/'controllers/autonomous'), *sys.path]), \
                 patch.object(sys, 'argv', ['closed_lap.py', '--log-dir', folder]), \
                 patch.dict('os.environ', {'WEBOTS_COURSE_REPORT': str(report), 'WEBOTS_COURSE_BATCH': '0'}), \
                 contextlib.redirect_stdout(io.StringIO()):
                spec.loader.exec_module(module)

                def synthetic_line_error(image):
                    # Synthetic camera error from lateral/heading offset to the
                    # intended black line. This tests control flow, not rendering.
                    i = min(robot.completed_turns, len(route['headings'])-1)
                    h = route['headings'][i]
                    a = route['points'][i]
                    lateral = -(robot.x-a[0])*math.sin(h)+(robot.y-a[1])*math.cos(h)
                    return .8*geometry.wrap(robot.heading-h)+3*lateral

                module.line_error = synthetic_line_error
                module.drive()
            return json.loads(report.read_text(encoding='utf-8'))

    def test_full_fake_lap_logs_sixteen_completed_responses(self):
        report = self.run_fake_lap()
        self.assertEqual(report['endpoint'], 'done', report['lap'])
        self.assertTrue(report['lap']['completed'])
        self.assertEqual(report['lap']['corners_completed'], 8)
        self.assertEqual(report['stops_per_leg'], [1]*8+[0])
        self.assertEqual(report['sign_responses']['correct_completed'], 16)
        self.assertEqual(report['sign_responses']['duplicate_confirmations'], 0)
        self.assertGreater(report['duration_s'], 100.)

    def test_wrong_cnn_turn_cannot_be_reported_as_lap_success(self):
        report = self.run_fake_lap(wrong_sign=True)
        self.assertEqual(report['endpoint'], 'fault')
        self.assertFalse(report['lap']['completed'])
        turns = [e['completed_action'] for e in report['events'] if e.get('completed_action') in ('left', 'right')]
        self.assertEqual(turns[3], 'left')  # Expected right was not substituted.

    def test_missing_stop_cannot_pass_even_after_return(self):
        report = self.run_fake_lap(missing_stop=True)
        self.assertEqual(report['endpoint'], 'fault')
        self.assertFalse(report['lap']['checks']['one_stop_each_approach'])


if __name__ == '__main__':
    unittest.main()
