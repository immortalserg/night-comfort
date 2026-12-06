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
        self.window = Gtk.Window(title="Night Comfort 0.3.0")
        self.window.set_default_size(380, min(520, 100 + 105 * len(self.outputs)))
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
            scale.set_digits(0)
            scale.set_value_pos(Gtk.PositionType.RIGHT)
            bus = Gtk.ComboBoxText()
            bus.append("", tr("DDC off"))
            for path, name in self.ddc_devices:
                bus.append(path, f"{Path(path).name}")
            bus.set_tooltip_text(tr("DDC/CI monitor bus"))
            if not bus.set_active_id(self.settings.get("buses", {}).get(output, "")):
                bus.set_active(0)
            self.buses[output] = bus
            row.pack_start(bus, True, True, 0)
            hw = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            hw.set_digits(0)
            hw.set_value(self.settings.get("hardware", {}).get(output, 0))
            self.hardware[output] = hw
            box.pack_start(row, False, False, 0)
            hw.set_value_pos(Gtk.PositionType.RIGHT)
            for label, slider in [(tr('SW'), scale), ('DDC', hw)]:
                line = Gtk.Box(spacing=4)
                caption = Gtk.Label(label=label, xalign=0)
                caption.set_width_chars(4)
                line.pack_start(caption, False, False, 0)
                line.pack_start(slider, True, True, 0)
                box.pack_start(line, False, False, 0)
            bus.connect("changed", lambda *_: self.save())
            hw.connect("value-changed", self.hardware_changed, output)
        buttons = Gtk.Box(spacing=3, homogeneous=True)
        for label, value, theme, wm in [(tr("Day"),100,"Numix","Default"),(tr("Evening"),75,"Greybird-dark","Greybird-dark"),(tr("Night"),50,"Greybird-dark","Greybird-dark")]:
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda b,v=value,t=theme,w=wm: self.profile(v,t,w))
            buttons.pack_start(button, True, True, 0)
        hide_button = Gtk.Button(label=tr("Tray"))
        hide_button.connect("clicked", self.hide)
        buttons.pack_start(hide_button, True, True, 0)
        box.pack_start(buttons, False, False, 0)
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
            self.status.set_text(tr("No DDC/CI monitors detected. Check ddccontrol -p."))

    def save(self):
        try:
            self.config.parent.mkdir(parents=True, exist_ok=True)
            data = {"sync": self.sync.get_active(), "software": {o: s.get_value() for o,s in self.sliders.items()}, "buses": {o: b.get_active_id() for o,b in self.buses.items()}, "hardware": {o: int(h.get_value()) for o,h in self.hardware.items()}}
            self.config.write_text(json.dumps(data, indent=2))
        except OSError as e:
            self.status.set_text(str(e))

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
            subprocess.run(["ddccontrol", "-r", "0x10", "-w", str(int(self.hardware[output].get_value())), "dev:"+bus], check=True, capture_output=True, text=True, timeout=8)
            self.status.set_text(tr("DDC applied"))
            self.save()
        except (OSError, subprocess.SubprocessError) as e:
            self.status.set_text(str(e))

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
    try:
        Gtk.main()
    except KeyboardInterrupt:
        pass
