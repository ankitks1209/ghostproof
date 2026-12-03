#!/bin/bash
# Local Gate A frontend check (LOCAL, not hosted). Run via:
#   /bin/bash -c 'source scripts/env.sh && cd "$GP_ROOT" && /bin/bash frontend/scripts/gate-a-local.sh'
# Starts the probe and `vite preview` on free loopback ports, writes a text capture, stops both.
# Bounded: every curl has --max-time, readiness polling has a deadline, a watchdog kills
# the recorded server PIDs after WATCHDOG_S seconds. Never uses a bare `wait`.
set -u
: "${GP_ROOT:?source scripts/env.sh first}"
cd "$GP_ROOT" || exit 1
OUT="$GP_ROOT/docs/feasibility/gate-a-frontend-local.txt"
LOGDIR="$(mktemp -d "$GP_ROOT/.tools/gp13-run.XXXXXX")"
WATCHDOG_S=90
CURL=(curl -s --max-time 20)

free_port() { .venv/bin/python -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()'; }
API_PORT="$(free_port)"
WEB_PORT="$(free_port)"
while [ "$WEB_PORT" = "$API_PORT" ]; do WEB_PORT="$(free_port)"; done
API="http://127.0.0.1:$API_PORT"
WEB="http://127.0.0.1:$WEB_PORT"

API_PID=""; WEB_PID=""; WD_PID=""; BUSY_CURL=""

kill_tree() { # $1 = pid: kill children, then the pid itself
  [ -n "$1" ] || return 0
  pkill -P "$1" 2>/dev/null
  kill "$1" 2>/dev/null
}
cleanup() {
  trap - EXIT INT TERM
  kill_tree "$WD_PID"; kill_tree "$BUSY_CURL"; kill_tree "$API_PID"; kill_tree "$WEB_PID"
  sleep 1
  for p in $WD_PID $BUSY_CURL $API_PID $WEB_PID; do
    if kill -0 "$p" 2>/dev/null; then pkill -9 -P "$p" 2>/dev/null; kill -9 "$p" 2>/dev/null; fi
  done
  for p in $WD_PID $BUSY_CURL $API_PID $WEB_PID; do wait "$p" 2>/dev/null; done
  for port in $API_PORT $WEB_PORT; do
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then echo "cleanup: port $port STILL LISTENING" >&2
    else echo "cleanup: port $port free" >&2; fi
  done
  rm -rf "$LOGDIR" "$GP_ROOT/frontend/dist-unset"
}
trap cleanup EXIT INT TERM

# --- builds (no servers needed) ---
(cd frontend && env -u VITE_API_BASE_URL npm run build -- --outDir dist-unset --emptyOutDir >"$LOGDIR/build-unset.log" 2>&1); UNSET_RC=$?
(cd frontend && VITE_API_BASE_URL="$API" npm run build >"$LOGDIR/build.log" 2>&1); BUILD_RC=$?
[ "$BUILD_RC" -eq 0 ] || { cat "$LOGDIR/build.log"; echo "build failed"; exit 1; }

# --- servers ---
GHOSTPROOF_ALLOWED_ORIGINS="$WEB" .venv/bin/python -m uvicorn probe.app:app \
  --host 127.0.0.1 --port "$API_PORT" --log-level warning >"$LOGDIR/uvicorn.log" 2>&1 &
API_PID=$!
(cd frontend && exec ./node_modules/.bin/vite preview --host 127.0.0.1 --port "$WEB_PORT" --strictPort >"$LOGDIR/preview.log" 2>&1) &
WEB_PID=$!
( sleep "$WATCHDOG_S"; echo "WATCHDOG fired" >&2; pkill -P "$API_PID" 2>/dev/null; kill "$API_PID" "$WEB_PID" 2>/dev/null; pkill -P "$WEB_PID" 2>/dev/null ) &
WD_PID=$!

READY=0
DEADLINE=$((SECONDS + 20))
while [ "$SECONDS" -lt "$DEADLINE" ]; do
  if "${CURL[@]}" -f "$API/health" >/dev/null && "${CURL[@]}" -f "$WEB/" >/dev/null; then READY=1; break; fi
  sleep 0.5
done
[ "$READY" -eq 1 ] || { cat "$LOGDIR"/*.log; echo "servers not ready"; exit 1; }

hdr() { echo; echo "=== $* ==="; }
{
echo "GhostProof Gate A frontend probe - LOCAL capture (not hosted)"
echo "Date (UTC): $(date -u +%FT%TZ)"
echo "Backend: probe/app.py via uvicorn $API, GHOSTPROOF_ALLOWED_ORIGINS=$WEB"
echo "Frontend: built with VITE_API_BASE_URL=$API, served by vite preview $WEB"
echo "Method: curl against the live local probe, plus the page's own fetch/format helper"
echo "  (frontend/src/probe/probeClient.ts) run under Node ($(node --version)) against the same probe."
echo "Limits: NO real browser was used. The page was not rendered or clicked. Browser CORS"
echo "  enforcement is NOT proven; only the server's CORS response headers are shown."
echo "  Node's fetch does not enforce CORS. Local loopback only; not the hosted deployment."

hdr "npm run build with VITE_API_BASE_URL=$API (exit $BUILD_RC)"
cat "$LOGDIR/build.log"

hdr "npm run build with VITE_API_BASE_URL unset (exit $UNSET_RC; built to dist-unset)"
cat "$LOGDIR/build-unset.log"
echo "-- unset-URL message present in dist-unset bundle:"
grep -o "VITE_API_BASE_URL is not set[^\`\"]*" frontend/dist-unset/assets/*.js | head -1
grep -c "$API" frontend/dist-unset/assets/*.js | sed 's/^/base-URL occurrences in unset bundle: /'

hdr "built page served by vite preview ($WEB/)"
"${CURL[@]}" -i "$WEB/" | head -20
echo
echo "-- built (URL-set) bundle contains base URL and banner text:"
A=$(ls frontend/dist/assets/*.js)
grep -o "$API" $A | sort | uniq -c
grep -o "GhostProof Gate A probe page" $A | head -1

hdr "curl GET /health"
"${CURL[@]}" -i "$API/health"
echo
hdr "curl GET /probe/info"
"${CURL[@]}" -i "$API/probe/info"
echo
hdr "curl POST /probe/pass"
"${CURL[@]}" -i -X POST "$API/probe/pass"
echo
hdr "curl POST /probe/fail"
"${CURL[@]}" -i -X POST "$API/probe/fail"
echo
hdr "curl POST /probe/timeout"
"${CURL[@]}" -i -X POST "$API/probe/timeout"
echo

hdr "busy 409: POST /probe/pass while POST /probe/timeout is running"
"${CURL[@]}" -X POST "$API/probe/timeout" -o "$LOGDIR/busy-bg.out" &
BUSY_CURL=$!
sleep 1
"${CURL[@]}" -i -X POST "$API/probe/pass"
echo
wait "$BUSY_CURL"; echo "background timeout curl exit: $?"
BUSY_CURL=""

hdr "CORS allowed origin ($WEB): plain GET /health"
"${CURL[@]}" -i "$API/health" -H "Origin: $WEB"
echo
hdr "CORS allowed origin ($WEB): preflight OPTIONS /probe/pass"
"${CURL[@]}" -i -X OPTIONS "$API/probe/pass" -H "Origin: $WEB" -H "Access-Control-Request-Method: POST"
echo
hdr "CORS unlisted origin (http://evil.example): plain GET /health"
"${CURL[@]}" -i "$API/health" -H "Origin: http://evil.example"
echo
hdr "CORS unlisted origin (http://evil.example): preflight OPTIONS /probe/pass"
"${CURL[@]}" -i -X OPTIONS "$API/probe/pass" -H "Origin: http://evil.example" -H "Access-Control-Request-Method: POST"
echo

hdr "page helper under Node, each probe, against $API (sends Origin: $WEB)"
(cd frontend && node scripts/gate-a-capture.mjs "$API" "$WEB" 2>&1)

hdr "busy 409 through the page helper (probeClient.ts) while a timeout probe runs"
"${CURL[@]}" -X POST "$API/probe/timeout" -o "$LOGDIR/busy-bg2.out" &
BUSY_CURL=$!
sleep 1
(cd frontend && node --input-type=module -e '
import { PROBES, runProbe, formatResult } from "./src/probe/probeClient.ts";
const spec = PROBES.find((p) => p.name === "pass");
console.log(formatResult(spec, await runProbe(process.argv[1], spec)));
' "$API" 2>&1)
wait "$BUSY_CURL"; echo "background timeout curl exit: $?"
BUSY_CURL=""

hdr "END OF CAPTURE (complete)"
} >"$OUT" 2>&1
echo "wrote $OUT"
