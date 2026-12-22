#!/bin/sh
# Which of your programs use a serial port? One line each: port, process number, program name.
# It fails if it cannot look, so that "nobody looked" is never read as "nobody uses it".
command -v fuser >/dev/null || exit 1
for port in /dev/ttyACM*; do
  [ -e "$port" ] || continue
  for pid in $(fuser "$port" 2>/dev/null); do
    name=$(ps -o comm= -p "$pid") && echo "$port $pid $name"  # no name: it closed in the meantime
  done
done
exit 0
