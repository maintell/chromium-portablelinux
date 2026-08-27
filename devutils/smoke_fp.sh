#!/usr/bin/env bash
# ponytail: minimal linux smoke - bash+curl+python3 stdlib only, 4-key headless probe; no external deps, chrome must be built
set -euo pipefail
PORT=9440
CONFIG_DATA=""
CONFIG_PATH=""
CHROME=""
HEADLESS="1"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --config-data) CONFIG_DATA="$2"; shift 2;;
    --config-path) CONFIG_PATH="$2"; shift 2;;
    --port) PORT="$2"; shift 2;;
    --chrome-path) CHROME="$2"; shift 2;;
    --headless) HEADLESS="$2"; shift 2;;
    --no-headless) HEADLESS="0"; shift;;
    --help|-h) echo "Usage: $0 [--config-data JSON] [--config-path FILE] [--port 9440] [--chrome-path PATH]"; exit 0;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -z "$CHROME" ]]; then
  CHROME="$SCRIPT_DIR/build/src/out/Default/chrome"
fi
if [[ ! -x "$CHROME" ]]; then
  echo "chrome not found: $CHROME (build first) — smoke requires compiled chrome" >&2
  exit 2
fi
if [[ -n "$CONFIG_PATH" ]]; then
  CONFIG_DATA="$(cat "$CONFIG_PATH")"
fi
if [[ -z "$CONFIG_DATA" ]]; then
  echo "Provide --config-data or --config-path" >&2
  exit 2
fi

PROFILE="$SCRIPT_DIR/build/profiles/fp_smoke_$PORT"
LOGDIR="$SCRIPT_DIR/build/logs"
mkdir -p "$LOGDIR" "$PROFILE"
PROBE="$LOGDIR/smoke_probe_$PORT.html"
cat > "$PROBE" <<'HTML'
<!DOCTYPE html><html><body><script>
(async()=>{
  try{
    const r={};
    r.hardware_concurrency=navigator.hardwareConcurrency;
    r.device_memory=navigator.deviceMemory;
    r.screen_width=screen.width;
    r.screen_height=screen.height;
    document.title=JSON.stringify(r);
  }catch(e){document.title="ERR:"+e.message}
})();
</script></body></html>
HTML

HEADLESS_ARG="--headless=new"
if [[ "$HEADLESS" == "0" ]]; then HEADLESS_ARG=""; fi

echo "launch chrome headless port $PORT profile $PROFILE"
# ponytail: chrome logs to file, no bat hack needed on linux
FP_CONFIG_DATA="$CONFIG_DATA" nohup "$CHROME" $HEADLESS_ARG --no-sandbox --no-first-run --disable-gpu --remote-debugging-port="$PORT" --user-data-dir="$PROFILE" --use-fake-device-for-media-stream --use-fake-ui-for-media-stream about:blank > "$LOGDIR/smoke_chrome_$PORT.log" 2>&1 &
CHROME_PID=$!
trap 'kill $CHROME_PID 2>/dev/null || true; rm -rf "$PROFILE" 2>/dev/null || true' EXIT

# wait for devtools
READY=0
for i in $(seq 1 30); do
  sleep 1
  if curl -s "http://127.0.0.1:$PORT/json" >/dev/null 2>&1; then READY=1; break; fi
done
if [[ $READY -ne 1 ]]; then echo "chrome did not become ready on port $PORT" >&2; cat "$LOGDIR/smoke_chrome_$PORT.log" | tail -n 50; exit 2; fi

WS_URL=$(curl -s "http://127.0.0.1:$PORT/json" | python3 -c "import json,sys; d=json.load(sys.stdin); p=[x for x in d if x.get('type')=='page']; print(p[0]['webSocketDebuggerUrl'] if p else '')")
if [[ -z "$WS_URL" ]]; then echo "no page target" >&2; exit 2; fi
echo "ws $WS_URL"

# ponytail: pure stdlib websocket client (no pip) — minimal RFC6455
python3 - "$WS_URL" "$PROBE" "$CONFIG_DATA" "$PORT" <<'PY'
import sys, json, socket, hashlib, base64, struct, urllib.parse, time, os
ws_url = sys.argv[1]
probe_file = sys.argv[2]
config_data = sys.argv[3]
try:
    cfg = json.loads(config_data)
except: cfg = {}
u = urllib.parse.urlparse(ws_url)
host = u.hostname or "127.0.0.1"
port = u.port or 80
path = u.path
if u.query: path += "?" + u.query
# handshake
import random
key = base64.b64encode(os.urandom(16)).decode()
s = socket.create_connection((host, port), timeout=5)
s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
resp = s.recv(4096)
if b"101" not in resp:
    print("websocket handshake failed", resp[:500], file=sys.stderr); sys.exit(2)
def ws_send(js):
    data = json.dumps(js).encode()
    # client must mask
    mask = os.urandom(4)
    hdr = bytearray()
    hdr.append(0x81)
    ln = len(data)
    if ln < 126:
        hdr.append(0x80 | ln)
    elif ln < 65536:
        hdr.append(0x80 | 126); hdr.extend(struct.pack("!H", ln))
    else:
        hdr.append(0x80 | 127); hdr.extend(struct.pack("!Q", ln))
    hdr.extend(mask)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    s.sendall(hdr + masked)
def ws_recv():
    # minimal frame parser (server unmasked, may be fragmented but single frame expected)
    h = s.recv(2)
    if len(h) < 2: return None
    fin = h[0] & 0x80; opcode = h[0] & 0x0F; masked = h[1] & 0x80; ln = h[1] & 0x7F
    if ln == 126:
        ln = struct.unpack("!H", s.recv(2))[0]
    elif ln == 127:
        ln = struct.unpack("!Q", s.recv(8))[0]
    if masked:
        mask = s.recv(4)
    payload = b""
    while len(payload) < ln:
        payload += s.recv(ln - len(payload))
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    if opcode == 0x8:
        return None
    return json.loads(payload.decode())
import pathlib
probe_url = pathlib.Path(probe_file).as_uri()
# navigate
nid = 1
ws_send({"id": nid, "method": "Page.navigate", "params": {"url": probe_url}})
deadline = time.time() + 20
while time.time() < deadline:
    m = ws_recv()
    if m and m.get("id") == nid:
        break
# poll title
result = ""
for _ in range(10):
    eid = 100 + _
    ws_send({"id": eid, "method": "Runtime.evaluate", "params": {"expression": "document.title", "returnByValue": True}})
    deadline = time.time() + 8
    while time.time() < deadline:
        m = ws_recv()
        if m and m.get("id") == eid:
            try:
                result = m["result"]["result"]["value"]
            except: result = ""
            break
    if result and result != "": break
    time.sleep(0.7)
# compare 4 keys
if not result or result.startswith("ERR"):
    print(f"probe failed: {result}", file=sys.stderr); sys.exit(2)
try:
    actual = json.loads(result)
except: print(f"probe not json: {result}", file=sys.stderr); sys.exit(2)
fail=0; ok=0
for k, expected in cfg.items():
    if k not in actual:
        print(f"SKIP  {k} (not in 4-key probe, full smoke needs browser with full fp patch)")
        continue
    got = actual[k]
    if str(got) == str(expected):
        print(f"PASS  {k}: {got}")
        ok+=1
    else:
        print(f"FAIL  {k}: expected {expected} got {got}")
        fail+=1
# also check fixed 4 keys even if not in config
for k in ["hardware_concurrency","screen_width","screen_height","device_memory"]:
    if k in actual:
        print(f"INFO  {k}={actual[k]}")
if fail:
    print(f"SMOKE FAIL: {fail} failed, {ok} passed", file=sys.stderr); sys.exit(1)
print(f"SMOKE PASS: {ok} checked, probe 4 keys ok (full 56-key needs complete patch + recompiled chrome)")
s.close()
PY
echo "smoke done"
