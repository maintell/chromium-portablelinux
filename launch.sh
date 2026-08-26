#!/usr/bin/env bash
# ponytail: minimal linux launch - bash stdlib only, 8 args, FP_CONFIG* env, no-sandbox default; reuse ps1 flow without bat quoting hack
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CHROME="$SCRIPT_DIR/build/src/out/Default/chrome"

PROFILE_DIR=""
FP_CONFIG=""
FP_CONFIG_DATA=""
PROXY=""
USER_AGENT=""
LANG_VAL="zh-CN"
WINDOW_SIZE="1366,768"
DEBUG_PORT="0"
EXTRA_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile-dir) PROFILE_DIR="$2"; shift 2;;
    --fp-config) FP_CONFIG="$2"; shift 2;;
    --fp-config-data) FP_CONFIG_DATA="$2"; shift 2;;
    --proxy) PROXY="$2"; shift 2;;
    --user-agent) USER_AGENT="$2"; shift 2;;
    --lang) LANG_VAL="$2"; shift 2;;
    --window-size) WINDOW_SIZE="$2"; shift 2;;
    --remote-debugging-port) DEBUG_PORT="$2"; shift 2;;
    --help|-h) echo "Usage: $0 [--profile-dir DIR] [--fp-config FILE] [--fp-config-data JSON] [--proxy socks5://...] [--user-agent UA] [--lang LANG] [--window-size WxH] [--remote-debugging-port PORT] [URL]"; exit 0;;
    --) shift; EXTRA_ARGS+=("$@"); break;;
    --*) echo "unknown option: $1" >&2; exit 2;;
    *) EXTRA_ARGS+=("$1"); shift;;
  esac
done

if [[ ! -x "$CHROME" ]]; then
  echo "chrome not found: $CHROME (build first)" >&2
  exit 2
fi

if [[ -z "$PROFILE_DIR" ]]; then
  PROFILE_DIR="$SCRIPT_DIR/build/profiles/fp_$(date +%Y%m%d_%H%M%S)"
fi
mkdir -p "$PROFILE_DIR"

ARGS=()
ARGS+=(--no-sandbox)
ARGS+=(--disable-gpu)
ARGS+=(--no-first-run)
ARGS+=(--disable-blink-features=AutomationControlled)
ARGS+=("--user-data-dir=$PROFILE_DIR")
ARGS+=("--lang=$LANG_VAL")
ARGS+=("--accept-lang=$LANG_VAL")
ARGS+=("--window-size=$WINDOW_SIZE")
if [[ -n "$USER_AGENT" ]]; then
  ARGS+=("--user-agent=$USER_AGENT")
fi
if [[ "$DEBUG_PORT" != "0" && -n "$DEBUG_PORT" ]]; then
  ARGS+=("--remote-debugging-port=$DEBUG_PORT")
fi
if [[ -n "$PROXY" ]]; then
  ARGS+=("--proxy-server=$PROXY")
fi
for a in "${EXTRA_ARGS[@]}"; do ARGS+=("$a"); done

export FP_CONFIG
export FP_CONFIG_DATA
if [[ -n "$FP_CONFIG" ]]; then
  echo "FP_CONFIG=$FP_CONFIG"
fi
if [[ -n "$FP_CONFIG_DATA" ]]; then
  echo "FP_CONFIG_DATA set (${#FP_CONFIG_DATA} bytes)"
fi
echo "Profile: $PROFILE_DIR"
echo "Chrome : $CHROME ${ARGS[*]}"

# ponytail: exec replaces shell; env already exported
exec env FP_CONFIG="$FP_CONFIG" FP_CONFIG_DATA="$FP_CONFIG_DATA" "$CHROME" "${ARGS[@]}"
