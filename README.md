# Night Comfort

GTK3 / XFCE X11 tool for independent or synchronized monitor brightness, tray access and theme presets.

## Ubuntu / Xubuntu

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 \
    x11-xserver-utils ddcutil brightnessctl
python3 night_comfort.py
```

## Displays

- HDMI / DisplayPort monitors: **DDC/CI** via `ddcutil` (VCP 0x10); buses matched to XRandR outputs through DRM connector names.
- Laptop eDP panel: hardware backlight using `brightnessctl`, if available.
- XRandR software brightness remains separately adjustable (minimum 50%).
- Day / Evening / Night profiles update software brightness, configured DDC panels and laptop backlight.

For HP Z24n (HDMI and DisplayPort), confirm `ddcutil detect` sees both monitors. If permission errors occur, configure access to `/dev/i2c-*` using appropriate group/udev rules; avoid running the entire graphical app as root. Laptop backlight control also requires permission.

The program runs on X11 (not Wayland) and expects Greybird-dark / Numix themes for the presets.

**Note:** changes are not yet tested on the actual monitors.
