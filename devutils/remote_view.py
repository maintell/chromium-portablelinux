#!/usr/bin/env python3
"""remote_view.py — 远程查看 headless chrome 渲染结果 (CDP Page.captureScreenshot)

ponytail: minimal — pure stdlib (http.server + raw websocket), no deps.
Usage:
  remote_view.py [--url URL] [--port 8080] [--cdp-port 9222] [--chrome-path PATH] [--config-data JSON]
Then open http://<host>:<port>/ in any browser to see the live rendering.
Endpoints:
  /        HTML viewer (auto-refresh <img>)
  /shot    fresh screenshot PNG (CDP Page.captureScreenshot)
  /info    page title/url JSON
"""

import argparse
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VIEWER_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>remote view</title>
<style>body{margin:0;background:#111;color:#eee;font-family:monospace}img{width:100%;display:block}
#bar{position:fixed;top:0;left:0;right:0;background:#000a;padding:6px 12px;font-size:12px;z-index:9}
#bar a{color:#7cf}</style></head><body>
<div id="bar"><a href="/">refresh</a> <span id="info"></span></div>
<img id="shot" src="/shot">
<script>
const img=document.getElementById('shot'),info=document.getElementById('info');
async function tick(){
  const t=Date.now();
  img.src='/shot?t='+t;
  try{const r=await fetch('/info?t='+t);const d=await r.json();info.textContent=d.title+' — '+d.url;}catch(e){}
}
setInterval(tick, 2000); tick();
</script></body></html>"""


def ws_connect(ws_url, timeout=10):
    u = urllib.parse.urlparse(ws_url)
    host, port = u.hostname or "127.0.0.1", u.port or 80
    path = u.path + (("?" + u.query) if u.query else "")
    key = base64.b64encode(os.urandom(16)).decode()
    s = socket.create_connection((host, port), timeout=timeout)
    s.sendall(
        f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
        f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
    )
    resp = s.recv(4096)
    if b"101" not in resp:
        raise RuntimeError(f"ws handshake failed: {resp[:200]}")
    return s


def ws_send(s, js):
    data = json.dumps(js).encode()
    mask = os.urandom(4)
    hdr = bytearray([0x81])
    ln = len(data)
    if ln < 126:
        hdr.append(0x80 | ln)
    elif ln < 65536:
        hdr.append(0x80 | 126)
        hdr.extend(struct.pack("!H", ln))
    else:
        hdr.append(0x80 | 127)
        hdr.extend(struct.pack("!Q", ln))
    hdr.extend(mask)
    s.sendall(hdr + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def ws_recv(s):
    h = s.recv(2)
    if len(h) < 2:
        return None
    opcode, masked, ln = h[0] & 0x0F, h[1] & 0x80, h[1] & 0x7F
    if ln == 126:
        ln = struct.unpack("!H", s.recv(2))[0]
    elif ln == 127:
        ln = struct.unpack("!Q", s.recv(8))[0]
    mask = s.recv(4) if masked else None
    payload = b""
    while len(payload) < ln:
        payload += s.recv(ln - len(payload))
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    if opcode == 0x8:
        return None
    return json.loads(payload.decode())


def cdp_call(s, method, params=None, timeout=15):
    mid = int(time.time() * 1000) % 1000000
    ws_send(s, {"id": mid, "method": method, "params": params or {}})
    deadline = time.time() + timeout
    while time.time() < deadline:
        m = ws_recv(s)
        if m and m.get("id") == mid:
            if "error" in m:
                raise RuntimeError(f"{method}: {m['error']}")
            return m.get("result", {})
    raise TimeoutError(method)


def get_page_ws(cdp_port):
    for _ in range(30):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2) as r:
                targets = json.load(r)
            pages = [t for t in targets if t.get("type") == "page"]
            if pages:
                return pages[0]["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError(f"chrome CDP not ready on {cdp_port}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="about:blank")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--chrome-path", default="build/src/out/Default/chrome")
    ap.add_argument("--config-data", default="")
    ap.add_argument("--headless", default="1")
    args = ap.parse_args()

    chrome = args.chrome_path
    if not os.path.exists(chrome):
        sys.exit(f"chrome not found: {chrome}")
    profile = f"/tmp/remote_view_{args.cdp_port}"
    os.makedirs(profile, exist_ok=True)
    headless_arg = "--headless=new" if args.headless == "1" else ""
    env = dict(os.environ)
    if args.config_data:
        env["FP_CONFIG_DATA"] = args.config_data
    chrome_log = open(f"/tmp/remote_view_chrome_{args.cdp_port}.log", "w")
    proc = subprocess.Popen(
        [chrome, headless_arg, "--no-sandbox", "--disable-zygote", "--no-first-run",
         "--disable-gpu", "--disable-dev-shm-usage",
         "--disable-gpu-compositing", "--disable-software-rasterizer",
         "--in-process-gpu",
         f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
         "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", args.url],
        stdout=chrome_log, stderr=chrome_log, env=env,
        start_new_session=True)  # setsid: survive SSH session teardown
    ws_url = get_page_ws(args.cdp_port)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            path = urllib.parse.urlparse(self.path).path
            if path == "/":
                body = VIEWER_HTML.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(body)
            elif path == "/shot":
                try:
                    s = ws_connect(ws_url)
                    try:
                        r = cdp_call(s, "Page.captureScreenshot", {"format": "png"})
                        png = base64.b64decode(r["data"])
                    finally:
                        s.close()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(png)
                except Exception as e:
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(str(e).encode())
            elif path == "/info":
                try:
                    s = ws_connect(ws_url)
                    try:
                        r = cdp_call(s, "Runtime.evaluate",
                                     {"expression": "JSON.stringify({title:document.title,url:location.href})",
                                      "returnByValue": True})
                        val = json.loads(r["result"]["value"])
                    finally:
                        s.close()
                    body = json.dumps(val).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)
                except Exception as e:
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(str(e).encode())
            else:
                self.send_response(404)
                self.end_headers()

    print(f"remote view: http://127.0.0.1:{args.port}/  (chrome cdp :{args.cdp_port})")
    try:
        ThreadingHTTPServer(("0.0.0.0", args.port), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()