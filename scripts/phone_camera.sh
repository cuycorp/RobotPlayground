#!/bin/sh
# Turn the phone into the camera /dev/video20, until Ctrl-C. The profile asks for the same device and size.
#   phone_camera.sh <address>   over Wi-Fi, with the IP address that DroidCam shows; it is remembered
#   phone_camera.sh usb         over the USB cable, and forget the address
#   phone_camera.sh app         the same, for the button in the app: no questions, and the result goes to state/camera_connection
#   phone_camera.sh             the same way as last time; the first time, USB
device=/dev/video20
size=640x480
port=4747
saved=state/phone_ip # git ignores this folder

answer=state/camera_connection
app=
if [ "$1" = app ]; then app=yes; set --; fi
tell() { [ -z "$app" ] || echo "$1" >"$answer"; } # one line for the app; src/rp/checks.py turns it into a message

[ -z "$app" ] || [ -e "$device" ] || { tell driver; exit 1; }
command -v droidcam-cli >/dev/null || { echo "droidcam-cli is not installed. Get it from droidcam.app"; exit 1; }
case "$1" in
  "") ;;
  usb) rm -f "$saved" ;;
  *[!0-9.]* | .* | *.) echo "'$1' is not an address. Copy the IP address from the DroidCam screen on your phone: make camera IP=<address>"; exit 1 ;;
  *.*.*.*) echo "$1" >"$saved" ;;
  *) echo "'$1' is not a complete address. It has four numbers. Copy the IP address from the DroidCam screen on your phone"; exit 1 ;;
esac
ip=$(cat "$saved" 2>/dev/null)

if [ -z "$ip" ] && [ -z "$app" ]; then
  phone=$(sh scripts/phone_state.sh) || { echo "adb is not installed or does not answer. To install it: sudo apt install adb. Or use Wi-Fi: make camera IP=<address in DroidCam>"; exit 1; }
  if [ "$phone" != device ]; then # the doctor says what the phone needs
    make --no-print-directory doctor CAMERA=exterior
    echo "To use Wi-Fi and no cable: make camera IP=<the IP address that DroidCam shows>"
    exit 1
  fi
fi

if [ ! -e "$device" ]; then
  echo "The virtual camera is not there yet. Linux needs your password to start its driver."
  sudo modprobe v4l2loopback video_nr=20 card_label=so100-fc-exterior exclusive_caps=1 || exit 1
  udevadm settle --timeout=5
  [ -e "$device" ] || { echo "The driver runs already, with another device number. Close programs that use a camera, then: sudo modprobe -r v4l2loopback. Then try again"; exit 1; }
fi

# droidcam-cli keeps running without a picture after "Stop" on the phone. So count what it writes into the camera.
connect() { # returns when it ended, or when no picture came for 5 seconds
  "$@" <&3 &
  client=$!
  before=start
  picture=
  silent=0
  while [ "$silent" -lt 5 ]; do
    sleep 1
    written=$(awk '/^wchar/ { print $2 }' "/proc/$client/io" 2>/dev/null)
    [ -n "$written" ] || break # it ended by itself
    if [ "$written" = "$before" ]; then silent=$((silent + 1)); else silent=0; fi
    before=$written
    if [ -z "$picture" ] && [ "$written" -gt 460000 ]; then picture=yes; tell connected; fi # one picture is 460800 bytes
  done
  kill "$client" 2>/dev/null
  wait "$client" 2>/dev/null
}

client=
exec 3<&0 # a program in the background gets no keyboard by itself
trap 'kill $client 2>/dev/null; echo; echo "The phone camera stopped."; exit 0' INT TERM HUP

echo "Keep this terminal open. Stop the camera with Ctrl-C."
if [ -n "$ip" ]; then
  echo "Connecting over Wi-Fi to $ip. If it does not connect, compare this address with the one in DroidCam."
  echo "If they are the same, the Wi-Fi may keep devices apart, as guest networks do. Then use the cable (make camera IP=usb) or the hotspot of the phone."
  set -- "$ip"
else
  serial=$(sed -n 's/^ANDROID_SERIAL=//p' .env 2>/dev/null | tr -d "\"' ")
  [ -z "$serial" ] || export ANDROID_SERIAL="$serial"
  echo "Connecting over the USB cable."
  set -- adb
fi
if [ -n "$app" ]; then
  log=$(mktemp)
  connect droidcam-cli -dev="$device" -size="$size" "$1" "$port" >"$log" 2>&1
  if [ -n "$picture" ]; then tell idle; else tell "failed $(grep -i -m1 -E 'fail|error|fatal' "$log")"; fi
  rm -f "$log"
  exit 0
fi
while :; do
  connect droidcam-cli -dev="$device" -size="$size" "$1" "$port"
  echo
  echo "No picture comes from the phone now. Open DroidCam on the phone, then press Enter to connect again. Ctrl-C ends."
  read -r _ || exit 0
done
