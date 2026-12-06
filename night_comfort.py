#!/usr/bin/python3
import re
import subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import Gtk, GLib, AyatanaAppIndicator3 as Indicator

def run(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT)

class App:
    def __init__(self):
        self.outputs = re.findall(r"^(\S+) connected", run("xrandr", "--query"), re.M)
        self.window = Gtk.Window(title="Night Comfort 0.1.0")
        self.window.set_default_size(420, 300)
        self.window.connect("delete-event", self.hide)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=16)
        self.window.add(box)
        self.status = Gtk.Label()
        self.sliders = {}
        self.pending = {}
        self.sync = Gtk.CheckButton(label="Synchronize monitors")
        self.sync.set_active(True)
        box.pack_start(self.sync, False, False, 0)
        self.updating = False
        for output in self.outputs:
            box.pack_start(Gtk.Label(label=output), False, False, 0)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 10, 100, 1)
            scale.set_value(100)
            scale.connect("value-changed", self.changed, output)
            self.sliders[output] = scale
            box.pack_start(scale, False, False, 0)
        for label, value, theme, wm in [("Day",100,"Numix","Default"),("Evening",70,"Greybird-dark","Greybird-dark"),("Night",25,"Greybird-dark","Greybird-dark")]:
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda b,v=value,t=theme,w=wm: self.profile(v,t,w))
            box.pack_start(button, False, False, 0)
        box.pack_start(self.status, False, False, 0)
        self.indicator = Indicator.Indicator.new("night-comfort","weather-clear-night",Indicator.IndicatorCategory.APPLICATION_STATUS)
        self.indicator.set_status(Indicator.IndicatorStatus.ACTIVE)
        menu = Gtk.Menu()
        for label, callback in [("Open",lambda *_: self.window.show_all()),("Restore brightness",lambda *_: self.profile(100,"Numix","Default")),("Quit",lambda *_: Gtk.main_quit())]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate",callback)
            menu.append(item)
        menu.show_all()
        self.indicator.set_menu(menu)
        self.window.show_all()

    def hide(self,*args):
        self.window.hide()
        return True

    def apply(self,output,value):
        self.pending.pop(output,None)
        try:
            run("xrandr","--output",output,"--brightness",str(value/100))
            self.status.set_text("Applied")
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
