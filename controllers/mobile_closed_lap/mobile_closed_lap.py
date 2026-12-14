"""CNN-selected eight-turn closed lap, sharing the proven classifier/logger.

Known leg distances locate junctions. Expected turn labels only grade the run;
they never supply wheel direction. A wrong/missed sign fails the demonstration.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from PIL import Image
from controller import Supervisor

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / 'autonomous'
sys.path.insert(0, str(SHARED))
from autonomous import line_error, STEP_SPEED, RADIUS, AXLE
from sign_model import SignClassifier
from course_logging import CourseLogger, file_hash
sys.path.insert(0, str(HERE.parent / 'closed_lap'))
from route import prepare_route, finish_check
from mobile_remote import RemoteControl


def heading_of(node):
    # Local +X is the e-puck's forward direction in these Z-up worlds.
    matrix = node.getOrientation()
    return math.atan2(matrix[3], matrix[0])


def drive():
    parser = argparse.ArgumentParser()
    parser.add_argument('--route', type=Path, default=HERE / '../../worlds/closed_lap_route.json')
    parser.add_argument('--log-dir', type=Path, default=HERE / 'logs')
    args = parser.parse_args()
    route_path = args.route if args.route.is_absolute() else HERE / args.route
    config = json.loads(route_path.read_text(encoding='utf-8'))
    route = prepare_route(config)
    robot = Supervisor()
    node = robot.getSelf()
    dt = int(robot.getBasicTimeStep())
    wheels = [robot.getDevice(f'{side} wheel motor') for side in ('left', 'right')]
    encoders = [robot.getDevice(f'{side} wheel sensor') for side in ('left', 'right')]
    for wheel, sensor in zip(wheels, encoders):
        wheel.setPosition(float('inf'))
        wheel.setVelocity(0.)
        sensor.enable(dt)
    camera = robot.getDevice('camera')
    camera.enable(dt)
    classifier = SignClassifier()
    start_time = robot.getTime()
    world_path = getattr(robot, 'getWorldPath', lambda: None)()
    metadata = dict(
        course='closed_lap_mobile_demo', mobile_override_used=False, mobile_helper_sha256=file_hash(HERE/'mobile_remote.py'), route_name=config['name'], expected_turns=route['turns'],
        expected_stop_legs=list(range(1, route['corner_count']+1)), one_stop_per_leg=True,
        leg_distances_m=route['lengths'], nominal_lap_distance_m=route['total_length_m'],
        timestep_s=dt/1000, camera_width=camera.getWidth(), camera_height=camera.getHeight(),
        start_simulation_time_s=start_time,
        controller_sha256=file_hash(Path(__file__)), logger_sha256=file_hash(SHARED/'course_logging.py'),
        classifier_sha256=file_hash(SHARED/'sign_model.py'), line_controller_sha256=file_hash(SHARED/'autonomous.py'),
        model_sha256=file_hash(SHARED/'model/sign_cnn.keras'), settings_sha256=file_hash(SHARED/'model/settings.json'),
        route_sha256=file_hash(route_path), route_helper_sha256=file_hash(HERE/'route.py'),
        world_path=world_path, world_sha256=file_hash(world_path) if world_path else None)
    log = CourseLogger(args.log_dir, start_time, node.getPosition(), metadata, route['turns'], False)
    log.expected += [(leg, 'stop') for leg in metadata['expected_stop_legs']]
    state, leg, turn = 'follow', 0, None
    origin = turn_origin = previous_error = None
    streaks, blocked = {}, {}
    events, timings, completed_turns = [], [], []
    stop_counts = [0]*len(route['lengths'])
    hold_until = cooldown_until = 0.
    fault_reason = None
    lap = dict(completed=False, reason='Course has not reached its finish verification')
    print(f"Closed lap: {route['corner_count']} turns, 16 signs, {route['total_length_m']:.2f} m; timeout {config['timeout_s']} s", flush=True)
    remote = None
    try:
        remote = RemoteControl()
        while robot.step(dt) != -1:
            now = robot.getTime()
            mobile = remote.snapshot()
            if mobile['mode'] == 'restart':
                # End this trial first. Reload the saved clean world after log finalization.
                events.append(dict(time=now, mobile_action='restart_autonomous_from_saved_start'))
                state = 'interrupted'
                break
            if mobile['mode'] in ('manual', 'manual_timeout', 'stop'):
                if not metadata['mobile_override_used']:
                    print('Mobile override: autonomous trial interrupted. Auto restarts at saved start.', flush=True)
                    events.append(dict(time=now, mobile_action='manual_override'))
                    metadata['mobile_override_used'] = True
                commands = (mobile['left'], mobile['right'])
                for wheel, command in zip(wheels, commands):
                    wheel.setVelocity(float(command))
                log.sample(now=now, position=node.getPosition(), state_before='manual',
                           state_after=mobile['mode'], leg_before=leg+1, leg_after=leg+1,
                           error=None, width=camera.getWidth(), commands=commands)
                continue
            old_state, old_leg = state, leg
            position = node.getPosition()
            enc = np.array([sensor.getValue() for sensor in encoders])
            raw = camera.getImage()
            predictions = None
            inference_ms = None
            suppressed = False
            left = right = 0.
            error = None
            if raw is None or not np.isfinite(enc).all() or now-start_time > config['timeout_s']:
                state = 'fault'
                fault_reason = 'camera_unavailable' if raw is None else 'invalid_encoders' if not np.isfinite(enc).all() else 'timeout'
            else:
                if origin is None:
                    origin = enc.copy()
                    initial_error = math.hypot(position[0]-route['points'][0][0], position[1]-route['points'][0][1])
                    if initial_error > .03 or abs(math.atan2(math.sin(heading_of(node)-route['headings'][0]), math.cos(heading_of(node)-route['headings'][0]))) > math.radians(5):
                        state, fault_reason = 'fault', 'reset_required_wrong_start_pose'
                distance = RADIUS*(enc-origin).mean()
                image = Image.frombytes('RGB', (camera.getWidth(), camera.getHeight()), bytes(raw), 'raw', 'BGRX')
                error = line_error(image)
                if state == 'follow' or (state == 'align' and turn is None):
                    tick = perf_counter()
                    predictions = classifier.classify(image)
                    inference_ms = (perf_counter()-tick)*1000
                    timings.append(inference_ms)
                    qualifying = [p for p in predictions if p[0] != 'background' and p[1] >= .90]
                    seen = {p[0] for p in qualifying}
                    blocked = {label: (0 if label in seen else misses+1) for label, misses in blocked.items()
                               if label in seen or misses+1 < 10}
                    streaks = {label: streaks.get(label, 0)+1 for label in seen if label not in blocked}
                    arrows = [label for label in ('left', 'right') if label in streaks]
                    if (leg < route['corner_count'] and turn is None and len(arrows) == 1
                            and streaks[arrows[0]] >= 3):
                        turn = arrows[0]  # CNN prediction only; never config['expected_turns'].
                        blocked[turn] = 0
                        events.append(dict(time=now, sign_action=turn, selected_turn=turn, leg=leg+1,
                                           junction=leg+1, confidence=max(p[1] for p in qualifying if p[0] == turn)))
                        print(f'{now:.3f} confirmed {turn} for junction {leg+1}', flush=True)
                    stop_allowed = leg < route['corner_count'] and stop_counts[leg] == 0
                    suppressed = not stop_allowed and streaks.get('stop', 0) >= 3
                    if state == 'follow' and stop_allowed and streaks.get('stop', 0) >= 3 and now >= cooldown_until:
                        blocked['stop'] = 0
                        stop_counts[leg] += 1
                        events.append(dict(time=now, sign_action='stop', leg=leg+1,
                                           confidence=max(p[1] for p in qualifying if p[0] == 'stop')))
                        hold_until, state = now+3, 'hold'
                        print(f'{now:.3f} confirmed stop on leg {leg+1}', flush=True)
                if old_state == 'follow' and state == 'follow':
                    if leg < route['corner_count'] and distance >= route['lengths'][leg]-.18:
                        state = 'align'
                    elif leg == route['corner_count'] and distance >= route['lengths'][leg]-.001:
                        # Pose is read only to verify the completed lap, never to steer.
                        final_interval = math.hypot(position[0]-log.last_position[0], position[1]-log.last_position[1]) if log.last_position else 0.
                        lap = finish_check(route, config, position, heading_of(node), completed_turns,
                                           stop_counts, log.total_distance+final_interval)
                        state = 'done' if lap['completed'] else 'fault'
                        fault_reason = None if lap['completed'] else 'lap_verification_failed'
                        events.append(dict(time=now, lap_completed=lap['completed'], checks=lap['checks']))
                    elif error is None:
                        state, fault_reason = 'fault', 'line_lost'
                    else:
                        delta = 0. if previous_error is None else (error-previous_error)/(dt/1000)
                        correction = 2*error+.1*delta
                        left, right = np.clip([STEP_SPEED+correction, STEP_SPEED-correction], -6, 6)
                        previous_error = error
                elif old_state == 'hold' and now >= hold_until:
                    events.append(dict(time=now, completed_action='stop', leg=leg+1, hold_duration_s=now-(hold_until-3)))
                    cooldown_until, state = now+2, 'follow'
                elif old_state == 'align' and state != 'fault':
                    remaining = route['lengths'][leg]-distance
                    if remaining <= .001:
                        state = 'turn' if turn else 'fault'
                        if turn is None:
                            fault_reason = 'no_confirmed_arrow'
                        turn_origin = enc.copy()
                    else:
                        left = right = min(STEP_SPEED, max(.25, remaining*80))
                elif old_state == 'turn' and state != 'fault':
                    direction = 1 if turn == 'left' else -1
                    yaw = RADIUS*np.diff(enc-turn_origin)[0]/AXLE
                    remaining = math.pi/2-direction*yaw
                    if remaining <= math.radians(.8):
                        events.append(dict(time=now, completed_action=turn, leg=leg+1,
                                           encoder_yaw_degrees=float(math.degrees(yaw))))
                        completed_turns.append(turn)
                        leg += 1
                        origin, turn, state = enc.copy(), None, 'clear'
                    else:
                        speed = min(1.2, max(.2, remaining*2))
                        left, right = -direction*speed, direction*speed
                elif old_state == 'clear' and state != 'fault':
                    if distance >= .035:
                        state = 'follow'
                    else:
                        left = right = STEP_SPEED
            if state != old_state:
                previous_error = None
                if (old_state, state) != ('follow', 'align'):
                    streaks.clear()
                events.append(dict(time=now, state=state, position=list(position)))
                print(f'{now:.3f} {old_state} -> {state}', flush=True)
            for wheel, command in zip(wheels, (left, right)):
                wheel.setVelocity(float(command))
            log.sample(now=now, position=position, state_before=old_state, state_after=state,
                       leg_before=old_leg+1, leg_after=leg+1, error=error, width=camera.getWidth(),
                       commands=(left, right), predictions=predictions, inference_ms=inference_ms, suppressed=suppressed)
            if state in ('fault', 'done'):
                break
    finally:
        restart_requested = remote is not None and remote.snapshot()["mode"] == "restart"
        if remote is not None:
            remote.close()
        for wheel in wheels:
            wheel.setVelocity(0.)
        if sys.exc_info()[0] is not None:
            state, fault_reason = 'fault', f'controller_exception: {sys.exc_info()[1]}'
        elif state not in ('done', 'fault'):
            state = 'interrupted'
        report = log.finish(now=robot.getTime(), endpoint=state, events=events, stop_counts=stop_counts,
                            timed_frames=len(timings), median_inference_ms=float(np.median(timings)) if timings else None,
                            fault_reason=fault_reason)
        report['lap'] = lap
        log.summary_path.write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
        if os.environ.get('WEBOTS_COURSE_REPORT'):
            Path(os.environ['WEBOTS_COURSE_REPORT']).write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(f'Closed-lap endpoint: {state}, turns={len(completed_turns)}/{route["corner_count"]}, stops_per_leg={stop_counts}', flush=True)
        print('Lap verification:', json.dumps(lap), flush=True)
    if restart_requested:
        robot.worldReload()
        return
    robot.step(dt)
    if os.environ.get('WEBOTS_COURSE_BATCH') == '1':
        robot.simulationQuit(0 if state == 'done' else 1)


if __name__ == '__main__':
    drive()
