"""Calibrated route geometry and independent finish checks (no wheel control)."""
import math


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def prepare_route(config):
    start = config['start_xy_m']
    corners = config['corners_xy_m']
    if len(corners) < 4:
        raise ValueError('A closed course needs at least four corners')
    points = [start, *corners, start]
    if any(len(p) != 2 or not all(math.isfinite(v) for v in p) for p in points):
        raise ValueError('Route points must be finite XY pairs')
    lengths, headings = [], []
    for a, b in zip(points, points[1:]):
        dx, dy = b[0]-a[0], b[1]-a[1]
        if (abs(dx) < 1e-9) == (abs(dy) < 1e-9):
            raise ValueError('Route legs must be nonzero and axis-aligned')
        length = math.hypot(dx, dy)
        if length < .55:
            raise ValueError('Route legs need at least 0.55 m clearance')
        lengths.append(length)
        headings.append(math.atan2(dy, dx))
    turns = []
    for before, after in zip(headings, headings[1:]):
        angle = wrap(after-before)
        if not math.isclose(abs(angle), math.pi/2, abs_tol=1e-8):
            raise ValueError('Each marked corner must be a right-angle turn')
        turns.append('left' if angle > 0 else 'right')
    if abs(wrap(headings[-1]-headings[0])) > 1e-8:
        raise ValueError('Finish must share the starting heading')
    if config['expected_turns'] != turns:
        raise ValueError('Expected signs disagree with route geometry')
    return dict(points=points, lengths=lengths, headings=headings, turns=turns,
                total_length_m=sum(lengths), corner_count=len(corners))


def finish_check(route, config, position, heading, completed_turns, stop_counts, measured_distance):
    position_error = math.hypot(position[0]-route['points'][0][0], position[1]-route['points'][0][1])
    heading_error = abs(wrap(heading-route['headings'][0]))
    checks = dict(
        all_expected_turns=completed_turns == route['turns'],
        one_stop_each_approach=stop_counts == [1]*route['corner_count']+[0],
        returned_to_start=position_error <= config['finish_position_tolerance_m'],
        returned_to_heading=heading_error <= math.radians(config['finish_heading_tolerance_deg']),
        sufficient_measured_travel=measured_distance >= .9*route['total_length_m'],
    )
    return dict(completed=all(checks.values()), checks=checks, position_error_m=position_error,
                heading_error_deg=math.degrees(heading_error), measured_distance_xy_m=measured_distance,
                nominal_distance_m=route['total_length_m'], corners_completed=len(completed_turns),
                final_xy_m=list(position[:2]), final_heading_rad=float(heading),
                verification='Supervisor XY position and heading plus ordered CNN-selected turn/stop events; pose does not steer.')
