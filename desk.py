"""Desktop helpers shared by ROOT Studio and HEP Plot Studio: language, settings, menus, files.

The same file ships in both apps. Text is written in English in the sources;
texts.py holds the Japanese for each English string.
"""
import json
import os
import re
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from texts import JA

MAC = sys.platform == "darwin"
_lang = "en"
missing = set()  # text without Japanese, for the tests


def tr(text, /, **values):
    if text and text not in JA:
        missing.add(text)
    text = JA.get(text, text) if _lang == "ja" else text
    return text.format(**values) if values else text


def explain(error):
    """Error text in the current language. Engine errors are English; details stay as they are."""
    text = str(error) or type(error).__name__
    if row := re.fullmatch(r"CSV line (\d+): (.*)", text, re.S):
        return tr("CSV line {n}: {why}", n=row[1], why=explain(row[2]))
    return tr(text) if text in JA else text


def system_language():
    try:
        if MAC:
            first = subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleLanguages"],
                                   capture_output=True, text=True, timeout=3).stdout
            return "ja" if re.search(r"[A-Za-z]{2}", first)[0] == "ja" else "en"
        return "ja" if os.environ.get("LANG", "").startswith("ja") else "en"
    except Exception:
        return "en"


class Settings(dict):
    """Language, window size and recent files. Losing this file never loses work."""

    def __init__(self, app, path=None):
        base = Path.home()/("Library/Application Support" if MAC else ".config")
        self.path = Path(path) if path else base/app/"settings.json"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            super().__init__(data if isinstance(data, dict) else {})
        except (OSError, ValueError):
            super().__init__()
        self.language(self.get("language") or system_language())

    def language(self, code):
        global _lang
        _lang = "ja" if code == "ja" else "en"

    def save(self, **values):
        self.update(values)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            part = self.path.with_suffix(".tmp")
            part.write_text(json.dumps(self, ensure_ascii=False, indent=1), encoding="utf-8")
            part.replace(self.path)
        except OSError:
            pass

    def recent(self):
        items = self.get("recent")
        return [p for p in items if isinstance(p, str)] if isinstance(items, list) else []

    def remember(self, path):
        path = str(Path(path).resolve())
        self.save(recent=([path]+[p for p in self.recent() if p != path])[:8], folder=str(Path(path).parent))

    def folder(self):
        """Keyword for file dialogs: start where the last file was."""
        path = self.get("folder")
        return {"initialdir": path} if isinstance(path, str) and Path(path).is_dir() else {}


def write(path, text):
    """Write a text file in one step, so a failure never leaves half a file."""
    path = Path(path)
    part = path.with_name("."+path.name+".part")
    try:
        part.write_text(text, encoding="utf-8")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


class App(tk.Tk):
    """A window with translated widgets, a menu bar and files opened from Finder."""

    def __init__(self, name, settings):
        super().__init__(className=name)
        self.name, self.settings, self.labels, self.fired = name, settings, [], ("", "", 0)
        self.title(name)
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.key = "Command" if MAC else "Control"
        if MAC:
            self.createcommand("::tk::mac::Quit", self.quit_app)
            self.createcommand("::tk::mac::OpenDocument", lambda *paths: self.after_idle(self.opened, paths))

    def place(self, width, height, small):
        width = min(width, self.winfo_screenwidth()-40)
        height = min(height, self.winfo_screenheight()-90)
        self.minsize(*small)
        old = re.fullmatch(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)", str(self.settings.get("window", "")))
        if old:
            w = max(small[0], min(int(old[1]), self.winfo_screenwidth()))
            h = max(small[1], min(int(old[2]), self.winfo_screenheight()-60))
            x, y = int(old[3].replace("+-", "-")), int(old[4].replace("+-", "-"))
            # Only return to a place where the title bar can still be grabbed.
            if 0 <= x < self.winfo_screenwidth()-200 and 0 <= y < self.winfo_screenheight()-200:
                return self.geometry(f"{w}x{h}+{x}+{y}")
            return self.geometry(f"{w}x{h}")
        self.geometry(f"{width}x{height}")

    # Translated widgets: the English text is the key.
    def say(self, widget, text, option="text"):
        self.labels.append((widget, option, text))
        widget.configure(**{option: tr(text)})
        return widget

    def label(self, parent, text, **options):
        return self.say(ttk.Label(parent, **options), text)

    def button(self, parent, text, fn, **options):
        return self.say(ttk.Button(parent, command=fn, **options), text)

    def check(self, parent, text, variable, **options):
        return self.say(ttk.Checkbutton(parent, variable=variable, **options), text)

    def switch_language(self):
        code = "en" if _lang == "ja" else "ja"
        self.settings.language(code)
        self.settings.save(language=code)
        self.labels = [row for row in self.labels if row[0].winfo_exists()]
        for widget, option, text in self.labels:
            widget.configure(**{option: tr(text)})
        self.build_menu()
        self.relabel()

    def relabel(self):
        """Apps refresh the text that is not a plain widget label."""

    def route(self, label, how, fn):
        """One key press can reach both the menu and the key binding: run it once."""
        def run(event=None):
            last, self.fired = self.fired, (label, how, time.monotonic())
            if not (last[0] == label and last[1] != how and self.fired[2]-last[2] < .15):
                fn()
            return "break"
        return run

    # Menu bar. rows: (title, [(label, key or "", function) or None or ("Recent files", list)])
    def build_menu(self):
        bar = tk.Menu(self, tearoff=False)
        for title, rows in self.menus():
            menu = tk.Menu(bar, tearoff=False)
            for row in rows:
                if row is None:
                    menu.add_separator()
                elif row[0] == "Open recent":
                    menu.add_cascade(label=tr(row[0]), menu=self.recent_menu(menu))
                else:
                    label, key, fn = row
                    options = {}
                    if key:
                        shift = "Shift-" if key.isupper() else ""
                        options["accelerator"] = f"{self.key}-{shift}{key.upper()}"
                        self.bind(f"<{self.key}-{key}>", self.route(label, "key", fn))
                    menu.add_command(label=tr(label), command=self.route(label, "menu", fn), **options)
            bar.add_cascade(label=tr(title), menu=menu)
        edit = tk.Menu(bar, tearoff=False)
        for label, key in [("Cut", "x"), ("Copy", "c"), ("Paste", "v")]:
            edit.add_command(label=tr(label), accelerator=f"{self.key}-{key.upper()}",
                             command=lambda label=label: (w := self.focus_get()) and w.event_generate(f"<<{label}>>"))
        for label, key, fn in self.edit_rows():
            shift = "Shift-" if key.isupper() else ""
            edit.add_command(label=tr(label), accelerator=f"{self.key}-{shift}{key.upper()}",
                             command=self.route(label, "menu", fn))
            self.bind(f"<{self.key}-{key}>", self.route(label, "key", fn))
        bar.insert_cascade(1, label=tr("Edit"), menu=edit)
        self.configure(menu=bar)

    def edit_rows(self):
        return []

    def recent_menu(self, parent):
        menu = tk.Menu(parent, tearoff=False)

        def fill():
            menu.delete(0, "end")
            for path in self.settings.recent():
                state = "normal" if Path(path).exists() else "disabled"
                place = str(Path(path).parent).replace(str(Path.home()), "~")
                menu.add_command(label=f"{Path(path).name}   —   {place}", state=state,
                                 command=lambda path=path: self.opened([path]))
            if not self.settings.recent():
                menu.add_command(label=tr("No recent files"), state="disabled")
        menu.configure(postcommand=fill)
        fill()
        return menu

    def opened(self, paths):
        """Files from Finder, the Dock, the command line or the recent list."""

    def may_quit(self):
        return True

    def quit_app(self):
        if self.may_quit():
            self.settings.save(window=self.geometry())
            self.destroy()


def ask(parent, text, *answers):
    """A question with named buttons. Returns the number of the answer; the last one cancels."""
    win = tk.Toplevel(parent)
    win.transient(parent)
    win.title("")
    win.resizable(False, False)
    ttk.Label(win, text=text, wraplength=420, padding=(24, 20, 24, 12), justify="left").pack()
    row = ttk.Frame(win, padding=(20, 0, 20, 18))
    row.pack(anchor="e")
    result = [len(answers)-1]

    def choose(i):
        result[0] = i
        win.destroy()
    for i in reversed(range(len(answers))):
        ttk.Button(row, text=answers[i], command=lambda i=i: choose(i),
                   default="active" if i == 0 else "normal").pack(side="left", padx=3)
    win.bind("<Return>", lambda event: choose(0))
    win.bind("<Escape>", lambda event: win.destroy())
    win.update_idletasks()
    win.geometry(f"+{parent.winfo_rootx()+(parent.winfo_width()-win.winfo_reqwidth())//2}+{parent.winfo_rooty()+110}")
    win.grab_set()
    win.focus_force()
    parent.wait_window(win)
    return result[0]


def tooltip(widget, text):
    """Show a short explanation while the pointer rests on a widget. text is a function."""
    box = [None, None]

    def show():
        x, y = widget.winfo_rootx()+12, widget.winfo_rooty()+widget.winfo_height()+6
        box[0] = tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{x}+{y}")
        tk.Label(tip, text=text(), justify="left", background="#fffbe6", foreground="#222222",
                 padx=7, pady=4, wraplength=320).pack()

    def enter(_):
        box[1] = widget.after(600, show)

    def leave(_):
        if box[1]:
            widget.after_cancel(box[1])
        if box[0]:
            box[0].destroy()
        box[:] = [None, None]
    widget.bind("<Enter>", enter, add="+")
    widget.bind("<Leave>", leave, add="+")
    widget.bind("<ButtonPress>", leave, add="+")
