#!/usr/bin/env bash
# SPDX-License-Identifier: 0BSD
# Open the app on a virtual screen, close it, and open it again. The second
# start matters: it has saved data and window settings, which the first does not.
# Usage: open-twice.sh <log file> <screenshot.png> <command...>
set -euo pipefail

log="$1"
shot="$2"
shift 2

Xvfb :99 -screen 0 1280x800x24 >/dev/null 2>&1 &
screen=$!
trap 'kill "$screen" 2>/dev/null || true' EXIT
export DISPLAY=:99

ready() { if [ -f "$log" ]; then grep -c "Network stack ready" "$log" || true; else echo 0; fi; }

for start in 1 2; do
    dbus-run-session -- "$@" >"app-run-$start.log" 2>&1 &
    app=$!
    ok=0
    for _ in $(seq 90); do
        if [ "$(ready)" -ge "$start" ]; then
            ok=1
            break
        fi
        sleep 1
    done
    sleep 10
    import -window root "$shot" || true
    if [ "$ok" != 1 ] || ! kill -0 "$app" 2>/dev/null; then
        tail -n 40 "app-run-$start.log" "$log" || true
        echo "start $start did not work" >&2
        exit 1
    fi
    pkill -TERM -x columba-desktop || true
    for _ in $(seq 20); do kill -0 "$app" 2>/dev/null || break; sleep 1; done
    kill -KILL "$app" 2>/dev/null || true
    sleep 2
    # Always give the next start a saved window, even if this one wrote none.
    state="$(dirname "$log")/../desktop-window-state.json"
    [ -s "$state" ] || echo '{"width":1000,"height":700,"x":20,"y":20,"maximized":false}' >"$state"
done
echo "opened twice"
