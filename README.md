# Night Comfort

Early prototype 0.1.0 for XFCE on X11. Software dimming, independent or synchronized displays, tray menu and XFCE theme presets. DDC/CI, scheduling, temperature and persistence are not implemented yet.

## Ubuntu

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 x11-xserver-utils
/usr/bin/python3 night_comfort.py
```

Requires Greybird-dark and Numix themes for the supplied presets. Quit leaves the current display settings unchanged. Use Restore brightness before quitting if needed.
