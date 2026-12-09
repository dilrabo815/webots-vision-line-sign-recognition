"""Check measured units, tracking masks, response grading, and missing data."""
import csv
import importlib.util
import math
from pathlib import Path
import tempfile
import unittest

path = Path(__file__).resolve().parents[1] / 'controllers/autonomous/course_logging.py'
spec = importlib.util.spec_from_file_location('logger_under_test', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
CourseLogger = module.CourseLogger


class MeasurementTests(unittest.TestCase):
    def test_known_distance_errors_and_response_failures(self):
        with tempfile.TemporaryDirectory() as folder:
            logger = CourseLogger(folder, 0., [0., 0., 0.], {}, ['left', 'right'], True)
            rows = [
                (1, .1, 'follow', 'follow', .1, (1., 1.)),
                (2, .2, 'follow', 'hold', -.8, (0., 0.)),
                (3, .2, 'hold', 'hold', .9, (0., 0.)),
                (4, .2, 'hold', 'follow', .9, (0., 0.)),
                (5, .3, 'follow', 'follow', -.2, (1., 1.)),
            ]
            for time, x, before, after, error, commands in rows:
                logger.sample(now=time, position=[x, 0., 0.], state_before=before, state_after=after,
                              leg_before=1, leg_after=1, error=error, width=320, commands=commands)
            events = [
                dict(time=1, leg=1, sign_action='stop', confidence=.99),
                dict(time=2, leg=1, sign_action='stop', confidence=.99),
                dict(time=4, leg=1, completed_action='stop', hold_duration_s=3.),
                dict(time=4, leg=1, sign_action='left', confidence=.99),
                dict(time=5, leg=1, completed_action='left'),
                dict(time=5, leg=2, sign_action='left', confidence=.99),
            ]
            report = logger.finish(now=5, endpoint='fault', events=events, stop_counts=[2, 0, 0],
                                   timed_frames=0, median_inference_ms=None)
            self.assertEqual(report['tracking']['samples'], 2)
            self.assertAlmostEqual(report['tracking']['mae_px'], 24.)
            self.assertAlmostEqual(report['tracking']['rmse_px'], math.sqrt(640.))
            self.assertAlmostEqual(report['speed']['distance_xy_m'], .3)
            self.assertAlmostEqual(report['speed']['overall_mean_m_s'], .06)
            self.assertAlmostEqual(report['speed']['moving_mean_m_s'], .1)
            self.assertEqual(report['sign_responses']['correct_completed'], 1)
            self.assertEqual(report['sign_responses']['duplicate_confirmations'], 1)
            self.assertEqual(report['sign_responses']['missed_or_incomplete'], 3)
            self.assertEqual(len(report['sign_responses']['unexpected_confirmations']), 1)
            with logger.csv_path.open(newline='', encoding='utf-8') as stream:
                frames = list(csv.DictReader(stream))
            self.assertEqual([f['tracking_sample'] for f in frames], ['True', 'False', 'False', 'False', 'True'])

    def test_invalid_positions_do_not_bridge_missing_intervals(self):
        with tempfile.TemporaryDirectory() as folder:
            logger = CourseLogger(folder, 0., [0., 0., 0.], {}, [], False)
            for time, position in [(1, [float('nan'), 0., 0.]), (2, [2., 0., 0.]), (3, [2.1, 0., 0.])]:
                logger.sample(now=time, position=position, state_before='hold', state_after='hold',
                              leg_before=1, leg_after=1, error=None, width=320, commands=(0., 0.))
            report = logger.finish(now=3, endpoint='interrupted', events=[], stop_counts=[0],
                                   timed_frames=0, median_inference_ms=None)
            self.assertAlmostEqual(report['speed']['distance_xy_m'], .1)
            self.assertAlmostEqual(report['speed']['measurement_coverage'], 1/3)
            self.assertEqual(report['speed']['invalid_position_frames'], 1)
            self.assertIsNone(report['tracking']['mae_px'])
            self.assertIsNone(report['sign_responses']['completion_rate'])


if __name__ == '__main__':
    unittest.main()
