import os
import socket
import subprocess
import sys
import time

import httpx
import pytest


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="module")
def live_server():
    last_error = None
    for _ in range(3):  # retry on free-port race
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "app.main:app",
                "--host", "127.0.0.1", "--port", str(port),
                "--log-level", "warning",
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        deadline = time.time() + 10
        started = False
        while time.time() < deadline:
            try:
                httpx.get(f"{base}/products", timeout=0.5, trust_env=False)
                started = True
                break
            except Exception as e:
                last_error = e
                time.sleep(0.1)
        if started:
            try:
                yield base
            finally:
                proc.terminate()
                proc.wait(timeout=5)
            return
        proc.kill()
        proc.wait(timeout=5)
    pytest.fail(f"uvicorn did not become reachable after 3 attempts: {last_error}")


@pytest.mark.skipif(
    os.environ.get("SKIP_LIVE", "0") == "1",
    reason="SKIP_LIVE=1 set; skipping live TCP smoke test",
)
def test_live_smoke_checkout_over_tcp(live_server):
    # trust_env=False → never routes localhost through HTTP_PROXY
    r = httpx.post(
        f"{live_server}/checkout",
        json={
            "idempotency_key": "live-1",
            "items": [{"product_id": "p1", "quantity": 2}],
        },
        timeout=5, trust_env=False,
    )
    assert r.status_code == 201

    products = {
        p["id"]: p
        for p in httpx.get(f"{live_server}/products", timeout=5, trust_env=False).json()
    }
    assert products["p1"]["stock"] == 8

    r2 = httpx.post(
        f"{live_server}/checkout",
        json={
            "idempotency_key": "live-1",
            "items": [{"product_id": "p1", "quantity": 2}],
        },
        timeout=5, trust_env=False,
    )
    assert r2.status_code == 200
    assert r2.json()["id"] == r.json()["id"]