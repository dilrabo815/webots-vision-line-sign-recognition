"""Validate current files and saved evidence, without TensorFlow or Webots.

The old SOURCE_MANIFEST is historical provenance, not a current source lock.
This script reads evidence only; it never refreshes hashes or edits results.
"""
import argparse
import ast
from collections import Counter, defaultdict
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import statistics
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = 'controllers/autonomous/logs/course_20261209T170631_509929Z_summary.json'
LABELS = ['stop', 'left', 'right', 'background']
SKIP_DIRS = {'.git', '__pycache__', '.venv', 'venv', '.cnn_data', 'cnn_runs', '.ipynb_checkpoints', '.pytest_cache'}


class ValidationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def close(actual, expected, description, atol=1e-8):
    require(math.isfinite(float(actual)) and math.isfinite(float(expected))
            and math.isclose(float(actual), float(expected), rel_tol=1e-7, abs_tol=atol),
            f'{description}: calculated {actual}, recorded {expected}')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def artifact_matches(path, expected):
    """Accept exact bytes, or newline-only differences in Python source."""
    path = Path(path)
    raw = path.read_bytes()

    if hashlib.sha256(raw).hexdigest() == expected:
        return True

    if path.suffix != ".py":
        return False

    lf = raw.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")

    return any(
        hashlib.sha256(candidate).hexdigest() == expected
        for candidate in (lf, crlf)
    )

def load_json(path):
    def invalid(value):
        raise ValidationError(f'{path}: non-finite JSON number {value}')
    return json.loads(Path(path).read_text(encoding='utf-8-sig'), parse_constant=invalid)


def read_csv(path):
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.reader(stream))
    require(bool(rows) and bool(rows[0]), f'{path}: missing CSV header')
    require(len(set(rows[0])) == len(rows[0]), f'{path}: duplicate CSV columns')
    require(all(len(row) == len(rows[0]) for row in rows), f'{path}: inconsistent CSV row width')
    return [dict(zip(rows[0], row)) for row in rows[1:]]


def project_files(root):
    for folder, directories, names in os.walk(root):
        directories[:] = sorted(d for d in directories if d not in SKIP_DIRS)
        for name in sorted(names):
            yield Path(folder) / name


def validate_files(root):
    files = list(project_files(root))
    counts = Counter()
    for path in files:
        suffix = path.suffix
        if suffix == '.py':
            compile(path.read_bytes(), str(path), 'exec')
            counts['python_files'] += 1
        elif suffix == '.json':
            load_json(path)
            counts['json_files'] += 1
        elif suffix == '.csv':
            read_csv(path)
            counts['csv_files'] += 1
        elif suffix == '.ipynb':
            notebook = load_json(path)
            require(notebook['nbformat'] == 4, f'{path}: expected notebook v4')
            for i, cell in enumerate(notebook['cells']):
                source = cell['source']
                source = source if isinstance(source, str) else ''.join(source)
                if cell['cell_type'] == 'code':
                    compile(source, f'{path}:cell {i}', 'exec')
            counts['notebooks'] += 1
        elif suffix == '.md':
            for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
                target = target.strip().strip('<>')
                if not target or target.startswith('#') or urlsplit(target).scheme:
                    continue
                local = unquote(target.split('#')[0])
                require((path.parent / local).exists(), f'{path.relative_to(root)}: broken link {target}')
            counts['markdown_files'] += 1
    for world in sorted((root / 'worlds').glob('*.wbt')):
        text = world.read_text(encoding='utf-8')
        require(text.startswith('#VRML_SIM R2025a utf8'), f'{world}: unexpected Webots version')
        require(text.count('{') == text.count('}') and text.count('[') == text.count(']'), f'{world}: unbalanced delimiters')
        match = re.search(r'controller\s+"([^"]+)"', text)
        require(match is not None, f'{world}: no controller')
        name = match[1]
        require((root / 'controllers' / name / f'{name}.py').is_file(), f'{world}: missing controller {name}')
        for texture in re.findall(r'"(textures/[^\"]+)"', text):
            require((world.parent / texture).is_file(), f'{world}: missing {texture}')
        for field in ['camera_width 320', 'camera_height 240', 'camera_fieldOfView 1.2', 'camera_rotation 0 1 0 0.35']:
            require(field in text, f'{world}: missing {field}')
        counts['worlds'] += 1
    require((root / 'scripts/cnn_signs_experiments.ipynb').is_file(), 'Current notebook is missing')
    return dict(counts)


def validate_training(root):
    from PIL import Image
    folder = root / 'results/cnn_directional_brightness'
    evaluation = load_json(folder / 'evaluation.json')
    model = root / 'controllers/autonomous/model/sign_cnn.keras'
    require(digest(model) == evaluation['model_sha256'], 'Deployed model differs from exported evaluation')
    settings = load_json(root / 'controllers/autonomous/model/settings.json')
    require(settings == dict(class_names=LABELS, image_width=24, image_height=24, color_order='RGB',
                             resize_method='bilinear', normalization='divide pixel values by 255.0'), 'Unsupported deployment settings')
    with ZipFile(model) as archive:
        config = json.loads(archive.read('config.json'))
        require('model.weights.h5' in archive.namelist(), 'Keras weights are missing')
        layers = config['config']['layers']
        inputs = [layer for layer in layers if layer['class_name'] == 'InputLayer']
        require(len(inputs) == 1 and inputs[0]['config'].get('batch_shape') == [None, 24, 24, 3], 'Keras input shape is incompatible')
        output = layers[-1]['config']
        require(output.get('units') == 4 and output.get('activation') == 'softmax', 'Keras output is incompatible')

    data = root / 'controllers/vision_controller/sign_dataset'
    pixel_hashes, raw_counts = {}, Counter()
    for path in sorted(data.glob('*/*/*.png')):
        with Image.open(path) as image:
            image.load()
            rgb = image.convert('RGB')
            key = hashlib.sha256(f'{rgb.width}x{rgb.height}:RGB:'.encode() + rgb.tobytes()).hexdigest()
        relative = path.relative_to(data).as_posix()
        pixel_hashes[relative] = key
        raw_counts[path.parent.name] += 1
    audit = read_csv(folder / 'dataset_audit.csv')
    require(len(audit) == len(pixel_hashes), 'Dataset changed since exported audit')
    require({r['relative_path'] for r in audit} == set(pixel_hashes), 'Audit paths differ from dataset')
    require(all(pixel_hashes[r['relative_path']] == r['pixel_hash'] for r in audit), 'Image pixels differ from exported audit')
    split_rows = read_csv(folder / 'split_manifest.csv')
    kept = {r['relative_path'] for r in audit if not r['exclusion']}
    require(len(split_rows) == len(kept) and {r['relative_path'] for r in split_rows} == kept, 'Split manifest differs from audit exclusions')
    counts = defaultdict(Counter)
    retained_hashes = set()
    for row in split_rows:
        relative = row['relative_path']
        parts = Path(relative).parts
        require(parts[0] == row['session'] and parts[1] == row['class'], f'{relative}: label/session mismatch')
        require(row['split'] == evaluation['session_to_split'][row['session']], f'{relative}: split mismatch')
        require(row['pixel_hash'] == pixel_hashes[relative], f'{relative}: wrong split hash')
        require(row['pixel_hash'] not in retained_hashes, f'{relative}: duplicate retained pixels')
        retained_hashes.add(row['pixel_hash'])
        counts[row['split']][row['class']] += 1
    require(dict(counts) == evaluation['split_counts'], 'Split counts differ from evaluation')
    require(all(counts[s][label] > 0 for s in ['train', 'validation', 'test'] for label in LABELS), 'A split lacks a class')
    predictions = read_csv(folder / 'test_predictions.csv')
    test_paths = {r['relative_path']: r for r in split_rows if r['split'] == 'test'}
    require(len(predictions) == len(test_paths) and {r['relative_path'] for r in predictions} == set(test_paths), 'Test predictions do not cover the test split')
    correct = 0
    strong = Counter()
    matrix = [[0]*4 for _ in range(4)]
    for row in predictions:
        require(row['class'] == test_paths[row['relative_path']]['class'], 'Wrong test ground-truth label')
        probabilities = [float(row[f'p_{label}']) for label in LABELS]
        require(all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities), 'Invalid saved probabilities')
        close(sum(probabilities), 1, 'Probability sum', atol=1e-5)
        predicted = LABELS[max(range(4), key=lambda i: probabilities[i])]
        require(predicted == row['predicted'], 'Saved class differs from probability argmax')
        close(max(probabilities), row['confidence'], 'Saved confidence')
        match = predicted == row['class']
        require(row['correct'] == str(match), 'Incorrect saved correctness flag')
        correct += match
        if match and max(probabilities) >= .9:
            strong[row['class']] += 1
        matrix[LABELS.index(row['class'])][LABELS.index(predicted)] += 1
    require(correct == evaluation['test_correct'] and len(predictions) == evaluation['test_total'], 'Test accuracy counts differ')
    require(matrix == evaluation['confusion_matrix'], 'Test confusion matrix differs')
    close(correct/len(predictions), evaluation['test_summary']['accuracy'], 'Test accuracy')
    for row in evaluation['test_per_class']:
        require(row['support'] == counts['test'][row['class']], 'Class support differs')
        close(strong[row['class']]/row['support'], row['recall_at_90'], 'Class recall at 90%')
    pairs = read_csv(folder / 'validation_direction_pairs.csv')
    selected = next(r for r in pairs if r['model'] == evaluation['selected_model'])
    require(float(selected['paired_correct_at_90']) == 1, 'Selected model does not pass every validation direction pair')
    return dict(raw_images=sum(raw_counts.values()), raw_class_counts=dict(raw_counts), clean_images=len(split_rows),
                split_counts={s: dict(c) for s, c in counts.items()}, selected_model=evaluation['selected_model'],
                test_correct=correct, test_total=len(predictions), model_sha256=evaluation['model_sha256'],
                inference='not rerun; saved prediction arithmetic and artifact identity verified')


def validate_course(summary_path, root):
    summary = load_json(summary_path)
    stem = summary_path.name.removesuffix('_summary.json')
    # Resolve companions locally rather than using the original user's absolute paths.
    frames = read_csv(summary_path.with_name(stem + '_frames.csv'))
    detections = read_csv(summary_path.with_name(stem + '_detections.csv'))
    require(len(frames) == summary['frames'] and bool(frames), 'Course frame count differs')
    require([int(r['frame']) for r in frames] == list(range(len(frames))), 'Non-consecutive frame IDs')
    timestep = summary['metadata']['timestep_s']
    for previous, row in zip(frames, frames[1:]):
        close(float(row['simulation_time_s'])-float(previous['simulation_time_s']), timestep, 'Frame time interval')
    errors, follow, missing, intervals = [], 0, 0, []
    previous = None
    for row in frames:
        duration = float(row['interval_s'])
        require(duration > 0, 'Non-positive measurement interval')
        width = summary['metadata']['camera_width']
        line_found = row['line_found'] == 'True'
        require(line_found == bool(row['error_px']), 'Line-found flag differs from tracking data')
        if line_found:
            close(float(row['error_normalized'])*width/2, row['error_px'], 'Pixel error conversion')
        commands = [float(row['left_command_rad_s']), float(row['right_command_rad_s'])]
        tracking = row['state_before'] == row['state_after'] == 'follow' and line_found and any(abs(c) > 0 for c in commands)
        require((row['tracking_sample'] == 'True') == tracking, 'Tracking inclusion flag differs from state/commands')
        if tracking:
            errors.append(float(row['error_px']))
        if row['state_before'] == 'follow':
            follow += 1
            missing += not line_found
        if row['speed_xy_m_s']:
            speed, distance = float(row['speed_xy_m_s']), float(row['distance_xy_m'])
            close(speed*duration, distance, 'Interval distance/speed')
            if previous and previous['x_m'] and row['x_m']:
                measured = math.hypot(float(row['x_m'])-float(previous['x_m']), float(row['y_m'])-float(previous['y_m']))
                close(measured, distance, 'Supervisor XY displacement')
            intervals.append((duration, distance, speed))
        previous = row
    tracking = summary['tracking']
    require(len(errors) == tracking['samples'] and follow == tracking['follow_frames']
            and missing == tracking['line_missing_follow_frames'], 'Tracking sample/missing counts differ')
    require(bool(errors), 'Reference course has no tracking samples')
    close(statistics.mean(map(abs, errors)), tracking['mae_px'], 'Tracking MAE')
    close(math.sqrt(statistics.mean(e*e for e in errors)), tracking['rmse_px'], 'Tracking RMSE')
    close(max(map(abs, errors)), tracking['max_abs_error_px'], 'Maximum tracking error')
    speed = summary['speed']
    distance = sum(d for dt, d, v in intervals)
    duration = sum(dt for dt, d, v in intervals)
    close(distance, speed['distance_xy_m'], 'Total distance')
    close(duration, speed['measured_duration_s'], 'Measured speed duration')
    close(distance/duration, speed['overall_mean_m_s'], 'Overall speed')
    moving = [(dt, d) for dt, d, v in intervals if v > speed['moving_threshold_m_s']]
    close(sum(dt for dt, d in moving), speed['moving_duration_s'], 'Moving duration')
    close(sum(d for dt, d in moving)/sum(dt for dt, d in moving), speed['moving_mean_m_s'], 'Moving speed')
    close(max(v for dt, d, v in intervals), speed['max_m_s'], 'Maximum speed')
    close(duration/summary['duration_s'], speed['measurement_coverage'], 'Position measurement coverage')
    close(sum(float(r['interval_s']) for r in frames), summary['duration_s'], 'Run duration')
    require(sum(r['classifier_ran'] == 'True' for r in frames) == summary['timed_frames'], 'Classifier frame count differs')
    close(statistics.median(float(r['inference_ms']) for r in frames if r['inference_ms']), summary['median_inference_ms'], 'Median inference time')

    frame_map = {int(r['frame']): r for r in frames}
    by_frame = defaultdict(list)
    for detection in detections:
        i = int(detection['frame'])
        require(i in frame_map and frame_map[i]['classifier_ran'] == 'True', 'Detection has no classified frame')
        close(detection['simulation_time_s'], frame_map[i]['simulation_time_s'], 'Detection frame time')
        score = float(detection['confidence'])
        require(detection['label'] in LABELS and math.isfinite(score) and 0 <= score <= 1, 'Invalid detection')
        qualifies = detection['label'] != 'background' and score >= .9
        require(detection['qualifies_at_90'] == str(qualifies), 'Wrong detection threshold flag')
        by_frame[i].append(detection)
    for i, row in frame_map.items():
        if row['classifier_ran'] == 'True':
            require(int(row['proposal_count']) == len(by_frame[i]), 'Proposal count differs')
    confirmations = [e for e in summary['events'] if 'sign_action' in e]
    for event in confirmations:
        found = [int(r['frame']) for r in frames if math.isclose(float(r['simulation_time_s']), event['time'], abs_tol=1e-8)]
        require(len(found) == 1, 'Confirmation time has no unique frame')
        last = found[0]
        scores = []
        for frame in range(last-2, last+1):
            matches = [float(d['confidence']) for d in by_frame[frame]
                       if d['label'] == event['sign_action'] and float(d['confidence']) >= .9]
            require(bool(matches), f'{event["sign_action"]} at {event["time"]}: lacks 3 consecutive qualifying frames')
            scores.append(max(matches))
        close(scores[-1], event['confidence'], 'Confirmation confidence')
    expected = [(i+1, label) for i, label in enumerate(summary['metadata']['expected_turns'])]
    if summary['metadata']['one_stop_per_leg']:
        expected += [(i, 'stop') for i in summary['metadata'].get('expected_stop_legs', range(1, len(expected)+2))]
    grade = summary['sign_responses']
    require([(r['leg'], r['expected']) for r in grade['responses']] == expected, 'Response expectations differ')
    correct, duplicates, incomplete = 0, 0, 0
    for response in grade['responses']:
        leg, label = response['leg'], response['expected']
        matches = [e for e in confirmations if e['leg'] == leg and e['sign_action'] == label]
        completions = [e for e in summary['events'] if e.get('leg') == leg and e.get('completed_action') == label]
        require(len(matches) == response['confirmation_count'], 'Response count differs from events')
        status = 'correct' if len(matches) == 1 and completions else 'duplicate' if len(matches) > 1 else 'missed_or_incomplete'
        require(response['result'] == status, 'Response grading differs')
        if matches:
            close(matches[0]['time'], response['confirmed_at_s'], 'Response confirmation time')
        if completions:
            close(completions[0]['time'], response['completed_at_s'], 'Response completion time')
            if label == 'stop':
                hold = completions[0]['time'] - matches[0]['time']
                close(hold, response['hold_duration_s'], 'Stop hold duration')
                require(3 <= hold <= 3+timestep+1e-8, 'Stop hold differs from three-second policy')
        correct += status == 'correct'
        incomplete += status == 'missed_or_incomplete'
        duplicates += max(0, len(matches)-1)
    unexpected = [e for e in confirmations if (e['leg'], e['sign_action']) not in expected]
    require(grade['correct_completed'] == correct and grade['duplicate_confirmations'] == duplicates
            and grade['missed_or_incomplete'] == incomplete and grade['unexpected_confirmations'] == unexpected,
            'Aggregate response grade differs')
    require(grade['expected_count'] == len(expected), 'Expected response count differs')
    close(correct/len(expected), grade['completion_rate'], 'Response completion rate')
    stops = [sum(e['sign_action'] == 'stop' and e['leg'] == leg for e in confirmations)
             for leg in range(1, len(summary['stops_per_leg'])+1)]
    require(stops == summary['stops_per_leg'], 'Stop counts differ from accepted events')
    require(summary['endpoint'] == 'done' and correct == len(expected) and not unexpected and not duplicates,
            'Reference run is not a successful expected-action demonstration')
    artifacts = {'model_sha256': 'controllers/autonomous/model/sign_cnn.keras',
                 'settings_sha256': 'controllers/autonomous/model/settings.json',
                 'controller_sha256': 'controllers/autonomous/autonomous.py',
                 'logger_sha256': 'controllers/autonomous/course_logging.py',
                 'world_sha256': 'worlds/five_sign_course.wbt'}
    if summary['metadata'].get('course') == 'closed_lap':
        artifacts.update(controller_sha256='controllers/closed_lap/closed_lap.py',
                         world_sha256='worlds/closed_lap_course.wbt', route_sha256='worlds/closed_lap_route.json',
                         route_helper_sha256='controllers/closed_lap/route.py',
                         classifier_sha256='controllers/autonomous/sign_model.py',
                         line_controller_sha256='controllers/autonomous/autonomous.py')
        helper = load_closed_builder(root).geometry
        config = load_json(root / 'worlds/closed_lap_route.json')
        route = helper.prepare_route(config)
        turns = [e['completed_action'] for e in summary['events'] if e.get('completed_action') in ('left', 'right')]
        lap = summary['lap']
        close(lap['final_xy_m'][0], frames[-1]['x_m'], 'Lap final X')
        close(lap['final_xy_m'][1], frames[-1]['y_m'], 'Lap final Y')
        checked = helper.finish_check(route, config, lap['final_xy_m'], lap['final_heading_rad'], turns,
                                      summary['stops_per_leg'], distance)
        require(checked['completed'] and lap['completed'] and checked['checks'] == lap['checks'], 'Lap closure verification fails')
        close(checked['position_error_m'], lap['position_error_m'], 'Lap position residual')
        close(checked['heading_error_deg'], lap['heading_error_deg'], 'Lap heading residual')
        close(distance, lap['measured_distance_xy_m'], 'Lap measured travel')
    for key, relative in artifacts.items():
        require(
            artifact_matches(root / relative, summary["metadata"][key]),
            f"{relative}: current artifact differs from measured run; "
            "select evidence for this version",
        )
    return dict(reference=summary_path.name, frames=len(frames), detections=len(detections),
                endpoint=summary['endpoint'], mae_px=tracking['mae_px'], rmse_px=tracking['rmse_px'],
                overall_speed_m_s=speed['overall_mean_m_s'], moving_speed_m_s=speed['moving_mean_m_s'],
                expected_actions=len(expected), correct_completed=correct, three_frame_confirmations=len(confirmations),
                artifact_hashes='match current files')


def load_closed_builder(root):
    spec = importlib.util.spec_from_file_location('closed_world_builder', root / 'scripts/build_closed_lap_world.py')
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def validate_closed_world(root):
    builder = load_closed_builder(root)
    config = load_json(root / 'worlds/closed_lap_route.json')
    world, route, boards = builder.build(config)
    require(world == (root / 'worlds/closed_lap_course.wbt').read_text(encoding='utf-8'), 'Closed world differs from route; regenerate it')
    require(builder.diagram(route, boards) == (root / 'docs/closed_lap_layout.svg').read_text(encoding='utf-8'), 'Closed route diagram is stale')
    require(len(boards) == 2*route['corner_count'], 'Closed lap sign count differs')
    return dict(corners=route['corner_count'], signs=len(boards), nominal_distance_m=route['total_length_m'],
                simulation_status='World and controller prepared; no real Webots lap result claimed')


def historical_status(root):
    entries = load_json(root / 'docs/SOURCE_MANIFEST.json')
    changed, missing, matched = [], [], 0
    for entry in entries:
        path = root / entry['path']
        if not path.is_file():
            missing.append(entry['path'])
        elif digest(path) != entry['sha256']:
            changed.append(entry['path'])
        else:
            matched += 1
    return dict(status='historical snapshot only; differences do not fail current validation',
                matched=matched, changed=changed, missing=missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--course-summary', type=Path, default=Path(REFERENCE),
                        help='Successful reference summary; relative paths are rooted at the repository')
    args = parser.parse_args()
    summary_path = args.course_summary if args.course_summary.is_absolute() else ROOT / args.course_summary
    results, failures = {}, []
    checks = [('project', lambda: validate_files(ROOT)), ('training_evidence', lambda: validate_training(ROOT)),
              ('course_evidence', lambda: validate_course(summary_path, ROOT)),
              ('closed_lap_world', lambda: validate_closed_world(ROOT)),
              ('historical_manifest', lambda: historical_status(ROOT))]
    for name, check in checks:
        try:
            results[name] = check()
        except Exception as exc:
            failures.append(f'{name}: {type(exc).__name__}: {exc}')
    print(json.dumps(dict(status='FAIL' if failures else 'PASS', checks=results, failures=failures,
                          scope='Static/data validation only: no retraining, inference, network access or new simulation.'), indent=2))
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
