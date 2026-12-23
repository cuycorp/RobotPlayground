#!/bin/sh
# Start the virtual camera /dev/video20 now, and by itself at every start of the laptop. Needed once.
# To undo it: sudo rm /etc/modprobe.d/so100-fc-camera.conf /etc/modules-load.d/so100-fc-camera.conf
echo "Linux needs your password to install the setting."
echo "options v4l2loopback video_nr=20 card_label=so100-fc-exterior exclusive_caps=1" | sudo tee /etc/modprobe.d/so100-fc-camera.conf >/dev/null &&
  echo v4l2loopback | sudo tee /etc/modules-load.d/so100-fc-camera.conf >/dev/null &&
  sudo modprobe v4l2loopback || exit 1
udevadm settle --timeout=5
[ -e /dev/video20 ] && echo "Ready: /dev/video20 is there, also after the next start of the laptop." ||
  { echo "Saved, but the driver runs with another device number. Restart the laptop once."; exit 1; }
