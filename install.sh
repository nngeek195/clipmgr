#!/usr/bin/env bash
# Installs clipmgr: dependencies, autostart on login, and a global hotkey.
# Usage: ./install.sh [hotkey]      default hotkey: <Control><Alt>v
set -euo pipefail

HOTKEY="${1:-<Control><Alt>v}"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
BIN="$HOME/.local/bin/clipmgr"

# Always use the system Python (GTK bindings are not visible inside a venv)
PY=/usr/bin/python3

MISSING=""
for p in python3-gi gir1.2-gtk-3.0 xclip; do
  dpkg -s "$p" >/dev/null 2>&1 || MISSING="$MISSING $p"
done
if [ -n "$MISSING" ]; then
  echo "==> Installing:$MISSING (needs sudo)"
  # a broken third-party repo can make 'apt update' fail; that must not stop us
  sudo apt-get update -qq || echo "   (apt update reported errors from other repos; continuing)"
  sudo apt-get install -y $MISSING
else
  echo "==> Dependencies already installed"
fi

echo "==> Installing clipmgr to $BIN"
mkdir -p "$HOME/.local/bin" "$HOME/.config/autostart"
# force the system python in the shebang, even if a venv is active
sed '1s|.*|#!/usr/bin/python3|' "$SRC_DIR/clipmgr.py" > "$BIN"
chmod 755 "$BIN"

echo "==> Enabling autostart at login"
cat > "$HOME/.config/autostart/clipmgr.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Clipboard History Daemon
Exec=$BIN daemon
X-GNOME-Autostart-enabled=true
NoDisplay=true
EOF

echo "==> Registering hotkey $HOTKEY"
"$PY" - "$HOTKEY" "$BIN popup" <<'PY'
import ast, subprocess, sys
hotkey, command = sys.argv[1:3]
base = "org.gnome.settings-daemon.plugins.media-keys"
path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clipmgr/"
raw = subprocess.check_output(["gsettings", "get", base, "custom-keybindings"]).decode()
current = ast.literal_eval(raw.replace("@as ", "").strip())
if path not in current:
    current.append(path)
subprocess.check_call(["gsettings", "set", base, "custom-keybindings", str(current)])
schema = f"{base}.custom-keybinding:{path}"
for key, val in (("name", "Clipboard History"), ("command", command), ("binding", hotkey)):
    subprocess.check_call(["gsettings", "set", schema, key, val])
PY

echo "==> Starting the daemon now"
pkill -f "clipmgr daemon" 2>/dev/null || true
nohup "$BIN" daemon >/dev/null 2>&1 &

echo
echo "Done. Copy something, then press $HOTKEY to open the history."
echo "Database: ~/.local/share/clipmgr/history.db  (try: clipmgr list)"
