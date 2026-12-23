#!/bin/sh
# Run a command, and meanwhile do for the app what its container cannot do itself. Files in state/ carry the messages.
#   port_programs      every second: which of your programs use a serial port
#   phone              every second: what adb says about the phone
#   camera_request     from the app: connect the phone camera
#   camera_connection  to the app: how that went. Its time is renewed every second
# An old file counts as "nobody looked".
here=$(dirname "$0")
ports=state/port_programs
phone=state/phone
request=state/camera_request
connection=state/camera_connection
every_second() { # script, file; $$ is the number of this process, so two copies do not mix their files
  while sleep 1; do
    if sh "$here/$1" >"$2.$$"; then mv "$2.$$" "$2"; fi
  done
}
phone_camera() {
  camera=
  trap '[ -z "$camera" ] || kill "$camera" 2>/dev/null; wait; exit 0' TERM
  rm -f "$request"
  echo idle >"$connection"
  while sleep 1; do
    touch -c "$connection"
    [ -e "$request" ] || continue
    rm -f "$request"
    if [ -n "$camera" ]; then kill "$camera" 2>/dev/null; wait "$camera"; fi
    echo connecting >"$connection"
    sh "$here/phone_camera.sh" app </dev/null >/dev/null 2>&1 &
    camera=$!
  done
}
every_second port_programs.sh "$ports" &
watchers=$!
every_second phone_state.sh "$phone" & # on its own: a slow adb must not delay the ports
watchers="$watchers $!"
phone_camera &
watchers="$watchers $!"
trap 'kill $watchers 2>/dev/null; wait; rm -f "$ports" "$ports.$$" "$phone" "$phone.$$" "$request" "$connection"' EXIT
trap : INT TERM HUP # let the command finish by itself, then clean up
"$@"
