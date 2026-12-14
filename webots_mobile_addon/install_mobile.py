"""Run from the extracted webots_mobile_addon folder inside your project.
Creates a new world/controller; does not edit existing project files.
"""
import ast
import importlib.util
import json
from pathlib import Path
import shutil

BUNDLE = Path(__file__).resolve().parent
ROOT = BUNDLE.parent
SOURCE = ROOT / 'controllers/closed_lap/closed_lap.py'
DEST = ROOT / 'controllers/mobile_closed_lap'
WORLD = ROOT / 'worlds/mobile_closed_lap.wbt'
if not SOURCE.is_file():
    raise SystemExit('Put webots_mobile_addon INSIDE the project root, next to controllers and worlds.')
if DEST.exists() or WORLD.exists():
    raise SystemExit('Mobile files already exist. Keep them, or rename that world/controller before installing again.')

source = SOURCE.read_text(encoding='utf-8')
def replace_once(old, new):
    global source
    if source.count(old) != 1:
        raise SystemExit('Controller layout changed. No files written. Missing unique anchor: ' + repr(old))
    source = source.replace(old, new, 1)

replace_once('from route import prepare_route, finish_check',
             "sys.path.insert(0, str(HERE.parent / 'closed_lap'))\nfrom route import prepare_route, finish_check\nfrom mobile_remote import RemoteControl")
replace_once("course='closed_lap',", "course='closed_lap_mobile_demo', mobile_override_used=False, mobile_helper_sha256=file_hash(HERE/'mobile_remote.py'),")
replace_once("    try:\n        while robot.step(dt) != -1:\n            now = robot.getTime()",
'''    remote = None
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
                continue''')
replace_once('    finally:\n        for wheel in wheels:',
             '    finally:\n        restart_requested = remote is not None and remote.snapshot()["mode"] == "restart"\n        if remote is not None:\n            remote.close()\n        for wheel in wheels:')
replace_once('    robot.step(dt)\n    if os.environ.get',
             '    if restart_requested:\n        robot.worldReload()\n        return\n    robot.step(dt)\n    if os.environ.get')
ast.parse(source)

spec = importlib.util.spec_from_file_location('mobile_course_builder', ROOT/'scripts/build_closed_lap_world.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
config = json.loads((ROOT/'worlds/closed_lap_route.json').read_text(encoding='utf-8'))
world, route, boards = builder.build(config)
if world.count('controller "closed_lap"') != 1:
    raise SystemExit('Unexpected generated world controller. No files written.')
world = world.replace('controller "closed_lap"', 'controller "mobile_closed_lap"', 1)
DEST.mkdir()
(DEST/'mobile_closed_lap.py').write_text(source, encoding='utf-8')
shutil.copy2(BUNDLE/'mobile_remote.py', DEST/'mobile_remote.py')
WORLD.write_text(world, encoding='utf-8')
print('Created controllers/mobile_closed_lap/ and worlds/mobile_closed_lap.wbt')
print('Existing worlds, trained CNN and controllers were not changed.')
print('Open the NEW mobile_closed_lap.wbt in Webots, then press normal Play.')
print('Use the Companion app: Manual overrides; Stop holds; Auto reloads the saved clean starting world.')
