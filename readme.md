<div align="center">

# 📋 clipmgr

**A tiny, fast clipboard history manager for Ubuntu.**
Remembers your last 100 copies in SQLite and shows them in a searchable popup with one hotkey.

[![Platform](https://img.shields.io/badge/platform-Ubuntu%20%2F%20GNOME-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://ubuntu.com)
[![Python](https://img.shields.io/badge/python-3.8%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)
[![GTK](https://img.shields.io/badge/UI-GTK%203-4A86CF?style=for-the-badge&logo=gtk&logoColor=white)](https://www.gtk.org)
[![SQLite](https://img.shields.io/badge/storage-SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f?style=for-the-badge)](#-license)

[Features](#-features) •
[Install](#-installation) •
[Usage](#-usage) •
[How it works](#-how-it-works) •
[Troubleshooting](#-troubleshooting)

</div>

---

## ✨ Features

| | Feature | Description |
|---|---|---|
| 🕒 | **Always running** | Starts automatically at login, with no tray icon or clutter |
| 🗄️ | **SQLite storage** | Keeps the latest 100 items, easy to query or back up |
| ⚡ | **Instant popup** | A global hotkey opens a dark, centered, searchable window |
| 🔍 | **Live search** | Just start typing to filter your history |
| 📌 | **Pinning** | Pinned items stay on top and never expire |
| 🧹 | **De-duplication** | Copying the same text again just moves it to the top |
| 🪶 | **Lightweight** | One Python file, zero pip dependencies |

## 📦 Requirements

- Ubuntu with GNOME (X11 or Wayland)
- The following apt packages (also listed in [`requirements.txt`](requirements.txt)):

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 xclip
```

> [!NOTE]
> These are **system packages, not pip packages**. Run clipmgr with the system `python3`, not inside a plain virtualenv, because a venv cannot see the GTK bindings.

## 🚀 Installation

```bash
git clone https://github.com/nngeek195/clipmgr.git
cd clipmgr
chmod +x install.sh
./install.sh
```

The installer will:

1. ✅ Install any missing dependencies (asks for `sudo`)
2. ✅ Copy `clipmgr.py` to `~/.local/bin/clipmgr`
3. ✅ Add an autostart entry so the watcher runs at every login
4. ✅ Register the global hotkey (default <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>V</kbd>)
5. ✅ Start the background watcher immediately

<details>
<summary><b>🎹 Use a different hotkey</b></summary>

<br>

Pass any GNOME-style key string to the installer:

```bash
./install.sh "<Super><Shift>v"
```

</details>

> [!IMPORTANT]
> **Why not <kbd>Fn</kbd> + <kbd>V</kbd> or <kbd>Super</kbd> + <kbd>V</kbd>?**
> The <kbd>Fn</kbd> key is handled inside the laptop's firmware and is never sent to Ubuntu, so no program can bind to it. <kbd>Super</kbd> + <kbd>V</kbd> is already used by GNOME for the notification panel.

## 🖱️ Usage

Copy things as usual, then press <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>V</kbd>.

| Key | Action |
|:---|:---|
| <kbd>↑</kbd> / <kbd>↓</kbd> | Move through the list |
| <kbd>Enter</kbd> or click | Copy the item back to the clipboard, then paste with <kbd>Ctrl</kbd> + <kbd>V</kbd> |
| <kbd>Ctrl</kbd> + <kbd>P</kbd> | Pin / unpin the selected item |
| <kbd>Ctrl</kbd> + <kbd>D</kbd> | Delete the selected item |
| <kbd>Esc</kbd> | Close the popup |
| *just type* | Search your history |

### 💻 Command line

```bash
clipmgr list      # print history in the terminal
clipmgr clear     # delete all unpinned history
clipmgr popup     # open the popup manually
clipmgr daemon    # run the watcher in the foreground
```

<details>
<summary><b>🗃️ Query the database directly</b></summary>

<br>

```bash
sqlite3 ~/.local/share/clipmgr/history.db \
  "SELECT id, datetime(created,'unixepoch','localtime'), substr(content,1,60)
   FROM clips ORDER BY created DESC;"
```

Schema:

```sql
CREATE TABLE clips (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  content TEXT NOT NULL UNIQUE,
  created REAL NOT NULL,
  pinned  INTEGER NOT NULL DEFAULT 0
);
```

</details>

## ⚙️ How it works

```mermaid
flowchart LR
    CB[("System clipboard")] -- "read every 0.4 s via xclip" --> D["clipmgr daemon"]
    D -- "insert, de-duplicate, trim to 100" --> DB[("SQLite database")]
    K(["Hotkey"]) --> P["clipmgr popup (GTK)"]
    DB --> P
    P -- "selected item" --> CB
```

- The **daemon** polls the clipboard and stores new text in SQLite.
- The **popup** is a separate short-lived process launched by a GNOME custom shortcut, so it works on both X11 and Wayland sessions.

## 🔧 Configuration

Edit the constants at the top of `clipmgr.py`:

| Setting | Default | Meaning |
|:---|:---:|:---|
| `MAX_ITEMS` | `100` | Unpinned items to keep |
| `MAX_BYTES` | `200000` | Ignore copies larger than this |
| `POLL` | `0.4` | Seconds between clipboard checks |

Re-run `./install.sh` after editing to deploy the change.

## 🔒 Privacy

> [!WARNING]
> clipmgr stores **everything you copy as text**, including passwords copied from a password manager. The database is a plain file at `~/.local/share/clipmgr/history.db`. Run `clipmgr clear` any time to wipe it, and avoid using it on shared machines.

## 🛠️ Troubleshooting

| Problem | Fix |
|:---|:---|
| `No module named 'gi'` | `sudo apt install python3-gi gir1.2-gtk-3.0`, and don't run inside a plain virtualenv |
| `apt update` errors about other repositories | Harmless for clipmgr, the installer continues. Broken third-party repos are a separate issue on your system |
| Nothing is being saved | Check `which xclip`, then `pgrep -af "clipmgr daemon"` |
| Hotkey does nothing | Settings → Keyboard → Custom Shortcuts → check **Clipboard History**, or re-run `./install.sh` with another key |
| Popup closes immediately | Another window is stealing focus. Try again or change the hotkey |

## 🗑️ Uninstall

```bash
pkill -f "clipmgr daemon"
rm -f ~/.local/bin/clipmgr ~/.config/autostart/clipmgr.desktop
rm -rf ~/.local/share/clipmgr          # also deletes your history
```

Then remove the shortcut in **Settings → Keyboard → Custom Shortcuts → Clipboard History**.

## 🗺️ Limitations

- Text only (images and files are not stored yet)
- Selecting an item copies it to the clipboard, and you press <kbd>Ctrl</kbd> + <kbd>V</kbd> yourself
- Built for Ubuntu / GNOME (the installer uses `gsettings` for the hotkey)

## 📄 License

Released under the [MIT License](LICENSE). Add a `LICENSE` file to the repository to match this badge.

---

<div align="center">

Made with ❤️ by [@nngeek195](https://github.com/nngeek195)

</div>
