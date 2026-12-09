#!/usr/bin/env bash
set -euo pipefail
if [[ $EUID -eq 0 ]]; then
  echo "Run as your normal desktop user, not root." >&2
  exit 1
fi
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
app="$(pwd -P)"
autostart=ask
case "${1:-}" in
  --autostart) autostart=yes ;;
  --no-autostart) autostart=no ;;
  "") ;;
  *) echo "Usage: bash install.sh [--autostart|--no-autostart]"; exit 2 ;;
esac
sudo apt update
sudo apt install -y python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 x11-xserver-utils ddcutil brightnessctl greybird-gtk-theme numix-gtk-theme
sudo groupadd -f i2c
sudo usermod -aG i2c,video "$USER"
sudo tee /etc/udev/rules.d/90-night-comfort-backlight.rules >/dev/null <<'EOF'
ACTION=="add", SUBSYSTEM=="backlight", RUN+="/bin/chgrp video /sys/class/backlight/%k/brightness", RUN+="/bin/chmod g+w /sys/class/backlight/%k/brightness"
EOF
sudo udevadm control --reload-rules
mkdir -p "$HOME/.local/share/applications" "$HOME/.config/autostart"
desktop="$HOME/.local/share/applications/night-comfort.desktop"
cat > "$desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Night Comfort
Comment=Monitor brightness and night mode
Exec=/usr/bin/python3 "$app/night_comfort.py"
Icon=weather-clear-night
Terminal=false
Categories=Settings;Utility;
EOF
if [[ "$autostart" == ask ]]; then
  if [[ -t 0 ]]; then
    read -r -p "Start Night Comfort on login? [y/N] " answer
    case "$answer" in y|Y|yes|YES) autostart=yes ;; *) autostart=keep ;; esac
  else
    autostart=keep
  fi
fi
if [[ "$autostart" == yes ]]; then
  sed '/^Exec=/s/$/ --tray/' "$desktop" > "$HOME/.config/autostart/night-comfort.desktop"
elif [[ "$autostart" == no ]]; then
  rm -f "$HOME/.config/autostart/night-comfort.desktop"
fi
echo "Installed. Log out and back in (or reboot) to activate device permissions."
echo "Your existing settings and profiles were preserved."
