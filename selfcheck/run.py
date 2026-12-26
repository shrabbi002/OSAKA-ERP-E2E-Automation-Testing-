"""Runs the suite against the local stub:  python -m selfcheck.run [--broken] [pytest args]

Output goes to selfcheck/output/, never to reports/, so it cannot mix with real results.
"""
import os
import subprocess
import sys
import threading

from selfcheck.stub_app import serve

args = sys.argv[1:]
broken = "--broken" in args
args = [a for a in args if a != "--broken"]
server = serve(broken)
threading.Thread(target=server.serve_forever, daemon=True).start()
env = {**os.environ, "BASE_URL": f"http://127.0.0.1:{server.server_port}", "ENVIRONMENT": "STUB",
       "OSAKA_USER": "stub", "OSAKA_PASS": "stub", "OSAKA_ROLE": "Stub user", "LOGIN_PATH": "/", "HEADLESS": "true",
       "LIVE_HOSTS": "", "APP_VERSION": "stub", "TIMEOUT": "5",
       "REPORTS_DIR": f"selfcheck/output/{'broken' if broken else 'healthy'}"}
sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", *args], env=env))
