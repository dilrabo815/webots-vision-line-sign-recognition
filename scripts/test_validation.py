"""Ensure current validation accepts reference evidence and rejects corruption."""
import contextlib
import csv
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('project_validation', Path(__file__).with_name('validate.py'))
validation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validation)


class EvidenceValidationTests(unittest.TestCase):
    def copy_course(self, folder):
        original = validation.ROOT / validation.REFERENCE
        prefix = original.name.removesuffix('_summary.json')
        for path in original.parent.glob(prefix + '*'):
            shutil.copy2(path, folder)
        return Path(folder) / original.name

    def test_current_reference_is_portable(self):
        with tempfile.TemporaryDirectory() as folder:
            summary = self.copy_course(folder)
            data = validation.load_json(summary)
            data['files'] = {'frames_csv': '/another/computer/frames.csv',
                             'detections_csv': '/another/computer/detections.csv'}
            summary.write_text(json.dumps(data), encoding='utf-8')
            result = validation.validate_course(summary, validation.ROOT)
            self.assertEqual(result['correct_completed'], 5)
            self.assertEqual(result['three_frame_confirmations'], 5)

    def test_changed_tracking_metric_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            summary = self.copy_course(folder)
            data = validation.load_json(summary)
            data['tracking']['mae_px'] += 1
            summary.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(validation.ValidationError, 'Tracking MAE'):
                validation.validate_course(summary, validation.ROOT)

    def test_removed_confirmation_frame_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            summary = self.copy_course(folder)
            detection_file = next(Path(folder).glob('*_detections.csv'))
            rows = validation.read_csv(detection_file)
            # Replace the first qualifying left prediction with background,
            # preserving row counts so only temporal evidence changes.
            target = next(r for r in rows if r['label'] == 'left' and r['frame'] == '0')
            target['label'], target['qualifies_at_90'] = 'background', 'False'
            with detection_file.open('w', newline='', encoding='utf-8') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(validation.ValidationError, 'lacks 3 consecutive'):
                validation.validate_course(summary, validation.ROOT)

    def test_cache_directories_are_excluded(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ['__pycache__', '.venv', '.cnn_data', 'cnn_runs']:
                (root / name).mkdir()
                (root / name / 'invalid.py').write_text('invalid syntax here')
            (root / 'kept.py').write_text('pass')
            self.assertEqual([p.name for p in validation.project_files(root)], ['kept.py'])


if __name__ == '__main__':
    unittest.main()
