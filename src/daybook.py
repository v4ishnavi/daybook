#!/usr/bin/python3
"""Daybook: a desktop calendar and daily sheet. Runs offline; data stays in this folder's data/ directory."""
import json, os, shutil, sys

# Position and "stay on the desktop" need X11 semantics; on Wayland this runs through XWayland.
os.environ.setdefault("GDK_BACKEND", "x11")
# Avoids blank WebKit windows with some NVIDIA drivers.
os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
for v in ("4.1", "4.0"):
    try:
        gi.require_version("WebKit2", v)
        break
    except ValueError:
        pass
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2

APP_ID = "local.daybook.Widget"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
KEYS = ("days", "settings", "vision")


def path(key):
    return os.path.join(DATA, key + ".json")


def read(key):
    for p in (path(key), path(key) + ".bak"):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            if p == path(key) and os.path.exists(p):
                shutil.copy2(p, p + ".damaged")
    return None


def write(key, value):
    """Write to a temp file, then swap, so a crash cannot leave half a file."""
    tmp = path(key) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path(key))


class Daybook(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.win = None
        self.front = False
        self.geo_timer = 0

    def do_startup(self):
        Gtk.Application.do_startup(self)
        show = Gio.SimpleAction.new("show-board", None)
        show.connect("activate", lambda *_: self.show_board())
        self.add_action(show)

    def show_board(self):
        """Clicking any reminder lands here."""
        if self.win is None:
            self.build()
        self.set_front(True)

    def do_activate(self):
        if self.win is None:
            self.build()
        else:  # opened again from the app menu or a shortcut: toggle it
            self.set_front(not self.front)

    def build(self):
        os.makedirs(DATA, mode=0o700, exist_ok=True)
        state = {k: read(k) for k in KEYS}
        for k in KEYS:  # last known good copy, refreshed at each start
            if state[k] is not None and os.path.exists(path(k)):
                shutil.copy2(path(k), path(k) + ".bak")

        win = self.win = Gtk.ApplicationWindow(application=self, title="Daybook")
        win.set_decorated(False)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        win.stick()
        win.set_app_paintable(True)
        visual = win.get_screen().get_rgba_visual()
        if visual:
            win.set_visual(visual)

        ucm = WebKit2.UserContentManager()
        ucm.register_script_message_handler("daybook")
        ucm.connect("script-message-received::daybook", self.on_message)
        ucm.add_script(WebKit2.UserScript.new(
            "window.__STATE__=" + json.dumps(state) + ";",
            WebKit2.UserContentInjectedFrames.TOP_FRAME,
            WebKit2.UserScriptInjectionTime.START, None, None))
        view = self.view = WebKit2.WebView.new_with_user_content_manager(ucm)
        view.set_background_color(Gdk.RGBA(0, 0, 0, 0))
        view.connect("context-menu", lambda *a: True)
        view.connect("web-process-terminated", lambda *a: GLib.timeout_add(500, self.restart))
        uri = GLib.filename_to_uri(os.path.join(HERE, "ui.html"))
        if os.environ.get("DAYBOOK_NOW"):  # preview another time of day
            uri += "?now=" + os.environ["DAYBOOK_NOW"]
        view.load_uri(uri)
        win.add(view)

        display = Gdk.Display.get_default()
        area = (display.get_primary_monitor() or display.get_monitor(0)).get_workarea()
        geo = self.geo = read("window") or {}
        self.full = geo.get("full", True)
        w = min(geo.get("w", 1040), area.width - 24)
        h = min(geo.get("h", 700), area.height - 24)
        x, y = geo.get("x"), geo.get("y")
        on_screen = x is not None and any(
            m.x - w + 80 < x < m.x + m.width - 80 and m.y <= y < m.y + m.height - 40
            for m in (display.get_monitor(i).get_geometry() for i in range(display.get_n_monitors())))
        if not on_screen:
            x, y = area.x + area.width - w - 24, area.y + (area.height - h) // 2
        win.set_size_request(min(900, w), min(600, h))
        win.set_default_size(w, h)
        win.move(x, y)
        win.set_keep_below(True)
        win.connect("configure-event", self.on_configure)
        view.connect("size-allocate", self.on_size)
        view.connect("load-changed", lambda *_: self.tell("setFull", self.full))
        if self.full:
            win.maximize()  # fills the desktop but leaves the top bar and dock visible
        win.show_all()

    def tell(self, name, value):
        self.view.run_javascript("window.%s&&%s(%s)" % (name, name, json.dumps(value)), None, None)

    def on_size(self, _view, size):
        """Scale everything up with the window, so text stays readable on big screens."""
        zoom = round(max(1.0, min(size.width / 1040, size.height / 700, 3.0)), 2)
        if abs(zoom - self.view.get_zoom_level()) > 0.005:
            GLib.idle_add(self.view.set_zoom_level, zoom)

    def set_full(self, value):
        self.full = value
        if value:
            self.win.maximize()
        else:
            self.win.unmaximize()
            if "w" in self.geo:
                self.win.resize(self.geo["w"], self.geo["h"])
                self.win.move(self.geo["x"], self.geo["y"])
        self.tell("setFull", value)
        self.on_configure()

    def restart(self):
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])

    def set_front(self, value):
        self.front = value
        self.win.set_keep_below(not value)
        self.win.set_keep_above(value)
        if value:
            self.win.present_with_time(Gtk.get_current_event_time())
        elif self.win.get_window():
            self.win.get_window().lower()
        self.tell("setFront", value)

    def on_configure(self, *_):
        if self.geo_timer:
            GLib.source_remove(self.geo_timer)
        self.geo_timer = GLib.timeout_add(600, self.save_geometry)
        return False

    def save_geometry(self):
        self.geo_timer = 0
        if not self.full and not self.win.is_maximized():
            (x, y), (w, h) = self.win.get_position(), self.win.get_size()
            self.geo.update(x=x, y=y, w=w, h=h)
        self.geo["full"] = self.full
        write("window", self.geo)
        return False

    @staticmethod
    def downloads():
        d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        return d if d and os.path.isdir(d) else os.path.expanduser("~")

    def export(self, name, text):
        folder, (stem, ext) = self.downloads(), os.path.splitext(name)
        target, i = name, 2
        while os.path.exists(os.path.join(folder, target)):  # never overwrite an earlier export
            target, i = "%s-%d%s" % (stem, i, ext), i + 1
        try:
            with open(os.path.join(folder, target), "x", encoding="utf-8", newline="") as f:
                f.write(text)
            self.tell("exported", {"ok": True, "name": target, "folder": os.path.basename(folder)})
        except OSError:
            self.tell("exported", {"ok": False})

    def on_message(self, _ucm, result):
        m = json.loads(result.get_js_value().to_string())
        kind = m["type"]
        if kind == "save" and m["key"] in KEYS:
            write(m["key"], m["value"])
        elif kind == "front":
            self.set_front(bool(m["value"]))
        elif kind == "export":
            self.export(os.path.basename(m["name"]), m["text"])
        elif kind == "folder":
            Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(self.downloads()), None)
        elif kind == "full":
            self.set_full(bool(m["value"]))
        elif kind == "notify":
            n = Gio.Notification.new(m["title"])
            n.set_body(m["body"])
            n.set_default_action("app.show-board")
            if m.get("urgent"):
                n.set_priority(Gio.NotificationPriority.URGENT)
            self.send_notification(m["title"], n)
        elif kind in ("move", "resize") and not self.full:
            _s, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
            if kind == "move":
                self.win.begin_move_drag(1, x, y, Gdk.CURRENT_TIME)
            else:
                self.win.begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, 1, x, y, Gdk.CURRENT_TIME)


if __name__ == "__main__":
    GLib.set_prgname(APP_ID)
    sys.exit(Daybook().run([sys.argv[0]]))
