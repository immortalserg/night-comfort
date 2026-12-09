#!/usr/bin/python3
from i18n import tr
import re
import json
from pathlib import Path
import os
import subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import Gtk, GLib, AyatanaAppIndicator3 as Indicator

def run(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT)

def detect_ddc():
    """Detect DDC/CI monitors and their DRM connectors via ddcutil."""
    try:
        result = subprocess.run(
            ["ddcutil", "detect"], capture_output=True, text=True,
            env=dict(os.environ, LC_ALL="C", LANG="C"), timeout=15
        )
    except (OSError, subprocess.TimeoutExpired):
        return [], {}
    devices = []
    identities = {}
    for block in re.split(r"(?m)^(?=Display\s+\d+|Invalid display)", result.stdout):
        if not re.match(r"Display\s+\d+", block):
            continue
        bus = re.search(r"/dev/i2c-(\d+)", block)
        connector = re.search(r"(?m)^\s*DRM_connector:\s*(\S+)", block)
        model = re.search(r"(?m)^\s*Model:\s*(.+)", block)
        if bus:
            serial = re.search(r"(?m)^\s*Serial number:\s*(\S[^\n]*)", block)
            if serial:
                identities[f"/dev/i2c-{bus.group(1)}"] = serial.group(1).strip()
            devices.append((f"/dev/i2c-{bus.group(1)}",
                            connector.group(1) if connector else "",
                            model.group(1).strip() if model else "DDC monitor"))
    return devices, identities


def get_backlight():
    try:
        current = subprocess.run(["brightnessctl", "-c", "backlight", "g"],
                                 capture_output=True, text=True, timeout=4, check=True)
        maximum = subprocess.run(["brightnessctl", "-c", "backlight", "m"],
                                 capture_output=True, text=True, timeout=4, check=True)
        return round(100 * int(current.stdout.strip()) / max(1, int(maximum.stdout.strip())))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None

class App:
    def __init__(self):
        self.outputs = re.findall(r"^(\S+) connected", run("xrandr", "--query"), re.M)
        self.config = Path.home() / ".config/night-comfort/settings.json"
        try:
            self.settings = json.loads(self.config.read_text())
        except (OSError, ValueError):
            self.settings = {}
        self.ddc_devices, self.identities = detect_ddc()
        self.active_profile = self.settings.get("active_profile", "day")
        if self.active_profile not in ("day", "evening", "night"):
            self.active_profile = "day"
        self.ddc_by_connector = {connector.split('-', 1)[-1].replace('HDMI-A-', 'HDMI-'): path for path, connector, _ in self.ddc_devices if connector}
        self.software_outputs = set(self.outputs)
        self.outputs = list(dict.fromkeys(self.outputs + list(self.ddc_by_connector)))
        self.backlight = get_backlight()
        self.window = Gtk.Window(title="Night Comfort 0.4.4")
        self.window.set_default_size(440, min(620, 150 + 125 * len(self.outputs)))
        self.window.connect("delete-event", self.quit)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin=4)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.window.add(scroll)
        scroll.add(box)
        self.status = Gtk.Label()
        self.sliders = {}
        self.buses = {}
        self.hardware = {}
        self.pending = {}
        self.ddc_pending = {}
        self.sync = Gtk.CheckButton(label=tr("Sync"))
        self.sync.set_active(self.settings.get('sync', True))
        self.sync.connect('toggled', lambda *_: self.save())
        box.pack_start(self.sync, False, False, 0)
        self.updating = False
        for index, output in enumerate(self.outputs, 1):
            if index > 1:
                box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
            row = Gtk.Box(spacing=4)
            row.pack_start(Gtk.Label(label=output), False, False, 0)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 50, 100, 1)
            scale.set_value(max(50, min(100, self.settings.get('software', {}).get(output, 100))))
            scale.connect("value-changed", self.changed, output)
            self.sliders[output] = scale
            scale.set_sensitive(output in self.software_outputs)
            scale.set_digits(0)
            scale.set_value_pos(Gtk.PositionType.RIGHT)
            bus = Gtk.ComboBoxText()
            bus.append("", tr("DDC off"))
            for path, connector, name in self.ddc_devices:
                bus.append(path, f"{Path(path).name} · {name}")
            bus.set_tooltip_text(tr("DDC/CI monitor bus"))
            saved_bus = self.settings.get("buses", {}).get(output, "")
            detected = self.ddc_by_connector.get(output, "")
            selection = self.settings.get("device_selection", {}).get(output)
            if selection is not None:
                chosen = self.resolve_device(selection)
            else:
                chosen = detected or saved_bus
            if output.startswith(("eDP", "LVDS")):
                chosen = ""
            if not bus.set_active_id(chosen):
                bus.set_active(0)
            self.buses[output] = bus
            row.pack_start(bus, True, True, 0)
            hw = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            hw.set_digits(0)
            current = self.settings.get("hardware", {}).get(output, 100)
            if bus.get_active_id():
                try:
                    raw = run("ddcutil", "--bus", Path(bus.get_active_id()).name.split("-")[-1], "getvcp", "10", "--terse")
                    match = re.search(r"VCP 10 C (\d+) (\d+)", raw)
                    if match and int(match.group(2)):
                        current = round(100 * int(match.group(1)) / int(match.group(2)))
                except (OSError, subprocess.SubprocessError):
                    pass
            hw.set_value(current)
            self.hardware[output] = hw
            box.pack_start(row, False, False, 0)
            hw.set_value_pos(Gtk.PositionType.RIGHT)
            if output.startswith(('eDP', 'LVDS')):
                bus.hide()
                bus.set_no_show_all(True)
            for label, slider in [(tr('SW'), scale)] + ([] if output.startswith(('eDP', 'LVDS')) else [('DDC', hw)]):
                line = Gtk.Box(spacing=4)
                caption = Gtk.Label(label=label, xalign=0)
                caption.set_width_chars(4)
                line.pack_start(caption, False, False, 0)
                line.pack_start(slider, True, True, 0)
                box.pack_start(line, False, False, 0)
            bus.connect("changed", lambda *_: self.save())
            hw.set_sensitive(bool(bus.get_active_id()))
            bus.connect("changed", lambda combo, slider=hw: slider.set_sensitive(bool(combo.get_active_id())))
            hw.connect("value-changed", self.hardware_changed, output)
        self.laptop_scale = None
        if self.backlight is not None:
            box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
            laptop_row = Gtk.Box(spacing=4)
            laptop_row.pack_start(Gtk.Label(label=tr("Laptop backlight")), False, False, 0)
            self.laptop_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 100, 1)
            self.laptop_scale.set_digits(0)
            self.laptop_scale.set_value_pos(Gtk.PositionType.RIGHT)
            self.laptop_scale.set_value(self.backlight)
            self.laptop_scale.connect("value-changed", self.backlight_changed)
            laptop_row.pack_start(self.laptop_scale, True, True, 0)
            box.pack_start(laptop_row, False, False, 0)
        buttons = Gtk.Box(spacing=3, homogeneous=True)
        for label, value, theme, wm in [(tr("Day"),100,"Numix","Default"),(tr("Evening"),75,"Greybird-dark","Greybird-dark"),(tr("Night"),50,"Greybird-dark","Greybird-dark")]:
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda b,v=value,t=theme,w=wm: self.profile(v,t,w))
            buttons.pack_start(button, True, True, 0)
        hide_button = Gtk.Button(label=tr("Tray"))
        hide_button.connect("clicked", self.hide)
        buttons.pack_start(hide_button, True, True, 0)
        box.pack_start(buttons, False, False, 0)
        self.profile_label = Gtk.Label()
        box.pack_start(self.profile_label, False, False, 0)
        save_button = Gtk.Button(label=tr("Save profile"))
        save_button.connect("clicked", self.save_profile)
        box.pack_start(save_button, False, False, 0)
        self.update_profile_label()
        box.pack_start(self.status, False, False, 0)
        self.indicator = Indicator.Indicator.new("night-comfort","weather-clear-night",Indicator.IndicatorCategory.APPLICATION_STATUS)
        self.indicator.set_status(Indicator.IndicatorStatus.ACTIVE)
        menu = Gtk.Menu()
        for label, callback in [(tr("Open"),lambda *_: self.window.show_all()),(tr("Day"),lambda *_: self.profile(100,"Numix","Default")),(tr("Evening"),lambda *_: self.profile(75,"Greybird-dark","Greybird-dark")),(tr("Night"),lambda *_: self.profile(50,"Greybird-dark","Greybird-dark")),(tr("Quit"),self.quit)]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate",callback)
            menu.append(item)
        menu.show_all()
        self.indicator.set_menu(menu)
        self.window.show_all()
        if not self.ddc_devices:
            self.status.set_text(tr("No DDC/CI monitors detected. Check ddcutil detect."))

    def resolve_device(self, selection):
        if not selection:
            return ""
        matches = [bus for bus, serial in self.identities.items() if serial == selection]
        if len(matches) == 1:
            return matches[0]
        if selection.startswith("connector:"):
            return self.ddc_by_connector.get(selection[10:], "")
        return ""

    def selected_devices(self):
        result = dict(self.settings.get("device_selection", {}))
        for output, combo in self.buses.items():
            bus = combo.get_active_id()
            connector = next((c for c, p in self.ddc_by_connector.items() if p == bus), "")
            result[output] = self.identities.get(bus, "connector:" + connector) if bus else ""
        return result

    def snapshot(self):
        return {"sync": self.sync.get_active(),
                "software": {o: s.get_value() for o, s in self.sliders.items()},
                "hardware": {o: int(h.get_value()) for o, h in self.hardware.items()},
                "device_selection": self.selected_devices(),
                "laptop": int(self.laptop_scale.get_value()) if self.laptop_scale is not None else None}

    def update_profile_label(self):
        self.profile_label.set_text(tr("Profile") + ": " + tr(self.active_profile.capitalize()))

    def save_profile(self, *_):
        data = self.snapshot()
        for key, channel, prop in [("theme", "xsettings", "/Net/ThemeName"), ("wm", "xfwm4", "/general/theme")]:
            try:
                data[key] = run("xfconf-query", "-c", channel, "-p", prop).strip()
            except (OSError, subprocess.SubprocessError):
                pass
        self.settings.setdefault("profiles", {})[self.active_profile] = data
        self.save()
        self.status.set_text(tr("Profile saved"))

    def save(self):
        if self.updating:
            return
        try:
            self.config.parent.mkdir(parents=True, exist_ok=True)
            data = {"sync": self.sync.get_active(), "software": {o: s.get_value() for o,s in self.sliders.items()}, "buses": {o: b.get_active_id() for o,b in self.buses.items()}, "hardware": {o: int(h.get_value()) for o,h in self.hardware.items()}}
            data.update(self.snapshot())
            self.settings.update(data)
            self.settings["active_profile"] = self.active_profile
            temp = self.config.with_suffix(".tmp")
            temp.write_text(json.dumps(self.settings, indent=2))
            temp.replace(self.config)
        except OSError as e:
            self.status.set_text((getattr(e, "stderr", None) or str(e)).strip())

    def hardware_changed(self, scale, output):
        if self.updating:
            return
        value = scale.get_value()
        targets = self.outputs if self.sync.get_active() else [output]
        self.updating = True
        for target in targets:
            if not self.buses[target].get_active_id():
                continue
            self.hardware[target].set_value(value)
            if target in self.ddc_pending:
                GLib.source_remove(self.ddc_pending[target])
            self.ddc_pending[target] = GLib.timeout_add(450, self.flush_hardware, target, self.buses[target].get_active_id())
        self.updating = False
        self.save()

    def flush_hardware(self, output, bus):
        self.ddc_pending.pop(output, None)
        if self.buses[output].get_active_id() == bus:
            self.apply_hardware(output)
        return False

    def apply_hardware(self, output):
        bus = self.buses[output].get_active_id()
        if not bus:
            self.status.set_text(tr("Select a DDC bus first"))
            return
        if sum(b.get_active_id() == bus for b in self.buses.values()) > 1:
            self.status.set_text(tr("Assign a different bus to each monitor"))
            return
        try:
            subprocess.run(["ddcutil", "--bus", Path(bus).name.split("-")[-1], "setvcp", "10", str(int(self.hardware[output].get_value()))], check=True, capture_output=True, text=True, timeout=8)
            self.status.set_text(tr("DDC applied"))
            self.save()
        except (OSError, subprocess.SubprocessError) as e:
            self.status.set_text((getattr(e, "stderr", None) or str(e)).strip())

    def backlight_changed(self, scale):
        if self.updating:
            return
        if "laptop" in self.pending:
            GLib.source_remove(self.pending.pop("laptop"))
        self.pending["laptop"] = GLib.timeout_add(200, self.apply_backlight, int(scale.get_value()))
        self.save()

    def apply_backlight(self, value):
        self.pending.pop("laptop", None)
        try:
            subprocess.run(["brightnessctl", "-c", "backlight", "set", f"{value}%"],
                           check=True, capture_output=True, text=True, timeout=5)
            self.status.set_text(tr("Applied"))
        except (OSError, subprocess.SubprocessError) as e:
            self.status.set_text((getattr(e, "stderr", None) or str(e)).strip())
        return False

    def quit(self, *args):
        for pending in (self.pending, self.ddc_pending):
            for source in pending.values():
                GLib.source_remove(source)
            pending.clear()
        self.save()
        self.indicator.set_status(Indicator.IndicatorStatus.PASSIVE)
        Gtk.main_quit()
        return True

    def hide(self,*args):
        self.window.hide()
        return True

    def apply(self,output,value):
        self.pending.pop(output,None)
        if output not in self.software_outputs:
            return False
        try:
            run("xrandr","--output",output,"--brightness",str(value/100))
            self.status.set_text(tr("Applied"))
            self.save()
        except subprocess.CalledProcessError as e:
            self.status.set_text(e.output.strip())
        return False

    def changed(self,scale,output):
        if self.updating:
            return
        value = scale.get_value()
        targets = self.outputs if self.sync.get_active() else [output]
        self.updating = True
        for target in targets:
            if target not in self.software_outputs:
                continue
            self.sliders[target].set_value(value)
            if target in self.pending:
                GLib.source_remove(self.pending[target])
            self.pending[target] = GLib.timeout_add(120,self.apply,target,value)
        self.updating = False

    def restore_profile(self):
        # Do not impose a default profile on a fresh installation.
        if self.active_profile in self.settings.get("profiles", {}):
            defaults = {"day": (100, "Numix", "Default"),
                        "evening": (75, "Greybird-dark", "Greybird-dark"),
                        "night": (50, "Greybird-dark", "Greybird-dark")}
            self.profile(*defaults[self.active_profile])
        return False

    def profile(self,value,theme,wm):
        self.active_profile = {100: "day", 75: "evening", 50: "night"}[value]
        data = self.settings.get("profiles", {}).get(self.active_profile, {})
        for pending in (self.pending, self.ddc_pending):
            for source in pending.values():
                GLib.source_remove(source)
            pending.clear()
        self.updating = True
        try:
            self.sync.set_active(data.get("sync", self.sync.get_active()))
            for output, selection in data.get("device_selection", {}).items():
                if output in self.buses and not output.startswith(("eDP", "LVDS")):
                    self.buses[output].set_active_id(self.resolve_device(selection))
            for output, scale in self.sliders.items():
                scale.set_value(data.get("software", {}).get(output, value))
                self.apply(output, scale.get_value())
            for output, slider in self.hardware.items():
                if self.buses[output].get_active_id():
                    slider.set_value(data.get("hardware", {}).get(output, value))
                    self.apply_hardware(output)
            if self.laptop_scale is not None:
                self.laptop_scale.set_value(data.get("laptop") if data.get("laptop") is not None else value)
                self.apply_backlight(int(self.laptop_scale.get_value()))
            run("xfconf-query","-c","xsettings","-p","/Net/ThemeName","-s",data.get("theme", theme))
            run("xfconf-query","-c","xfwm4","-p","/general/theme","-s",data.get("wm", wm))
        except (OSError, subprocess.SubprocessError) as e:
            self.status.set_text(str(e))
        finally:
            self.updating = False
            self.update_profile_label()
            self.save()

if __name__ == "__main__":
    app = App()
    if "--tray" in __import__("sys").argv:
        app.hide()
        GLib.timeout_add_seconds(3, app.restore_profile)
    try:
        Gtk.main()
    except KeyboardInterrupt:
        pass
