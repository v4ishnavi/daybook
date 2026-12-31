#!/usr/bin/python3
"""Daybook: a desktop calendar and daily sheet. Runs offline; data stays in this folder's data/ directory."""
import glob, http.server, json, os, re, shutil, signal, subprocess, sys, threading, time, urllib.error, urllib.request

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
from gi.repository import Gdk, GdkX11, Gio, GLib, Gtk, WebKit2

import news

APP_ID = "local.daybook.Widget"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
KEYS = ("days", "settings", "vision")

# Deep focus
FOCUS_MIN, BREAK_MIN = 50, 10
EXTRA_MIN = 10  # the "+10 min" button
LOCK_MIN = 10   # the bedtime lock, which can't be ended early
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


def hosts_state():
    """(blocked, hold time): whether Daybook's block is in /etc/hosts, and until when a bedtime lock holds it."""
    try:
        with open("/etc/hosts", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return False, 0
    hold = re.search(r"^# hold until (\d+)$", text, re.M)
    return "# >>> daybook focus >>>" in text, int(hold.group(1)) if hold else 0


SOUNDS = ("/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga", "/usr/share/sounds/freedesktop/stereo/complete.oga",
          "/usr/share/sounds/Yaru/stereo/complete.oga")
DOC_URL = re.compile(r"https://script\.google\.com/macros/s/[\w-]+/exec")


def post_doc(url, payload):
    """Sends one day to the script in the person's Google Doc. Returns (ok, why not), or (True, script version)."""
    if not DOC_URL.fullmatch(url or ""):
        return False, "That isn't a Web app link"
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "text/plain;charset=utf-8"})
    try:  # Google answers with a redirect, which urllib follows as a GET: that is how Apps Script works
        with urllib.request.urlopen(req, timeout=40) as r:
            body = r.read(4000).decode("utf-8", "replace").strip()
    except urllib.error.HTTPError as e:
        return False, "Google said %d. Check the link" % e.code
    except (OSError, ValueError):
        return False, "No internet connection. It tries again later"
    if body in ("ok", "ok 2"):
        return True, body[3:] or "1"  # the script's version: 2 can replace a day it already has
    if body == "wrong key":
        return False, "The script has an old key. Copy the script again"
    if "<html" in body.lower():
        return False, 'Set "Who has access" to Anyone, then deploy again'
    return False, "Unexpected answer from Google"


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
    """The pomodoro, and the bedtime lock. The password goes to Ubuntu's own box (pkexec), never to Daybook,
    and is asked once per session: the helper it starts stays alive to block and unblock until the session ends."""

    def __init__(self, app):
        self.app, self.tell, self.notify = app, app.tell, app.notify
        self.proc, self.timer = None, 0
        self.phase, self.sessions, self.ends, self.note = "off", 0, 0, ""
        self.mode, self.started, self.bonus, self.until = "pomodoro", 0, False, 0
        self.close_firefox = self.restarting = False

    def show(self):
        # The monotonic clock stops while the laptop is suspended, so sleep never counts as focus.
        left = max(0, round(self.ends - time.monotonic())) if self.phase in ("focus", "break", "lock") else 0
        self.tell("setFocus", {"phase": self.phase, "left": left, "sessions": self.sessions, "note": self.note,
                               "until": self.until})

    def log(self, **what):
        """What goes into today's insights."""
        self.tell("focusLog", what)

    def focused(self):
        return max(0, round((time.monotonic() - self.started) / 60))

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

    def ask_firefox(self, mode):
        """The pop-up with a quote. For the bedtime lock it shows even without Firefox."""
        firefox = Firefox.find()
        if firefox or mode == "lock":
            self.app.pop("askFox", {"mode": mode, "open": bool(firefox), "keeps": bool(firefox and firefox.keeps_tabs())},
                         auto=mode == "again")
        return bool(firefox)

    def restart_firefox(self):
        firefox = Firefox.find()
        if self.restarting or self.phase not in ("focus", "lock") or not firefox or not firefox.keeps_tabs():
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
            if self.phase in ("focus", "break", "lock"):
                self.note = note
                self.show()
        threading.Thread(target=work, daemon=True).start()

    def start(self, close=None, mode="pomodoro"):
        """close: restart Firefox once the sites are blocked. None means the person has not been asked yet."""
        if self.proc or self.phase not in ("off", "stale"):
            return
        if self.phase == "off" and mode == "pomodoro" and close is None and self.ask_firefox("start"):
            return
        self.close_firefox, self.mode = bool(close), "lock" if mode == "lock" else "pomodoro"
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
        if phase == "focus":
            self.started = time.monotonic()
        self.show()

    def on_reply(self, fd, _cond, proc):
        data = os.read(fd, 4096)
        if not data:
            self.on_exit(proc)
            return False
        for line in data.decode(errors="replace").splitlines():
            if line.startswith("error") and proc is self.proc:
                self.end("Couldn't change the blocked sites", force=True)
            elif line == "blocked" and self.phase == "starting":
                if self.mode == "lock":
                    self.send("hold %d" % (LOCK_MIN * 60))  # quitting Daybook won't end it either
                    self.begin("lock", LOCK_MIN)
                    self.log(lock=1)
                else:
                    self.bonus = False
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
        self.phase = "off"
        if was == "starting":
            self.note = "Not started: no password given"
        elif was in ("focus", "break", "lock"):
            self.note = "Focus stopped unexpectedly"
        self.check_stale(quiet=True)
        self.show()

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def tick(self):
        if time.monotonic() < self.ends:
            self.show()
        elif self.phase == "focus":
            if not self.bonus:
                self.sessions += 1
            self.log(mins=self.focused(), done=not self.bonus)
            self.note = ""
            self.send("unblock")
            self.begin("break", BREAK_MIN)
            self.app.ring()
            self.app.pop("sessionDone", {"sessions": self.sessions, "bonus": self.bonus, "brk": BREAK_MIN,
                                         "extra": EXTRA_MIN}, auto=True)
            self.notify("Take %d minutes" % BREAK_MIN, "Session %d done. Your sites are open again." % self.sessions)
        elif self.phase == "break":
            self.bonus = False
            self.send("block " + " ".join(blocked_sites()))
            self.begin("focus", FOCUS_MIN)
            self.app.ring()
            asked = self.ask_firefox("again")
            self.notify("Back to work", "Break over. Your sites are blocked for %d minutes.%s"
                        % (FOCUS_MIN, " Click here to clear open tabs." if asked else ""))
        elif self.phase == "lock":
            self.send("unblock")
            self.stop_timer()
            self.hang_up()
            self.phase, self.note = "ending", ""
            self.show()
            self.notify("Lock over", "Your sites are open again. Now go to sleep.")
        return True

    def extend(self):
        """Ten more minutes: added to the session, or straight back to focus from a break."""
        if self.phase == "focus":
            self.ends += EXTRA_MIN * 60
        elif self.phase == "break":
            self.send("block " + " ".join(blocked_sites()))
            self.bonus = True  # counts as more of the same session
            self.begin("focus", EXTRA_MIN)
        else:
            return
        self.log(extended=1)
        self.show()

    def end(self, note="", force=False):
        if self.phase not in ("starting", "focus", "break") and not (force and self.phase == "lock"):
            return  # the bedtime lock can't be ended early
        if self.phase == "focus":
            self.log(mins=self.focused())
        self.stop_timer()
        self.hang_up()
        self.phase, self.note = "ending", note
        self.show()

    def check_stale(self, quiet=False):
        """A power cut mid-session leaves the block behind. Offer to clear it, unless a bedtime lock still holds."""
        if self.phase not in ("off", "held"):
            return False
        blocked, until = hosts_state()
        if until > time.time():
            self.phase, self.until, self.note = "held", until, ""
            GLib.timeout_add_seconds(5, self.check_stale)
        elif blocked:
            self.phase, self.until = "stale", 0
            if not quiet:
                self.note = "Left over from last time"
        else:
            self.phase, self.until = "off", 0
        if not quiet:
            self.show()
        return False


def gnome_displays():
    """GNOME's own list of screens in use, as (x, y, how many screens show it, is the laptop's own one of them)."""
    try:
        _serial, monitors, logical, _props = Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
            "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig", "org.gnome.Mutter.DisplayConfig",
            "GetCurrentState", None, None, Gio.DBusCallFlags.NO_AUTO_START, 1000, None).unpack()
    except GLib.Error:  # not GNOME
        return []
    own = {tuple(spec) for spec, _modes, props in monitors if props.get("is-builtin")}
    return sorted((m[0], m[1], len(m[5]), any(tuple(spec) in own for spec in m[5])) for m in logical)


def find_screens(display):
    """Returns the laptop's own screen (None if there is none, or the lid is shut) and whether another is in use too.
    Join Displays: two areas, one of them the laptop's. Mirror: one area, shown on both."""
    areas = sorted((display.get_monitor(i) for i in range(display.get_n_monitors())),
                   key=lambda m: (m.get_geometry().x, m.get_geometry().y))
    gnome = gnome_displays()
    if len(gnome) == len(areas):  # matched by order, because scaling can make the two sets of positions differ
        own = next((m for m, g in zip(areas, gnome) if g[3]), None)
        return own, own is not None and sum(g[2] for g in gnome) > 1
    own = next((m for m in areas if (m.get_model() or "").startswith(("eDP", "LVDS", "DSI"))), None)
    return own, own is not None and len(areas) > 1


class Daybook(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.win = None
        self.above = False  # held in front of everything, only while a pop-up needs you
        self.geo_timer = 0
        self.screen_timer = 0
        self.reading = threading.Lock()
        self.focus = Focus(self)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        show = Gio.SimpleAction.new("show-board", None)
        show.connect("activate", lambda *_: self.show_board())
        self.add_action(show)

    def show_board(self):
        """Clicking any reminder lands here."""
        if self.win is None:
            self.build()
        self.raise_board()

    def do_activate(self):
        if self.win is None:
            self.build()
            if "--background" not in sys.argv:  # you opened it, rather than your computer at login
                self.raise_board()
        else:  # opened again from the app menu or the dock
            self.raise_board()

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
        win.connect("delete-event", self.on_delete)

        display = Gdk.Display.get_default()
        own, self.docked = find_screens(display)
        area = (own or display.get_primary_monitor() or display.get_monitor(0)).get_workarea()
        geo = self.geo = read("window") or {}
        self.choice = geo.get("full", True)  # what you picked; with a second screen the board fills the laptop's anyway
        self.full = self.choice or self.docked
        w = min(geo.get("w", 1040), area.width - 24)
        h = min(geo.get("h", 700), area.height - 24)
        x, y = geo.get("x"), geo.get("y")
        on_screen = x is not None and any(
            m.x - w + 80 < x < m.x + m.width - 80 and m.y <= y < m.y + m.height - 40
            for m in (display.get_monitor(i).get_geometry() for i in range(display.get_n_monitors())))
        if self.full or not on_screen:
            x, y = area.x + area.width - w - 24, area.y + (area.height - h) // 2
        win.set_size_request(min(900, w), min(600, h))
        win.set_default_size(w, h)
        win.move(x, y)
        if "--background" in sys.argv:
            win.set_focus_on_map(False)
            win.set_keep_below(True)
            GLib.timeout_add(1000, self.settle_behind)
        win.connect("notify::is-active", lambda *_: self.tell("setFront", win.is_active()))
        win.connect("configure-event", self.on_configure)
        view.connect("size-allocate", self.on_size)
        view.connect("load-changed", lambda *_: self.tell("setFull", self.full))
        if self.full:
            win.maximize()  # fills the desktop but leaves the top bar and dock visible
        win.show_all()
        win.get_screen().connect("monitors-changed", self.on_screens)

    def on_screens(self, *_):
        """A screen was plugged in, unplugged, joined or mirrored. Waits for GNOME to finish moving windows itself."""
        if self.screen_timer:
            GLib.source_remove(self.screen_timer)
        self.screen_timer = GLib.timeout_add(1500, self.settle)

    def settle(self):
        self.screen_timer = 0
        if not self.win.get_visible():
            return False
        own, docked = find_screens(Gdk.Display.get_default())
        if docked != self.docked:
            self.docked = docked
            full = docked or self.choice
            if full != self.full:
                self.fill(full)
        if self.full and own:
            self.go_to(own)
        return False

    def go_to(self, monitor):
        """Moves the full-size board to this screen. A maximized window can't be moved, so it shrinks for a moment."""
        area, (x, y), (w, h) = monitor.get_geometry(), self.win.get_position(), self.win.get_size()
        if area.x <= x + w // 2 < area.x + area.width and area.y <= y + h // 2 < area.y + area.height:
            return
        self.win.unmaximize()
        self.win.move(area.x + 40, area.y + 40)
        GLib.timeout_add(300, lambda: self.full and self.win.maximize() and False)

    def tell(self, name, value):
        self.view.run_javascript("window.%s&&%s(%s)" % (name, name, json.dumps(value)), None, None)

    def pop(self, name, value, auto=False):
        """Shows a pop-up in front of other windows. back: send the board back down once it is answered."""
        back = not self.win.is_active()
        if back:
            self.hold_front()
        self.tell(name, dict(value, back=back, auto=auto))

    def ring(self):
        for player in ("paplay", "pw-play"):
            if shutil.which(player):
                for sound in SOUNDS:
                    if os.path.exists(sound):
                        subprocess.Popen([player, sound], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return
        if shutil.which("canberra-gtk-play"):
            subprocess.Popen(["canberra-gtk-play", "-i", "alarm-clock-elapsed"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            self.tell("beep", 1)  # the board plays a tone itself

    def in_background(self, work, *args):
        def run():
            for name, value in work(*args):
                GLib.idle_add(self.tell, name, value)
        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def doc_test(url, key):
        ok, why = post_doc(url, {"key": key, "test": True})
        yield "docTest", {"ok": ok, "why": "" if ok else why, "ver": int(why) if ok else 0, "url": url}

    @staticmethod
    def doc_send(url, items):
        for item in items:
            ok, why = post_doc(url, item["payload"])
            yield "docSent", {"day": item["day"], "ok": ok, "why": "" if ok else why, "ver": int(why) if ok else 0,
                              "hash": item.get("hash")}
            if not ok:
                break
        yield "docDone", True

    def get_news(self, doc, force):
        """Shows what was saved last time at once, then anything newer. doc: the link to your own news doc, if any."""
        if not self.reading.acquire(blocking=False):
            return  # already on its way
        try:
            memory = read("news") or {}
            if memory.get("news"):
                yield "setNews", dict(memory["news"], busy=True)
            found, memory = news.digest(memory, doc=doc, force=force)
            write("news", memory)
            yield "setNews", found
        except Exception:  # whatever a feed sends, the board must not wait for ever
            yield "setNews", {"items": None, "missing": [], "all": True}
            raise
        finally:
            self.reading.release()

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
        self.choice = value
        self.fill(value)

    def fill(self, value):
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
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "--background"])

    def on_delete(self, *_):
        """Alt+F4 and the like: the board saves what you just typed, then asks to close."""
        self.tell("closeBoard", True)
        GLib.timeout_add(1500, self.close_board)  # in case the page does not answer
        return True

    def close_board(self):
        """Closes Daybook. During focus it only hides, because quitting would end the session and unblock the sites."""
        if not self.win.get_visible():
            return False
        if self.focus.phase in ("starting", "focus", "break", "lock"):
            self.release()
            self.win.hide()
            self.notify("Daybook is hidden", "Your timer is still running. Open Daybook to see it.")
        else:
            self.save_geometry()
            self.quit()
        return False

    def raise_board(self):
        """Brings the board up like any other app: windows you click next can cover it again."""
        if not self.win.get_visible():
            self.on_screens()  # they may have changed while it was hidden
        self.win.show()
        self.win.present_with_time(GdkX11.x11_get_server_time(self.win.get_window()))

    def hold_front(self):
        """For pop-ups: stays above everything until it is answered."""
        self.above = True
        self.win.set_keep_above(True)
        self.raise_board()

    def release(self):
        if self.above:
            self.above = False
            self.win.set_keep_above(False)

    def settle_behind(self):
        """At login the board starts under everything. From then on it is an ordinary window."""
        self.win.set_keep_below(False)
        if not self.above and not self.win.is_active():
            self.win.get_window().lower()
        return False

    def send_back(self):
        """Puts the board behind your other windows, like a wallpaper. Click it, or its dock icon, to bring it up."""
        self.release()
        if self.win.get_window():
            self.win.get_window().lower()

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
        self.geo["full"] = self.choice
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
            self.hold_front() if m["value"] else self.send_back()
        elif kind == "close":
            self.close_board()
        elif kind == "export":
            self.export(os.path.basename(m["name"]), m["text"])
        elif kind == "folder":
            Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(self.downloads()), None)
        elif kind == "full":
            self.set_full(bool(m["value"]))
        elif kind == "notify":
            self.notify(m["title"], m["body"], m.get("urgent"))
        elif kind == "music" and m["url"].startswith("https://"):
            self.release()  # otherwise the browser would open behind the board
            Gio.AppInfo.launch_default_for_uri(music_page(m["url"]), None)
        elif kind == "news":
            self.in_background(self.get_news, str(m.get("doc") or ""), bool(m.get("force")))
        elif kind == "open" and m["url"].startswith("https://"):
            self.release()
            Gio.AppInfo.launch_default_for_uri(m["url"], None)
        elif kind == "focus-start":
            self.focus.start(m.get("close"), m.get("mode", "pomodoro"))
        elif kind == "lock-ask":
            if self.focus.phase == "off":
                self.focus.ask_firefox("lock")
        elif kind == "focus-extend":
            self.focus.extend()
        elif kind == "doc-test":
            self.in_background(self.doc_test, m["url"], m["key"])
        elif kind == "doc-send":
            self.in_background(self.doc_send, m["url"], m["items"][:60])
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
