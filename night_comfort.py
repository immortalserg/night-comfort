#!/usr/bin/python3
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
    env = dict(os.environ, LC_ALL="C", LANG="C")
    try:
        result = subprocess.run(["ddccontrol", "-p"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return []
    devices = []
    for block in re.split(r"(?m)^\s*-\s*Device:\s*", result.stdout)[1:]:
        path = re.match(r"dev:(/dev/i2c-\d+)", block)
        if not path or not re.search(r"(?im)^\s*DDC/CI supported:\s*Yes\b", block):
            continue
        name = re.search(r"(?im)^\s*Monitor Name:\s*(.+)$", block)
        devices.append((path.group(1), name.group(1).strip() if name else "DDC monitor"))
    return devices

class App:
    def __init__(self):
        self.outputs = re.findall(r"^(\S+) connected", run("xrandr", "--query"), re.M)
        self.config = Path.home() / ".config/night-comfort/settings.json"
        try:
            self.settings = json.loads(self.config.read_text())
        except (OSError, ValueError):
            self.settings = {}
        self.ddc_devices = detect_ddc()
        self.window = Gtk.Window(title="Night Comfort 0.2.1")
        self.window.set_default_size(420, 300)
        self.window.connect("delete-event", self.hide)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=16)
        self.window.add(box)
        self.status = Gtk.Label()
        self.sliders = {}
        self.buses = {}
        self.hardware = {}
        self.pending = {}
        self.sync = Gtk.CheckButton(label="Synchronize monitors")
        self.sync.set_active(self.settings.get('sync', True))
        self.sync.connect('toggled', lambda *_: self.save())
        box.pack_start(self.sync, False, False, 0)
        self.updating = False
        for output in self.outputs:
            box.pack_start(Gtk.Label(label=output), False, False, 0)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 50, 100, 1)
            scale.set_value(max(50, min(100, self.settings.get('software', {}).get(output, 100))))
            scale.connect("value-changed", self.changed, output)
            self.sliders[output] = scale
            box.pack_start(scale, False, False, 0)
            row = Gtk.Box(spacing=8)
            bus = Gtk.ComboBoxText()
            bus.append("", "DDC disabled")
            for path, name in self.ddc_devices:
                bus.append(path, f"{name} ({path})")
            if not bus.set_active_id(self.settings.get("buses", {}).get(output, "")):
                bus.set_active(0)
            self.buses[output] = bus
            row.pack_start(bus, True, True, 0)
            hw = Gtk.SpinButton.new_with_range(0, 100, 1)
            hw.set_value(self.settings.get("hardware", {}).get(output, 0))
            self.hardware[output] = hw
            row.pack_start(hw, False, False, 0)
            button = Gtk.Button(label="Apply DDC")
            button.connect("clicked", lambda _, o=output: self.apply_hardware(o))
            row.pack_start(button, False, False, 0)
            box.pack_start(row, False, False, 0)
            bus.connect("changed", lambda *_: self.save())
            hw.connect("value-changed", lambda *_: self.save())
        for label, value, theme, wm in [("Day",100,"Numix","Default"),("Evening",75,"Greybird-dark","Greybird-dark"),("Night",50,"Greybird-dark","Greybird-dark")]:
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda b,v=value,t=theme,w=wm: self.profile(v,t,w))
            box.pack_start(button, False, False, 0)
        box.pack_start(self.status, False, False, 0)
        self.indicator = Indicator.Indicator.new("night-comfort","weather-clear-night",Indicator.IndicatorCategory.APPLICATION_STATUS)
        self.indicator.set_status(Indicator.IndicatorStatus.ACTIVE)
        menu = Gtk.Menu()
        for label, callback in [("Open",lambda *_: self.window.show_all()),("Night",lambda *_: self.profile(50,"Greybird-dark","Greybird-dark")),("Restore brightness",lambda *_: self.profile(100,"Numix","Default")),("Quit",lambda *_: Gtk.main_quit())]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate",callback)
            menu.append(item)
        menu.show_all()
        self.indicator.set_menu(menu)
        self.window.show_all()
        if not self.ddc_devices:
            self.status.set_text("No DDC/CI monitors detected. Check ddccontrol -p.")

    def save(self):
        try:
            self.config.parent.mkdir(parents=True, exist_ok=True)
            data = {"sync": self.sync.get_active(), "software": {o: s.get_value() for o,s in self.sliders.items()}, "buses": {o: b.get_active_id() for o,b in self.buses.items()}, "hardware": {o: h.get_value_as_int() for o,h in self.hardware.items()}}
            self.config.write_text(json.dumps(data, indent=2))
        except OSError as e:
            self.status.set_text(str(e))

    def apply_hardware(self, output):
        bus = self.buses[output].get_active_id()
        if not bus:
            self.status.set_text("Select a DDC bus first")
            return
        if sum(b.get_active_id() == bus for b in self.buses.values()) > 1:
            self.status.set_text("Assign a different bus to each monitor")
            return
        try:
            subprocess.run(["ddccontrol", "-r", "0x10", "-w", str(self.hardware[output].get_value_as_int()), "dev:"+bus], check=True, capture_output=True, text=True, timeout=8)
            self.status.set_text("DDC applied")
            self.save()
        except (OSError, subprocess.SubprocessError) as e:
            self.status.set_text(str(e))

    def hide(self,*args):
        self.window.hide()
        return True

    def apply(self,output,value):
        self.pending.pop(output,None)
        try:
            run("xrandr","--output",output,"--brightness",str(value/100))
            self.status.set_text("Applied")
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
            self.sliders[target].set_value(value)
            if target in self.pending:
                GLib.source_remove(self.pending[target])
            self.pending[target] = GLib.timeout_add(120,self.apply,target,value)
        self.updating = False

    def profile(self,value,theme,wm):
        self.updating = True
        for output,scale in self.sliders.items():
            if output in self.pending:
                GLib.source_remove(self.pending.pop(output))
            scale.set_value(value)
            self.apply(output,value)
        self.updating = False
        try:
            run("xfconf-query","-c","xsettings","-p","/Net/ThemeName","-s",theme)
            run("xfconf-query","-c","xfwm4","-p","/general/theme","-s",wm)
        except subprocess.CalledProcessError as e:
            self.status.set_text(e.output.strip())

if __name__ == "__main__":
    app = App()
    Gtk.main()
