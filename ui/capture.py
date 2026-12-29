#!/usr/bin/env python3
"""Capture preview screenshots of the built React dashboard with headless Chrome (CDP).

Writes only ``dashboard-*.png`` files into the preview directory:
  Dark mode (9):
    dashboard-overview.png, dashboard-leaderboard.png, dashboard-equity-vs-spy.png,
    dashboard-drawdowns.png, dashboard-projections-2027.png, dashboard-failed-strategies.png,
    dashboard-signals.png,
    dashboard-full-page.png, dashboard-mobile.png
  Light mode (2):
    dashboard-overview-light.png, dashboard-mobile-light.png

    /workspace/quant-env/bin/python ui/capture.py
    /workspace/quant-env/bin/python ui/build.py --screenshots   # build + capture
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import functools
import http.server
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import websockets

UI_DIR = Path(__file__).resolve().parent
SECTIONS = [
    ("overview", "dashboard-overview.png"),
    ("leaderboard", "dashboard-leaderboard.png"),
    ("equity", "dashboard-equity-vs-spy.png"),
    ("drawdowns", "dashboard-drawdowns.png"),
    ("projections", "dashboard-projections-2027.png"),
    ("failed", "dashboard-failed-strategies.png"),
    ("signals", "dashboard-signals.png"),
]


def find_chrome() -> str:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    sys.exit("No Chrome/Chromium binary found.")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


def start_static_server(dist_dir: Path) -> tuple[http.server.ThreadingHTTPServer, str]:
    port = free_port()
    handler = functools.partial(QuietHandler, directory=str(dist_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


class CDP:
    def __init__(self, ws, allowed_origin: str):
        self.ws = ws
        self.allowed_origin = allowed_origin
        self.i = 0
        self.errors: list[str] = []

    async def call(self, method: str, **params):
        self.i += 1
        mid = self.i
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("method") == "Runtime.exceptionThrown":
                self.errors.append(json.dumps(msg["params"])[:500])
            if msg.get("method") == "Runtime.consoleAPICalled" and msg["params"].get("type") in ("error", "warning"):
                self.errors.append(json.dumps(msg["params"].get("args"))[:500])
            if msg.get("method") == "Log.entryAdded" and msg["params"]["entry"].get("level") in ("error", "warning"):
                self.errors.append(json.dumps(msg["params"]["entry"])[:500])
            if msg.get("method") == "Network.loadingFailed":
                self.errors.append("network: " + json.dumps(msg["params"])[:500])
            if msg.get("method") == "Network.requestWillBeSent":
                requested = msg["params"]["request"]["url"]
                if requested.startswith(("http://", "https://")) and not requested.startswith(self.allowed_origin):
                    self.errors.append("unexpected external request: " + requested)
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    async def js(self, expr: str):
        r = await self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"browser evaluation failed: {r['exceptionDetails']}")
        return r.get("result", {}).get("value")


async def shoot(cdp: CDP, path: Path, clip: dict | None = None) -> None:
    params = {"format": "png", "captureBeyondViewport": True}
    if clip:
        params["clip"] = clip
    res = await cdp.call("Page.captureScreenshot", **params)
    assert path.name.startswith("dashboard-"), path
    path.write_bytes(base64.b64decode(res["data"]))
    print(f"[ui] screenshot {path}", file=sys.stderr)


async def viewport(cdp: CDP, w: int, h: int, scale: float) -> None:
    await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=scale, mobile=w < 600)


async def run(dist: Path, out: Path, scale: float) -> int:
    out.mkdir(parents=True, exist_ok=True)
    server, origin = start_static_server(dist)
    cdp_port = free_port()
    profile = tempfile.mkdtemp(prefix="cq-chrome-")
    proc = subprocess.Popen(
        [
            find_chrome(),
            "--headless=new",
            f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={profile}",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            "--disable-gpu",
            "--no-sandbox",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        ws_url = None
        for _ in range(100):
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2).read())
                pages = [t for t in targets if t.get("type") == "page"]
                if pages:
                    ws_url = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.2)
        if not ws_url:
            sys.exit("Chrome did not start.")

        async with websockets.connect(ws_url, max_size=200 * 1024 * 1024) as ws:
            cdp = CDP(ws, origin)
            await cdp.call("Page.enable")
            await cdp.call("Runtime.enable")
            await cdp.call("Log.enable")
            await cdp.call("Network.enable")

            async def load(w: int, h: int, theme: str) -> None:
                await viewport(cdp, w, h, scale)
                await cdp.call(
                    "Emulation.setEmulatedMedia",
                    features=[{"name": "prefers-color-scheme", "value": theme}],
                )
                await cdp.call("Page.navigate", url=f"{origin}/")
                for _ in range(100):
                    if await cdp.js("window.__dashboardReady === true"):
                        break
                    await asyncio.sleep(0.1)
                else:
                    raise RuntimeError(f"dashboard did not initialize at {w}px ({theme})")
                await cdp.js(f"localStorage.setItem('cq-theme', {json.dumps(theme)});")
                await cdp.call("Page.reload", ignoreCache=False)
                for _ in range(100):
                    if await cdp.js("window.__dashboardReady === true"):
                        break
                    await asyncio.sleep(0.1)
                actual = await cdp.js("document.documentElement.dataset.theme")
                if actual != theme:
                    cdp.errors.append(f"expected theme {theme!r}, got {actual!r}")
                overflow = await cdp.js("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                if overflow > 0:
                    cdp.errors.append(f"horizontal overflow of {overflow}px at {w}px ({theme})")
                await cdp.js("document.fonts && document.fonts.ready")
                await asyncio.sleep(0.4)

            async def capture_section(sid: str, fname: str) -> None:
                rect = await cdp.js(
                    "(() => { const s = document.getElementById("
                    + json.dumps(sid)
                    + "); const r = s.getBoundingClientRect();"
                    + " return {x: 0, y: r.top + window.scrollY, w: document.documentElement.clientWidth, h: r.height}; })()"
                )
                top = 0 if sid == "overview" else max(0, rect["y"] - 12)
                await shoot(
                    cdp,
                    out / fname,
                    {"x": 0, "y": top, "width": rect["w"], "height": rect["h"] + (rect["y"] - top) + 24, "scale": 1},
                )

            # Dark mode: 7 desktop sections + full page + mobile
            await load(1440, 900, "dark")
            for sid, fname in SECTIONS:
                await capture_section(sid, fname)

            size = await cdp.js("({w: document.documentElement.clientWidth, h: document.documentElement.scrollHeight})")
            await shoot(
                cdp,
                out / "dashboard-full-page.png",
                {"x": 0, "y": 0, "width": size["w"], "height": size["h"], "scale": 1},
            )

            await load(390, 844, "dark")
            size = await cdp.js("({w: document.documentElement.clientWidth, h: document.documentElement.scrollHeight})")
            await shoot(
                cdp,
                out / "dashboard-mobile.png",
                {"x": 0, "y": 0, "width": size["w"], "height": size["h"], "scale": 1},
            )

            # Light mode: desktop overview + mobile full page
            await load(1440, 900, "light")
            await capture_section("overview", "dashboard-overview-light.png")

            await load(390, 844, "light")
            size = await cdp.js("({w: document.documentElement.clientWidth, h: document.documentElement.scrollHeight})")
            await shoot(
                cdp,
                out / "dashboard-mobile-light.png",
                {"x": 0, "y": 0, "width": size["w"], "height": size["h"], "scale": 1},
            )

            if cdp.errors:
                print("[ui] page errors:\n  " + "\n  ".join(cdp.errors), file=sys.stderr)
                return 1
            print("[ui] no page errors (11 screenshots captured: 9 dark + 2 light)", file=sys.stderr)
    finally:
        server.shutdown()
        server.server_close()
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dist", default=str(UI_DIR / "dist"))
    ap.add_argument("--out", default="/workspace/council-quant-preview")
    ap.add_argument("--scale", type=float, default=2.0, help="device scale factor (default 2 for crisp PNGs)")
    a = ap.parse_args()
    dist = Path(a.dist)
    if not (dist / "index.html").exists():
        sys.exit(f"{dist / 'index.html'} not found; run ui/build.py first.")
    return asyncio.run(run(dist, Path(a.out), a.scale))


if __name__ == "__main__":
    raise SystemExit(main())
