"""Starts both demo shops on free ports and runs the explorer on each once per test session."""
import functools
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ux-qa-autopilot" / "scripts"
EXAMPLES = ROOT / "examples"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _serve(directory: Path):
    handler = functools.partial(_QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def run_script(name: str, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        capture_output=True, text=True, timeout=timeout, cwd=ROOT,
    )


@pytest.fixture(scope="session")
def shops():
    servers = {name: _serve(EXAMPLES / f"{name}-shop") for name in ("buggy", "fixed")}
    yield {name: url for name, (_, url) in servers.items()}
    for server, _ in servers.values():
        server.shutdown()


@pytest.fixture(scope="session")
def explored(shops, tmp_path_factory):
    """Runs explore.py once on each shop; returns {name: (findings_path, findings_dict)}."""
    results = {}
    for name, url in shops.items():
        out = tmp_path_factory.mktemp(f"qa-{name}")
        proc = run_script("explore.py", url, "--out", str(out))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        path = out / "findings.json"
        results[name] = (path, json.loads(path.read_text()))
    return results


def write_flow(name: str, base_url: str, tmp_path: Path) -> Path:
    """Copies a shop's signup flow, pointed at the test server's port."""
    flow = json.loads((EXAMPLES / f"{name}-shop" / "flows" / "signup.json").read_text())
    flow["base_url"] = base_url
    path = tmp_path / f"{name}-signup.json"
    path.write_text(json.dumps(flow))
    return path
