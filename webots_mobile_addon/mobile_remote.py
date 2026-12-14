"""Local Wi-Fi commands for Webots. No Webots API is called by HTTP threads."""
import json
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


def wheels_from_tilt(pitch, roll):
    def scale(value):
        return 0.0 if abs(value) < 6 else max(-1., min(1., value / 25.))
    # Pitch/roll are offsets from the phone's calibrated neutral position.
    forward, steering = -scale(pitch), scale(roll)
    left, right = 2.0 * forward + 1.5 * steering, 2.0 * forward - 1.5 * steering
    return max(-3., min(3., left)), max(-3., min(3., right))


class RemoteControl:
    def __init__(self, port=8765):
        self.lock = threading.Lock()
        self.mode = 'auto'
        self.pitch = self.roll = 0.
        self.updated = 0.
        self.closed = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, code, data):
                payload = json.dumps(data).encode()
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                request = urlsplit(self.path)
                query = parse_qs(request.query)
                try:
                    if request.path == '/status':
                        pass
                    elif request.path == '/manual':
                        pitch = float(query.get('pitch', ['0'])[0])
                        roll = float(query.get('roll', ['0'])[0])
                        if not all(math.isfinite(x) and abs(x) <= 360 for x in (pitch, roll)):
                            raise ValueError('Tilt must be finite degrees within +/-360')
                        with outer.lock:
                            # A requested restart is latched until the controller handles it.
                            if outer.mode != 'restart':
                                outer.mode, outer.pitch, outer.roll = 'manual', pitch, roll
                                outer.updated = time.monotonic()
                    elif request.path == '/stop':
                        with outer.lock:
                            outer.mode, outer.pitch, outer.roll = 'stop', 0., 0.
                    elif request.path == '/auto':
                        with outer.lock:
                            outer.mode = 'restart'
                    else:
                        self.reply(404, {'error': 'Use /status, /manual, /stop or /auto'})
                        return
                    self.reply(200, outer.snapshot())
                except (ValueError, OverflowError) as error:
                    self.reply(400, {'error': str(error)})
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(('0.0.0.0', port), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        print(f'Mobile interface listening on port {port}. Use this Mac Wi-Fi IP on the phone.', flush=True)

    def snapshot(self):
        with self.lock:
            age = time.monotonic() - self.updated
            timed_out = self.mode == 'manual' and age > .8
            mode = 'manual_timeout' if timed_out else self.mode
            commands = wheels_from_tilt(self.pitch, self.roll) if mode == 'manual' else (0., 0.)
            return dict(mode=mode, left=commands[0], right=commands[1], watchdog_s=.8)

    def close(self):
        if not self.closed:
            self.closed = True
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=2)
