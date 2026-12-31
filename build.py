"""Packs src/ and fonts/ into one file: daybook-install.sh. Run it after changing anything in src/."""
import base64, os
D=os.path.dirname(os.path.abspath(__file__))+'/'
R=D+'fonts/'
b=lambda p:base64.b64encode(open(p,'rb').read()).decode()
F=[('Gabarito','gabarito-latin-wght-normal.woff2','400 900'),
('Shantell Sans','shantell-sans-latin-wght-normal.woff2','300 800'),
('DM Mono','dm-mono-latin-400-normal.woff2','400'),
('Dela Gothic One','dela-gothic-one-latin-400-normal.woff2','400')]
css=''.join('@font-face{font-family:"%s";font-weight:%s;src:url(data:font/woff2;base64,%s) format("woff2")}\n'%(n,w,b(R+p)) for n,p,w in F)
ui=open(D+'src/ui.html').read().replace('/*FONTS*/',css)
icon='''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><rect x="8" y="8" width="112" height="112" rx="28" fill="#0a5fa8"/><path d="M34 26h60v72l-7.5-6-7.5 6-7.5-6-7.5 6-7.5-6-7.5 6-7.5-6-7.5 6z" fill="#fdfcf7"/><path d="M44 42h40M44 54h26" stroke="#9aa5ad" stroke-width="5" stroke-linecap="round"/><path d="M52 74l9 9 18-19" fill="none" stroke="#b52a5c" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>'''
sh=r'''#!/usr/bin/env bash
# Daybook installer for Ubuntu 22.04 or newer.
#   Install or update:  bash daybook-install.sh
#   Remove the app:     bash daybook-install.sh --uninstall   (your entries are kept)
set -euo pipefail
ID=local.daybook.Widget
APP="$HOME/.local/share/daybook"
MENU="$HOME/.local/share/applications/$ID.desktop"
AUTO="$HOME/.config/autostart/$ID.desktop"

if [ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ]; then
  echo "Please run this without sudo. It asks for your password only if it needs to."; exit 1
fi
stop() { [ -f "$APP/daybook.py" ] && pkill -u "$(id -u)" -f "$APP/daybook.py" && sleep 1 || true; }

if [ "${1:-}" = "--uninstall" ]; then
  stop
  if grep -q '^# >>> daybook focus >>>' /etc/hosts; then
    echo "Deep focus left some sites blocked. Unblocking them needs your password."
    sudo /usr/bin/python3 -I "$APP/focus_hosts.py" < /dev/null
  fi
  rm -f "$MENU" "$AUTO" "$APP/daybook.py" "$APP/focus_hosts.py" "$APP/news.py" "$APP/ui.html" "$APP/icon.svg"
  echo "Daybook removed. Your entries are still in $APP/data"; exit 0
fi

ready() { /usr/bin/python3 - <<'PY' 2>/dev/null
import gi
gi.require_version("Gtk", "3.0")
try: gi.require_version("WebKit2", "4.1")
except ValueError: gi.require_version("WebKit2", "4.0")
from gi.repository import Gtk, WebKit2
PY
}
if ! ready; then
  echo "Installing the pieces Ubuntu needs to show the widget..."
  sudo apt-get update
  sudo apt-get install -y python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
  ready || { echo "The WebKit libraries did not load. Nothing was installed."; exit 1; }
fi
if ! command -v pkexec >/dev/null; then
  echo "Installing Ubuntu's password box, which deep focus uses..."
  sudo apt-get install -y pkexec || sudo apt-get install -y policykit-1 || echo "Not installed. Everything except deep focus will work."
fi

stop
mkdir -p "$APP/data" "$(dirname "$MENU")" "$(dirname "$AUTO")"
chmod 700 "$APP/data"
base64 -d > "$APP/daybook.py" <<'B64'
@PY@
B64
base64 -d > "$APP/focus_hosts.py" <<'B64'
@HOSTS@
B64
base64 -d > "$APP/news.py" <<'B64'
@NEWS@
B64
base64 -d > "$APP/ui.html" <<'B64'
@UI@
B64
base64 -d > "$APP/icon.svg" <<'B64'
@ICON@
B64
cat > "$MENU" <<EOF
[Desktop Entry]
Type=Application
Name=Daybook
Comment=Calendar, daily receipt, goals and notes
Exec=/usr/bin/python3 "$APP/daybook.py"
Icon=$APP/icon.svg
Terminal=false
Categories=Utility;
StartupWMClass=$ID
EOF
{ sed '/^Exec=/s/$/ --background/' "$MENU"; echo "X-GNOME-Autostart-Delay=3"; } > "$AUTO"

if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
  setsid /usr/bin/python3 "$APP/daybook.py" >/dev/null 2>&1 < /dev/null &
fi
echo "Done. Daybook is on your desktop and will open by itself every time you log in."
echo "Close it with the Close button. Open 'Daybook' from the app menu to start it again or bring it forward."
'''
w=lambda t:'\n'.join(t[i:i+76] for i in range(0,len(t),76))
sh=sh.replace('@PY@',w(b(D+'src/daybook.py'))).replace('@HOSTS@',w(b(D+'src/focus_hosts.py'))).replace('@NEWS@',w(b(D+'src/news.py'))).replace('@UI@',w(base64.b64encode(ui.encode()).decode())).replace('@ICON@',w(base64.b64encode(icon.encode()).decode()))
open(D+'daybook-install.sh','w').write(sh)
