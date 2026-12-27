"""Start a private worker, verify the built client, always reap this exact child."""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
url = f"http://127.0.0.1:{port}"
child = subprocess.Popen(
    ["./start.sh"], cwd=root, env={**os.environ, "PORT": str(port)}
)
print("Worker", child.pid, port, flush=True)
try:
    for _ in range(180):
        if child.poll() is not None:
            raise RuntimeError("Worker failed")
        try:
            with urllib.request.urlopen(url + "/api/cases", timeout=2) as r:
                if r.status == 200:
                    break
        except OSError:
            time.sleep(0.2)
    else:
        raise TimeoutError("Server not ready")
    for job in sys.argv[1:] or ["check_browser.py", "benchmark.py"]:
        subprocess.run([sys.executable, job, url], cwd=root, check=True)
finally:
    if child.poll() is None:
        child.terminate()
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", port)) != 0
    print("Reaped", child.pid, "port closed", port, flush=True)
