#!/usr/bin/python3
"""Daybook: a desktop calendar and daily sheet. Runs offline; data stays in this folder's data/ directory."""
import glob, http.server, json, os, re, shutil, signal, subprocess, sys, threading, time

PLAIN_ENV = dict(os.environ)  # for starting Firefox: without the two settings below, which are only for Daybook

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

# Deep focus
FOCUS_MIN, BREAK_MIN = 50, 10
HELPER = os.path.join(HERE, "focus_hosts.py")
SITES = os.path.join(DATA, "blocked-sites.txt")
SITES_START = """\
# Sites that deep focus blocks, one per line. Edit this as you like; it is read each time a session starts.
# "www." is added for you. Each Substack newsletter has its own address, so add the ones you read,
# for example: somebody.substack.com
instagram.com
whatsapp.com
web.whatsapp.com
substack.com
open.substack.com
facebook.com
m.facebook.com
messenger.com
threads.net
threads.com
x.com
twitter.com
mobile.twitter.com
reddit.com
old.reddit.com
tiktok.com
snapchat.com
web.snapchat.com
pinterest.com
"""
STREAMING_HEAD = "# Streaming"
STREAMING = STREAMING_HEAD + """ (keep this line, or an update adds these again)
netflix.com
primevideo.com
app.primevideo.com
hotstar.com
jiohotstar.com
jiocinema.com
sonyliv.com
zee5.com
mxplayer.in
disneyplus.com
hulu.com
max.com
play.max.com
hbomax.com
play.hbomax.com
tv.apple.com
crunchyroll.com
twitch.tv
"""


OLD_NOTE = "# YouTube is left out on purpose, because the study music plays there.\n"
YOUTUBE_HEAD = "# YouTube"
YOUTUBE = YOUTUBE_HEAD + """ (keep this line, or an update adds these again)
# The study music button still works. It plays its one video through youtube-nocookie.com, so leave that out.
youtube.com
m.youtube.com
music.youtube.com
youtu.be
"""


def with_updates(text):
    """Add the groups that a list made by an older version lacks. Your own edits stay."""
    text = text.replace(OLD_NOTE, "")
    for head, group in ((STREAMING_HEAD, STREAMING), (YOUTUBE_HEAD, YOUTUBE)):
        if head not in text:
            text = text.rstrip("\n") + "\n\n" + group
    return text


def prepare_sites():
    try:
        with open(SITES, encoding="utf-8") as f:
            old = f.read()
    except FileNotFoundError:
        old = None
    new = with_updates(SITES_START if old is None else old)
    if new != old:
        with open(SITES, "w", encoding="utf-8") as f:
            f.write(new)


# YouTube refuses to play inside a page that has no web address, so this one page is served to this computer only.
PLAYER = """<!DOCTYPE html><meta charset="utf-8"><title>Study music</title>
<style>html,body{margin:0;height:100%%;background:#000;color:#a9a9b0;font:15px sans-serif}
body{display:flex;flex-direction:column}iframe{flex:1;border:0}p{margin:10px;text-align:center}a{color:#b5e3ee}</style>
<iframe src="https://www.youtube-nocookie.com/embed/%(id)s?autoplay=1&rel=0" title="Study music"
 allow="autoplay; encrypted-media; fullscreen; picture-in-picture" referrerpolicy="strict-origin-when-cross-origin"></iframe>
<p>Not playing? Press play in the video, or <a href="https://youtu.be/%(id)s">open it on YouTube</a> (blocked during deep focus).</p>"""
player_url = None


class PlayerPage(http.server.BaseHTTPRequestHandler):
    video = ""

    def do_GET(self):
        body = (PLAYER % {"id": self.video}).encode()
        self.send_response(200 if self.path == "/" else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body) if self.path == "/" else 0))
        self.end_headers()
        if self.path == "/":
            self.wfile.write(body)

    def log_message(self, *_):
        pass


def music_page(url):
    """The address of the page that plays only this video. Links that are not a YouTube video open as they are."""
    global player_url
    found = re.search(r"(?:youtu\.be/|[?&]v=|/embed/)([\w-]{11})(?![\w-])", url)
    if not found:
        return url
    PlayerPage.video = found.group(1)
    if not player_url:
        try:
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PlayerPage)
        except OSError:
            return url
        threading.Thread(target=server.serve_forever, daemon=True).start()
        player_url = "http://127.0.0.1:%d/" % server.server_port
    return player_url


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


def blocked_sites():
    try:
        with open(SITES, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        text = with_updates(SITES_START)
    out = []
    for line in text.splitlines():
        site = line.split("#")[0].strip().lower().split("://")[-1].split("/")[0]  # a pasted link works too
        if site:
            out += [site] if site.startswith("www.") else [site, "www." + site]
    return list(dict.fromkeys(out))


def hosts_blocked():
    try:
        with open("/etc/hosts", encoding="utf-8", errors="replace") as f:
            return "# >>> daybook focus >>>" in f.read()
    except OSError:
        return False


class Firefox:
    """Finds the Firefox that is open now, closes it the normal way and opens it again with the same tabs."""
    PROFILES = ("snap/firefox/common/.mozilla/firefox/*", ".mozilla/firefox/*", ".config/mozilla/firefox/*")

    def __init__(self, profile, pid, command):
        self.profile, self.pid, self.command = profile, pid, command

    @classmethod
    def find(cls):
        for pattern in cls.PROFILES:
            for lock in glob.glob(os.path.join(os.path.expanduser("~"), pattern, "lock")):
                try:  # a running Firefox keeps a link called "lock" that ends in its process id
                    pid = int(os.readlink(lock).rsplit("+", 1)[1])
                    with open("/proc/%d/cmdline" % pid, "rb") as f:
                        command = [os.fsdecode(a) for a in f.read().split(b"\0")[:-1]]
                except (OSError, ValueError, IndexError):
                    continue
                if os.stat("/proc/%d" % pid).st_uid == os.getuid() and any("firefox" in os.path.basename(a) for a in command[:2]):
                    return cls(os.path.dirname(lock), pid, command)
        return None

    def keeps_tabs(self):
        """False if this Firefox clears its history on closing, or is always private: tabs could not come back."""
        try:
            with open(os.path.join(self.profile, "prefs.js"), encoding="utf-8", errors="replace") as f:
                prefs = f.read()
        except OSError:
            return False
        return not re.search(r'"(privacy\.sanitize\.sanitizeOnShutdown|browser\.privatebrowsing\.autostart)", true', prefs)

    def running(self):
        try:
            with open("/proc/%d/stat" % self.pid) as f:
                return f.read().rsplit(")", 1)[1].split()[0] != "Z"
        except OSError:
            return False

    def restart(self):
        """Returns False if Firefox would not close. It is never forced."""
        os.kill(self.pid, signal.SIGTERM)
        stop = time.monotonic() + 30
        while self.running():
            if time.monotonic() > stop:
                return False
            time.sleep(0.3)
        time.sleep(1)
        with open(os.path.join(self.profile, "prefs.js"), "a", encoding="utf-8") as f:
            f.write('user_pref("browser.sessionstore.resume_session_once", true);\n')  # Firefox resets this itself
        program, args = self.command[0], self.command[1:]
        if program.startswith("/snap/"):
            program = "/snap/bin/firefox"
        same = []  # keep only the choice of profile, not links it was first opened with
        for i, a in enumerate(args[:-1]):
            if a in ("-P", "-p", "--profile", "-profile"):
                same = [a, args[i + 1]]
        subprocess.run(["setsid", "-f", program] + same, env=PLAIN_ENV, check=True, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True


class Focus:
    """The pomodoro. The password goes to Ubuntu's own box (pkexec), never to Daybook, and is asked once
    per session: the helper it starts stays alive to block and unblock until the session ends."""

    def __init__(self, tell, notify):
        self.tell, self.notify = tell, notify
        self.proc, self.timer = None, 0
        self.phase, self.sessions, self.ends, self.note = "off", 0, 0, ""
        self.close_firefox = self.restarting = False

    def show(self):
        # The monotonic clock stops while the laptop is suspended, so sleep never counts as focus.
        left = max(0, round(self.ends - time.monotonic())) if self.phase in ("focus", "break") else 0
        self.tell("setFocus", {"phase": self.phase, "left": left, "sessions": self.sessions, "note": self.note})

    def launch(self):
        self.proc = subprocess.Popen(["pkexec", "--disable-internal-agent", "/usr/bin/python3", "-I", HELPER],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        GLib.io_add_watch(self.proc.stdout.fileno(), GLib.PRIORITY_DEFAULT,
                          GLib.IOCondition.IN | GLib.IOCondition.HUP, self.on_reply, self.proc)

    def send(self, line):
        try:
            self.proc.stdin.write((line + "\n").encode())
            self.proc.stdin.flush()
        except OSError:
            pass  # the helper is gone; on_reply deals with it

    def hang_up(self):
        try:
            self.proc.stdin.close()  # the helper unblocks everything, then exits
        except OSError:
            pass

    def ask_firefox(self, again):
        firefox = Firefox.find()
        if firefox:
            self.tell("askFox", {"again": again, "keeps": firefox.keeps_tabs()})
        return bool(firefox)

    def restart_firefox(self):
        firefox = Firefox.find()
        if self.restarting or self.phase != "focus" or not firefox or not firefox.keeps_tabs():
            return
        self.restarting, self.note = True, "Restarting Firefox..."
        self.show()

        def work():
            try:
                note = "" if firefox.restart() else "Firefox didn't close. Close it yourself"
            except (OSError, subprocess.SubprocessError):
                note = "Couldn't reopen Firefox. Open it yourself"
            GLib.idle_add(done, note)

        def done(note):
            self.restarting = False
            if self.phase in ("focus", "break"):
                self.note = note
                self.show()
        threading.Thread(target=work, daemon=True).start()

    def start(self, close=None):
        """close: restart Firefox once the sites are blocked. None means the person has not been asked yet."""
        if self.proc or self.phase not in ("off", "stale"):
            return
        if self.phase == "off" and close is None and self.ask_firefox(False):
            return
        self.close_firefox = bool(close)
        cleaning = self.phase == "stale"
        self.phase, self.sessions, self.note = "cleaning" if cleaning else "starting", 0, ""
        try:
            self.launch()
        except OSError:
            self.phase, self.note = "stale" if cleaning else "off", "Couldn't ask for your password"
            return self.show()
        if cleaning:
            self.hang_up()
        else:
            self.send("block " + " ".join(blocked_sites()))
        self.show()

    def begin(self, phase, minutes):
        self.phase, self.ends = phase, time.monotonic() + minutes * 60
        self.show()

    def on_reply(self, fd, _cond, proc):
        data = os.read(fd, 4096)
        if not data:
            self.on_exit(proc)
            return False
        for line in data.decode(errors="replace").splitlines():
            if line.startswith("error") and proc is self.proc:
                self.end("Couldn't change the blocked sites")
            elif line == "blocked" and self.phase == "starting":
                self.begin("focus", FOCUS_MIN)
                self.timer = GLib.timeout_add(1000, self.tick)
                if self.close_firefox:  # only now, so cancelling the password leaves Firefox alone
                    self.restart_firefox()
        return True

    def on_exit(self, proc):
        proc.stdout.close()
        proc.wait()
        if proc is not self.proc:
            return
        self.proc = None
        was = self.phase
        self.stop_timer()
        self.phase = "stale" if hosts_blocked() else "off"
        if was == "starting":
            self.note = "Not started: no password given"
        elif was in ("focus", "break"):
            self.note = "Focus stopped unexpectedly"
        self.show()

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def tick(self):
        if time.monotonic() >= self.ends:
            if self.phase == "focus":
                self.sessions += 1
                self.note = ""
                self.send("unblock")
                self.begin("break", BREAK_MIN)
                self.notify("Take %d minutes" % BREAK_MIN, "Session %d done. Your sites are open again." % self.sessions)
            else:
                self.send("block " + " ".join(blocked_sites()))
                self.begin("focus", FOCUS_MIN)
                asked = self.ask_firefox(True)
                self.notify("Back to work", "Break over. Your sites are blocked for %d minutes.%s"
                            % (FOCUS_MIN, " Click here to clear open tabs." if asked else ""))
        else:
            self.show()
        return True

    def end(self, note=""):
        if self.phase not in ("starting", "focus", "break"):
            return
        self.stop_timer()
        self.hang_up()
        self.phase, self.note = "ending", note
        self.show()

    def check_stale(self):
        """A power cut mid-session leaves the block behind. Offer to clear it."""
        if self.phase == "off" and hosts_blocked():
            self.phase, self.note = "stale", "Left over from last time"
            self.show()
        return False


class Daybook(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.win = None
        self.front = False
        self.geo_timer = 0
        self.focus = Focus(self.tell, self.notify)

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

        prepare_sites()
        GLib.timeout_add(3000, self.focus.check_stale)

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

    def notify(self, title, body, urgent=False):
        n = Gio.Notification.new(title)
        n.set_body(body)
        n.set_default_action("app.show-board")
        if urgent:
            n.set_priority(Gio.NotificationPriority.URGENT)
        self.send_notification(title, n)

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
            self.notify(m["title"], m["body"], m.get("urgent"))
        elif kind == "music" and m["url"].startswith("https://"):
            if self.front:  # otherwise the browser would open behind the board
                self.set_front(False)
            Gio.AppInfo.launch_default_for_uri(music_page(m["url"]), None)
        elif kind == "focus-start":
            self.focus.start(m.get("close"))
        elif kind == "fox-restart":
            self.focus.restart_firefox()
        elif kind == "focus-end":
            self.focus.end()
        elif kind in ("move", "resize") and not self.full:
            _s, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
            if kind == "move":
                self.win.begin_move_drag(1, x, y, Gdk.CURRENT_TIME)
            else:
                self.win.begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, 1, x, y, Gdk.CURRENT_TIME)


if __name__ == "__main__":
    GLib.set_prgname(APP_ID)
    sys.exit(Daybook().run([sys.argv[0]]))
