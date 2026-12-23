#!/bin/sh
# Run a command, and meanwhile write every second which of your programs use a serial port.
# The app reads this file, because its container cannot see the laptop's programs. An old file counts as "nobody looked".
here=$(dirname "$0")
file=state/port_programs
(
  while sleep 1; do
    if sh "$here/port_programs.sh" >"$file.new"; then mv "$file.new" "$file"; fi
  done
) &
watcher=$!
trap 'kill "$watcher" 2>/dev/null; rm -f "$file" "$file.new"' EXIT
trap : INT TERM HUP # let the command finish by itself, then clean up
"$@"
