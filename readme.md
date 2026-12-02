📋 clipmgr

A tiny, fast clipboard history manager for Ubuntu. It runs quietly in the background, remembers your last 100 copies in a SQLite database, and pops up a clean searchable window when you press a hotkey.

Show Image Show Image Show Image Show Image Show Image

✨ Features
🕒 Always running: starts automatically at login, no tray icon or clutter
🗄️ SQLite storage: keeps the latest 100 items, easy to query or back up
⚡ Instant popup: global hotkey opens a dark, centered, searchable window
🔍 Live search: type to filter your history
📌 Pinning: pinned items stay at the top and never expire
🧹 Smart de-duplication: copying the same text again just moves it to the top
🪶 Lightweight: a single Python file, no pip dependencies
📦 Requirements

Ubuntu (GNOME) with these apt packages:

bash
sudo apt install python3-gi gir1.2-gtk-3.0 xclip

The same list is in requirements.txt. They are system packages, not pip packages, so run the script with the system python3 (not inside a plain virtualenv).

🚀 Installation
bash
git clone https://github.com/<nngeek195>/clipmgr.git
cd clipmgr
chmod +x install.sh
./install.sh

The installer will:

Install the dependencies above (asks for sudo)
Copy clipmgr.py to ~/.local/bin/clipmgr
Add an autostart entry so the watcher runs at every login
Register the global hotkey (default Ctrl+Alt+V)
Start the background watcher immediately
Use a different hotkey

Pass any GNOME-style key string to the installer:

bash
./install.sh "<Super><Shift>v"

Why not Fn+V or Super+V? The Fn key is handled inside your laptop's firmware and is never sent to Ubuntu, so no program can bind to it. Super+V is already used by GNOME for the notification panel.

🖱️ Usage

Copy things as usual, then press Ctrl+Alt+V.

Key	Action
↑ / ↓	Move through the list
Enter or click	Copy the item back to the clipboard, then paste with Ctrl+V
Ctrl+P	Pin / unpin the selected item
Ctrl+D	Delete the selected item
Esc	Close the popup
just type	Search your history
Command line
bash
clipmgr list      # print history in the terminal
clipmgr clear     # delete all unpinned history
clipmgr popup     # open the popup manually
clipmgr daemon    # run the watcher in the foreground
Query the database directly
bash
sqlite3 ~/.local/share/clipmgr/history.db \
  "SELECT id, datetime(created,'unixepoch','localtime'), substr(content,1,60) FROM clips ORDER BY created DESC;"

Schema:

sql
CREATE TABLE clips (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  content TEXT NOT NULL UNIQUE,
  created REAL NOT NULL,
  pinned  INTEGER NOT NULL DEFAULT 0
);
⚙️ How it works
 ┌────────────┐  every 0.4s   ┌──────────┐        ┌─────────────────┐
 │ clipmgr    │ ────────────► │  xclip   │ ─────► │ system clipboard│
 │ daemon     │ ◄──────────── │  (read)  │        └─────────────────┘
 └─────┬──────┘
       │ INSERT / de-duplicate / trim to 100
       ▼
 ┌────────────┐   hotkey    ┌──────────────┐
 │  SQLite DB │ ◄────────── │ clipmgr popup│  (GTK window)
 └────────────┘             └──────────────┘
The daemon polls the clipboard and stores new text in SQLite.
The popup is a separate short-lived process launched by a GNOME custom shortcut, so it works on both X11 and Wayland sessions.
⚙️ Configuration

Edit the constants at the top of clipmgr.py:

Setting	Default	Meaning
MAX_ITEMS	100	Unpinned items to keep
MAX_BYTES	200000	Ignore copies larger than this
POLL	0.4	Seconds between clipboard checks

Re-run ./install.sh after editing to deploy the change.

🔒 Privacy

clipmgr stores everything you copy as text, including passwords copied from a password manager. The database is a plain file in your home folder (~/.local/share/clipmgr/history.db). Run clipmgr clear any time to wipe it, and avoid using it on shared machines.

🛠️ Troubleshooting
Problem	Fix
No module named 'gi'	sudo apt install python3-gi gir1.2-gtk-3.0, and don't run inside a plain virtualenv
Nothing is being saved	Check which xclip, then pgrep -af "clipmgr daemon"
Hotkey does nothing	Settings → Keyboard → Custom Shortcuts → check "Clipboard History", or re-run ./install.sh with another key
Popup closes immediately	Another window is stealing focus; try again or change the hotkey
🗑️ Uninstall
bash
pkill -f "clipmgr daemon"
rm -f ~/.local/bin/clipmgr ~/.config/autostart/clipmgr.desktop
rm -rf ~/.local/share/clipmgr          # also deletes your history

Then remove the shortcut in Settings → Keyboard → Custom Shortcuts → Clipboard History.

🗺️ Limitations
Text only (images and files are not stored yet)
Selecting an item copies it to the clipboard; you press Ctrl+V yourself
Built for Ubuntu / GNOME (the installer uses gsettings for the hotkey)
📄 License

MIT. Add a LICENSE file to your repository to match this badge.