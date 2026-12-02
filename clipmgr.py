#!/usr/bin/env python3
"""clipmgr - tiny clipboard history manager for Ubuntu.

  clipmgr daemon   run the background watcher (stores last 100 copies in SQLite)
  clipmgr popup    show the history popup (bind this to a hotkey)
  clipmgr list     print history to the terminal
  clipmgr clear    delete all unpinned history
"""
import fcntl
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing

APP = "clipmgr"
DATA = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), APP)
DB = os.path.join(DATA, "history.db")
MAX_ITEMS = 100          # how many unpinned items to keep
MAX_BYTES = 200_000      # ignore giant copies
POLL = 0.4               # seconds between clipboard checks


# ---------------------------------------------------------------- database
def connect():
    os.makedirs(DATA, exist_ok=True)
    con = sqlite3.connect(DB, timeout=10)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute(
        """CREATE TABLE IF NOT EXISTS clips(
               id      INTEGER PRIMARY KEY AUTOINCREMENT,
               content TEXT NOT NULL UNIQUE,
               created REAL NOT NULL,
               pinned  INTEGER NOT NULL DEFAULT 0)"""
    )
    return con


def add_clip(text):
    with closing(connect()) as con, con:
        con.execute(
            "INSERT INTO clips(content, created) VALUES(?, ?) "
            "ON CONFLICT(content) DO UPDATE SET created = excluded.created",
            (text, time.time()),
        )
        # keep only the newest MAX_ITEMS unpinned rows
        con.execute(
            "DELETE FROM clips WHERE pinned = 0 AND id NOT IN "
            "(SELECT id FROM clips WHERE pinned = 0 ORDER BY created DESC LIMIT ?)",
            (MAX_ITEMS,),
        )


def get_clips(search=""):
    with closing(connect()) as con:
        return con.execute(
            "SELECT id, content, created, pinned FROM clips "
            "WHERE content LIKE ? ORDER BY pinned DESC, created DESC",
            (f"%{search}%",),
        ).fetchall()


def delete_clip(clip_id):
    with closing(connect()) as con, con:
        con.execute("DELETE FROM clips WHERE id = ?", (clip_id,))


def toggle_pin(clip_id):
    with closing(connect()) as con, con:
        con.execute("UPDATE clips SET pinned = 1 - pinned WHERE id = ?", (clip_id,))


# --------------------------------------------------------------- clipboard
def read_clipboard():
    # xclip works on X11 and (through XWayland) on Ubuntu's default Wayland session
    if shutil.which("xclip") and os.environ.get("DISPLAY"):
        cmd = ["xclip", "-selection", "clipboard", "-o", "-t", "UTF8_STRING"]
    elif shutil.which("wl-paste"):
        cmd = ["wl-paste", "--no-newline"]
    else:
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=2)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace")


def write_clipboard(text):
    if shutil.which("xclip") and os.environ.get("DISPLAY"):
        p = subprocess.Popen(
            ["xclip", "-selection", "clipboard"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        p.stdin.write(text.encode())
        p.stdin.close()
    elif shutil.which("wl-copy"):
        subprocess.Popen(["wl-copy", text], start_new_session=True)


# ------------------------------------------------------------------ daemon
def single_instance(name):
    os.makedirs(DATA, exist_ok=True)
    fh = open(os.path.join(DATA, name), "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return None
    return fh


def daemon():
    lock = single_instance("daemon.lock")
    if lock is None:
        print("clipmgr daemon already running")
        return
    last = None
    while True:
        text = read_clipboard()
        if text is not None and text != last:
            last = text
            if text.strip() and len(text.encode()) <= MAX_BYTES:
                try:
                    add_clip(text)
                except sqlite3.Error as e:
                    print("db error:", e, file=sys.stderr)
        time.sleep(POLL)


# ------------------------------------------------------------------- popup
def ago(ts):
    s = int(time.time() - ts)
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{s // 60}m ago"
    if s < 86400:
        return f"{s // 3600}h ago"
    return f"{s // 86400}d ago"


CSS = b"""
window { background: #1e1f26; border-radius: 14px; border: 1px solid #3a3d4d; }
entry  { background: #2a2c37; color: #e8e9f0; border-radius: 8px; padding: 8px 10px;
         border: 1px solid #3a3d4d; min-height: 24px; }
list, scrolledwindow, viewport { background: transparent; }
row    { padding: 8px 10px; border-radius: 8px; margin: 2px 0; }
row:selected { background: #4c5bd4; }
.clip-text { color: #e8e9f0; font-size: 11pt; }
.clip-meta { color: #8a8da3; font-size: 8pt; }
row:selected .clip-meta { color: #d6d9ff; }
.hint  { color: #6f7287; font-size: 8pt; }
"""


def popup():
    lock = single_instance("popup.lock")
    if lock is None:
        return
    if os.environ.get("DISPLAY"):
        os.environ["GDK_BACKEND"] = "x11"

    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk, Pango

    class Popup(Gtk.Window):
        def __init__(self):
            super().__init__(title="Clipboard")
            self.set_default_size(520, 560)
            self.set_decorated(False)
            self.set_keep_above(True)
            self.set_skip_taskbar_hint(True)
            self.set_position(Gtk.WindowPosition.CENTER)
            self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
            self.set_app_paintable(True)
            vis = self.get_screen().get_rgba_visual()
            if vis:
                self.set_visual(vis)

            prov = Gtk.CssProvider()
            prov.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            box.set_border_width(12)
            self.add(box)

            self.entry = Gtk.SearchEntry()
            self.entry.set_placeholder_text("Search clipboard history…")
            self.entry.connect("search-changed", lambda *_: self.refresh())
            box.pack_start(self.entry, False, False, 0)

            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.list = Gtk.ListBox()
            self.list.connect("row-activated", self.on_activate)
            sw.add(self.list)
            box.pack_start(sw, True, True, 0)

            hint = Gtk.Label(label="Enter: paste   Ctrl+P: pin   Ctrl+D: delete   Esc: close")
            hint.get_style_context().add_class("hint")
            box.pack_start(hint, False, False, 0)

            self.connect("key-press-event", self.on_key)
            self.connect("destroy", Gtk.main_quit)
            self.refresh()
            self.show_all()
            self.present_with_time(Gdk.CURRENT_TIME)
            self.entry.grab_focus()
            # close when the popup loses focus (armed after it has appeared)
            GLib.timeout_add(400, self.arm_focus_out)

        def arm_focus_out(self):
            self.connect("focus-out-event", lambda *_: self.destroy())
            return False

        def refresh(self):
            for child in self.list.get_children():
                self.list.remove(child)
            clips = get_clips(self.entry.get_text())
            if not clips:
                lbl = Gtk.Label(label="Nothing copied yet" if not self.entry.get_text() else "No matches")
                lbl.get_style_context().add_class("clip-meta")
                row = Gtk.ListBoxRow()
                row.set_selectable(False)
                row.set_activatable(False)
                row.add(lbl)
                self.list.add(row)
            for cid, content, created, pinned in clips:
                row = Gtk.ListBoxRow()
                row.clip = (cid, content)
                vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                one_line = " ↵ ".join(content.strip().splitlines()) or content
                t = Gtk.Label(label=one_line[:300], xalign=0)
                t.set_ellipsize(Pango.EllipsizeMode.END)
                t.set_single_line_mode(True)
                t.get_style_context().add_class("clip-text")
                meta = Gtk.Label(
                    label=("📌 " if pinned else "") + ago(created) + f" · {len(content)} chars",
                    xalign=0)
                meta.get_style_context().add_class("clip-meta")
                vb.pack_start(t, False, False, 0)
                vb.pack_start(meta, False, False, 0)
                row.add(vb)
                self.list.add(row)
            self.list.show_all()
            first = self.list.get_row_at_index(0)
            if first is not None and first.get_selectable():
                self.list.select_row(first)

        def selected(self):
            row = self.list.get_selected_row()
            return getattr(row, "clip", None) if row else None

        def move(self, delta):
            row = self.list.get_selected_row()
            idx = row.get_index() if row else -1
            nxt = self.list.get_row_at_index(max(0, idx + delta))
            if nxt is not None and nxt.get_selectable():
                self.list.select_row(nxt)
                nxt.grab_focus()
                self.entry.grab_focus_without_selecting()

        def on_activate(self, _lb, row):
            clip = getattr(row, "clip", None)
            if clip:
                write_clipboard(clip[1])
                GLib.timeout_add(150, self.destroy)

        def on_key(self, _w, ev):
            key = Gdk.keyval_name(ev.keyval)
            ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
            if key == "Escape":
                self.destroy()
            elif key in ("Return", "KP_Enter"):
                row = self.list.get_selected_row()
                if row:
                    self.on_activate(self.list, row)
            elif key == "Down":
                self.move(1)
            elif key == "Up":
                self.move(-1)
            elif ctrl and key in ("d", "D"):
                clip = self.selected()
                if clip:
                    delete_clip(clip[0])
                    self.refresh()
            elif ctrl and key in ("p", "P"):
                clip = self.selected()
                if clip:
                    toggle_pin(clip[0])
                    self.refresh()
            else:
                return False
            return True

    Popup()
    Gtk.main()


# --------------------------------------------------------------------- cli
def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "popup"
    if cmd == "daemon":
        daemon()
    elif cmd == "popup":
        popup()
    elif cmd == "list":
        for cid, content, created, pinned in get_clips():
            print(f"{cid:>4} {'*' if pinned else ' '} {ago(created):>8}  {content.strip()[:80]!r}")
    elif cmd == "clear":
        with closing(connect()) as con, con:
            con.execute("DELETE FROM clips WHERE pinned = 0")
        print("history cleared (pinned items kept)")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()