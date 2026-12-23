#!/bin/sh
# What does adb say about the phone? One answer: device, unauthorized, offline, no permissions, several or missing.
# The serial number of the phone is private, so it is never printed.
# It fails if it cannot look, so that "nobody looked" is never read as "no phone".
[ ! -s state/phone_ip ] || exit 1 # the phone is used over Wi-Fi: adb knows nothing about it, and the picture tells enough
command -v adb >/dev/null || exit 1
serial=${ANDROID_SERIAL:-$(sed -n 's/^ANDROID_SERIAL=//p' .env 2>/dev/null | tr -d "\"' ")}
list=$(timeout 5 adb devices 2>/dev/null) || exit 1
echo "$list" | awk -v serial="$serial" '
  /^List of devices/ || /^\*/ || NF < 2 { next }
  serial == "" || $1 == serial { count++; state = ($2 == "no" ? "no permissions" : $2) }
  END { if (count == 0) print "missing"; else if (count > 1) print "several"; else print state }'
