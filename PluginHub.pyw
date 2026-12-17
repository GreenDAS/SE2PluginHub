# -----------------------------------------------------------------------------
# SE2 Plugin Hub - by GreenDAS
#
# A small window that builds the Steam launch option for Space Engineers 2
# plugins, so several plugins can be loaded at once without typing paths.
#
# How it works:
#   1. Put this file in the folder that holds your plugin folders, e.g.
#          Plugins\
#              PluginHub.pyw          <- this file
#              GimmeThrust\GimmeThrust.dll
#              StayCrouched\StayCrouched.dll
#              Multiplayer\GimmeThrustMP\GimmeThrustMP.dll
#   2. It looks through every sub folder for plugin .dll files. Support files
#      such as 0Harmony.dll are skipped using the list in exclude.txt.
#   3. You tick the plugins you want, and it writes the line to paste into
#      Steam > Space Engineers 2 > Properties > Launch Options:
#          -plugins:"C:\...\GimmeThrust.dll;C:\...\StayCrouched.dll"
#
# Main game plugins and playtest plugins (names ending in "MP", or anything
# inside a folder called "Multiplayer") get separate lines, because the main
# (retail) game and the multiplayer playtest are separate Steam apps.
#
# Inside each section, plugins are grouped by the game build they were made
# for: the built-for.txt that ships in release zips, or, for your own builds,
# the version of the game folder the plugin's project builds against
# (Game2Dir.local.props next to its .csproj).
#
# Load order: every plugin has a priority number box (0 to 256). The game loads
# plugins left to right, so the launch line lists them lowest number first:
# 0 loads first, 256 loads last. Plugins with the same number keep A-Z order.
# GreensUtil.dll starts at 0, because the plugins that use it need it loaded
# first; every other plugin starts at 128. Your numbers are remembered.
#
# Uses only the Python standard library (tkinter comes with Python on Windows).
# Written to run on Python 3.8 and newer.
# -----------------------------------------------------------------------------

import fnmatch
import json
import os
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# -----------------------------------------------------------------------------
# Files that live next to this script
# -----------------------------------------------------------------------------

# Folder this script sits in. Used as the default folder to scan and as the home
# of exclude.txt and the settings file.
HUB_DIR = os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv[0] else __file__))

# Editable list of DLL names / folder names to ignore (see DEFAULT_EXCLUDE_TEXT).
EXCLUDE_FILE = os.path.join(HUB_DIR, "exclude.txt")

# Remembers which plugins were ticked and which folder was scanned last time.
# Plain JSON; safe to delete (you just lose your ticks).
SETTINGS_FILE = os.path.join(HUB_DIR, "PluginHub-settings.json")

# Older hub versions set the load order with this text file. It is no longer
# made or needed: if one is still there, the plugins named in it start with
# priorities 0, 1, 2... (in its order) until you change their number boxes.
LOAD_FIRST_FILE = os.path.join(HUB_DIR, "load-first.txt")

# Load priority: lower number = earlier in the launch line = loaded first.
PRIORITY_MIN = 0
PRIORITY_MAX = 256
DEFAULT_PRIORITY = 128
# Starting priority for known shared helper plugins (lower-case DLL name).
DEFAULT_PRIORITIES = {"greensutil.dll": 0}

# Section names, in one place so they are easy to change.
# MAIN = the normal Steam game; PLAYTEST = the separate multiplayer playtest app.
MAIN_NAME = "Main game"
PLAYTEST_NAME = "Playtest"

# Written to exclude.txt the first time the hub runs (or if the file is missing).
# Lines are wildcard patterns (* and ?), compared without caring about upper/lower case.
#   - A line ending in / or \ is a FOLDER pattern: folders with that name are not searched.
#   - Any other line is a FILE pattern: DLLs with that name are never offered as plugins.
DEFAULT_EXCLUDE_TEXT = """\
# SE2 Plugin Hub - exclude list
#
# DLL files listed here are never shown as plugins. One pattern per line.
# * matches anything, ? matches one character, upper/lower case does not matter.
# A line ending in / is a FOLDER: folders with that name are skipped entirely.
# Lines starting with # are comments. Save the file, then press "Rescan" in the hub.

# --- Support libraries that ship next to plugins (not plugins themselves) ---
0Harmony.dll
Harmony*.dll
Lib.Harmony*.dll
SE2Core*.dll
Mono.Cecil*.dll
MonoMod*.dll
Newtonsoft.Json*.dll
ImGui*.dll

# --- .NET runtime / framework files ---
System.*.dll
Microsoft.*.dll
netstandard.dll
mscorlib.dll
WindowsBase.dll

# --- Game files (never pass these to -plugins:) ---
SpaceEngineers*.dll
VRage*.dll
Keen*.dll
Havok*.dll
Avalonia*.dll
SkiaSharp*.dll
HarfBuzzSharp*.dll
Steamworks*.dll

# --- Folders that only hold build leftovers, backups or tools ---
obj/
.git/
.vs/
.vscode/
node_modules/
packages/
_*/
"""


# -----------------------------------------------------------------------------
# Where a DLL was found decides which copy wins when the same plugin turns up
# more than once (a built plugin has copies in bin\Deploy, bin\Release and
# bin\Debug). Lower number = better.
# -----------------------------------------------------------------------------
RANK_DEPLOY = 0    # bin\Deploy  - what the plugin's own deploy script produces
RANK_LOOSE = 1     # anywhere else, e.g. a release zip unzipped into its own folder
RANK_RELEASE = 2   # bin\Release - a release build that was not deployed
RANK_DEBUG = 3     # bin\Debug   - a debug build, last resort
RANK_LABELS = {RANK_DEPLOY: "Deploy", RANK_LOOSE: "folder",
               RANK_RELEASE: "Release", RANK_DEBUG: "Debug"}


# =============================================================================
# Exclude list
# =============================================================================

def load_exclude_patterns():
    """Read exclude.txt and return (file_patterns, folder_patterns), all lower case.

    Creates exclude.txt with the defaults if it does not exist yet, so there is
    always a file to open and edit.
    """
    if not os.path.isfile(EXCLUDE_FILE):
        try:
            with open(EXCLUDE_FILE, "w", encoding="utf-8") as f:
                f.write(DEFAULT_EXCLUDE_TEXT)
        except OSError:
            pass  # read-only folder: fall back to the built-in defaults below

    try:
        with open(EXCLUDE_FILE, "r", encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except OSError:
        lines = DEFAULT_EXCLUDE_TEXT.splitlines()

    files, folders = [], []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue  # blank line or comment
        if line.endswith("/") or line.endswith("\\"):
            folders.append(line.rstrip("/\\").lower())
        else:
            files.append(line.lower())
    return files, folders


def old_load_first_names():
    """Plugin names from an old load-first.txt, lower case, in order ([] if none).

    Only used to pick starting priorities for people updating from an older hub."""
    try:
        with open(LOAD_FIRST_FILE, "r", encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    names = []
    for raw in lines:
        line = raw.strip()
        if line and not line.startswith("#") and line.lower() not in names:
            names.append(line.lower())
    return names


def clamp_priority(value):
    """Turn whatever is in a number box into a whole number from 0 to 256."""
    try:
        number = int(str(value).strip())
    except ValueError:
        return None
    return max(PRIORITY_MIN, min(PRIORITY_MAX, number))


def starting_priority(key, old_names):
    """Priority for a plugin that has no saved number yet."""
    if key in old_names:
        return old_names.index(key)
    return DEFAULT_PRIORITIES.get(key, DEFAULT_PRIORITY)


def order_for_loading(plugins, priorities):
    """Lowest priority number first; same number = A-Z by file name."""
    return sorted(plugins, key=lambda p: (priorities.get(p.key, DEFAULT_PRIORITY), p.name.lower()))


# Game folder -> version text, so each game folder is only read once per scan.
_GAME_VERSION_CACHE = {}


def file_version(path):
    """The Windows file version of a .dll or .exe ("4.2.0.1559"), or None.

    Reads the version block (VS_FIXEDFILEINFO) straight from the file: it starts
    with the signature 0xFEEF04BD, followed by the struct version and then the
    file version as two 32-bit numbers (major.minor, build.revision).
    """
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    at = data.find(b"\xbd\x04\xef\xfe")
    if at < 0 or at + 16 > len(data):
        return None
    ms = int.from_bytes(data[at + 8:at + 12], "little")
    ls = int.from_bytes(data[at + 12:at + 16], "little")
    return "%d.%d.%d.%d" % (ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF)


def game_dir_version(game2_dir):
    """Version of the game in a Game2 folder (from Game2.Simulation.dll), cached."""
    key = os.path.normcase(os.path.abspath(game2_dir))
    if key not in _GAME_VERSION_CACHE:
        _GAME_VERSION_CACHE[key] = file_version(os.path.join(game2_dir, "Game2.Simulation.dll"))
    return _GAME_VERSION_CACHE[key]


def built_for(dll_path, root):
    """The game build a plugin was made for, as text, or None if it can't tell.

    1. built-for.txt next to the DLL (release zips carry one).
    2. Otherwise walk up from the DLL to its project folder (the one with a .csproj,
       never above the scanned folder) and read Game2Dir.local.props there: the game
       folder that project builds against. Its Game2.Simulation.dll gives the version.
    """
    folder = os.path.dirname(dll_path)
    try:
        with open(os.path.join(folder, "built-for.txt"), "r", encoding="utf-8-sig") as f:
            text = f.read().strip()
            if text:
                return text
    except OSError:
        pass

    root = os.path.normcase(os.path.abspath(root))
    here = os.path.abspath(folder)
    while True:
        try:
            names = os.listdir(here)
        except OSError:
            return None
        if any(n.lower().endswith(".csproj") for n in names):
            props = os.path.join(here, "Game2Dir.local.props")
            try:
                with open(props, "r", encoding="utf-8-sig") as f:
                    text = f.read()
            except OSError:
                return None
            start = text.find("<Game2Dir>")
            end = text.find("</Game2Dir>")
            if start < 0 or end < start:
                return None
            game2 = text[start + len("<Game2Dir>"):end].strip()
            if not os.path.isfile(os.path.join(game2, "Game2.Simulation.dll")):
                game2 = os.path.join(game2, "Game2")  # props may name the folder above Game2
            return game_dir_version(game2)
        if os.path.normcase(here) == root:
            return None
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def version_sort_key(text):
    """Sort versions newest first; unknown (None) last."""
    if not text:
        return (1, ())
    parts = []
    for piece in text.split("."):
        parts.append(int(piece) if piece.isdigit() else 0)
    return (0, tuple(-n for n in parts))


def matches_any(name, patterns):
    """True if name (any case) matches one of the lower-case wildcard patterns."""
    lname = name.lower()
    return any(fnmatch.fnmatchcase(lname, p) for p in patterns)


# =============================================================================
# Scanning for plugins
# =============================================================================

class Plugin:
    """One plugin DLL the hub can offer (the best copy of that file name)."""

    def __init__(self, path, rank, multiplayer):
        self.path = path                # full path to the .dll
        self.name = os.path.basename(path)
        self.rank = rank                # RANK_* value, see above
        self.multiplayer = multiplayer  # True = playtest plugin, False = main game
        self.modified = os.path.getmtime(path)
        self.other_copies = 0           # how many worse copies were skipped
        self.built_for = None           # game build it was made for (filled in by scan_plugins)

    @property
    def key(self):
        """Name used to remember the tick box between runs."""
        return self.name.lower()


def rank_of(path_parts):
    """Work out the RANK_* of a DLL from the folder names above it (lower case)."""
    # Look at the folder directly holding the DLL and its parent: <...>\bin\<Config>\x.dll
    config = path_parts[-2] if len(path_parts) >= 2 else ""
    parent = path_parts[-3] if len(path_parts) >= 3 else ""
    if parent == "bin":
        if config == "deploy":
            return RANK_DEPLOY
        if config == "release":
            return RANK_RELEASE
        if config == "debug":
            return RANK_DEBUG
    if config == "debug":
        return RANK_DEBUG
    return RANK_LOOSE


def is_multiplayer(dll_name, path_parts):
    """Playtest plugins: name ends in MP (e.g. GimmeThrustMP.dll) or sits under a 'Multiplayer' folder."""
    stem = os.path.splitext(dll_name)[0]
    return stem.endswith("MP") or "multiplayer" in path_parts[:-1]


def scan_plugins(root):
    """Find plugin DLLs under root. Returns (plugins, number_of_dlls_skipped_by_exclude_list).

    - Folders matching a folder pattern in exclude.txt are not entered.
    - DLLs matching a file pattern in exclude.txt are ignored.
    - If the same DLL name turns up several times, the best copy wins
      (Deploy > loose folder > Release > Debug; newest file breaks a tie).
    """
    file_patterns, folder_patterns = load_exclude_patterns()
    best = {}       # lower-case dll name -> Plugin
    excluded = 0

    for dirpath, dirnames, filenames in os.walk(root):
        # Prune excluded folders in place so os.walk does not go into them.
        dirnames[:] = [d for d in dirnames if not matches_any(d, folder_patterns)]

        for fname in filenames:
            if not fname.lower().endswith(".dll"):
                continue
            if matches_any(fname, file_patterns):
                excluded += 1
                continue

            full = os.path.join(dirpath, fname)
            rel_parts = [p.lower() for p in os.path.relpath(full, root).split(os.sep)]
            candidate = Plugin(full, rank_of(rel_parts), is_multiplayer(fname, rel_parts))

            current = best.get(candidate.key)
            if current is None:
                best[candidate.key] = candidate
            elif (candidate.rank, -candidate.modified) < (current.rank, -current.modified):
                # The new copy is better: keep it and count the old one as a duplicate.
                candidate.other_copies = current.other_copies + 1
                best[candidate.key] = candidate
            else:
                current.other_copies += 1

    _GAME_VERSION_CACHE.clear()  # the game may have updated since the last scan
    for p in best.values():
        p.built_for = built_for(p.path, root)
    plugins = sorted(best.values(), key=lambda p: p.name.lower())
    return plugins, excluded


def build_launch_line(paths):
    """Turn a list of DLL paths into the Steam launch option text.

    Same format as the plugins' own launchers: -plugins:"<dll1>;<dll2>", full paths,
    separated by semicolons, the whole list in one pair of quotes.
    """
    if not paths:
        return ""
    return '-plugins:"' + ";".join(paths) + '"'


# =============================================================================
# Settings (remembered ticks + last folder)
# =============================================================================

def load_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except (OSError, ValueError):
        pass
    return {}


def save_settings(data):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass  # not being able to remember ticks is not worth an error box


# =============================================================================
# The window
# =============================================================================

class PluginHubApp:
    def __init__(self, root):
        self.root = root
        root.title("SE2 Plugin Hub")
        root.geometry("820x640")
        root.minsize(560, 420)

        self.settings = load_settings()
        # Folder to scan: last one used if it still exists, otherwise this script's folder.
        folder = self.settings.get("folder") or HUB_DIR
        if not os.path.isdir(folder):
            folder = HUB_DIR
        self.folder_var = tk.StringVar(value=folder)
        # Tick state per plugin (key = lower-case DLL name). Missing = new plugin.
        self.ticked = dict(self.settings.get("ticked", {}))

        self.plugins = []      # result of the last scan
        self.check_vars = {}   # plugin key -> tk.BooleanVar for its tick box
        self.priority_vars = {}  # plugin key -> tk.StringVar behind its priority number box
        # Load priority per plugin (key = lower-case DLL name), 0 = loads first.
        self.priorities = {}
        for key, value in dict(self.settings.get("priority", {})).items():
            number = clamp_priority(value)
            if number is not None:
                self.priorities[key] = number

        self._build_ui()
        self.rescan()
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ----- layout ------------------------------------------------------------

    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}

        # Top row: folder being scanned + buttons.
        top = ttk.Frame(self.root)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Plugins folder:").pack(side="left")
        ttk.Entry(top, textvariable=self.folder_var).pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(top, text="Browse...", command=self.browse).pack(side="left")
        ttk.Button(top, text="Rescan", command=self.rescan).pack(side="left", padx=(4, 0))
        ttk.Button(top, text="Edit exclude list", command=self.open_exclude).pack(side="left", padx=(4, 0))

        # Middle: scrollable list of tick boxes (a Canvas holding a Frame is the
        # standard tkinter way to scroll a list of widgets).
        mid = ttk.Frame(self.root)
        mid.pack(fill="both", expand=True, **pad)
        self.canvas = tk.Canvas(mid, highlightthickness=0)
        scroll = ttk.Scrollbar(mid, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.list_frame = ttk.Frame(self.canvas)
        self.list_window = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        # Keep the scroll area and width in step with the content / window size.
        self.list_frame.bind("<Configure>",
                             lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfigure(self.list_window, width=e.width))
        # Mouse wheel scrolls the list (Windows sends multiples of 120 per notch).
        self.canvas.bind_all("<MouseWheel>",
                             lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))

        # Bottom: one launch line box per game (retail / playtest).
        self.sp_text = self._launch_box("%s (Space Engineers 2) - Steam launch option" % MAIN_NAME)
        self.mp_text = self._launch_box("%s (Space Engineers 2 Playtest) - Steam launch option" % PLAYTEST_NAME)

        # Status bar.
        self.status_var = tk.StringVar()
        ttk.Label(self.root, textvariable=self.status_var, foreground="#555").pack(fill="x", padx=8, pady=(0, 6))

    def _launch_box(self, title):
        """A labelled read-only text box with a Copy button. Returns the Text widget."""
        frame = ttk.LabelFrame(self.root, text=title)
        frame.pack(fill="x", padx=8, pady=4)
        text = tk.Text(frame, height=3, wrap="char", font=("Consolas", 9))
        text.pack(side="left", fill="x", expand=True, padx=(6, 4), pady=6)
        text.configure(state="disabled")
        ttk.Button(frame, text="Copy", command=lambda: self.copy(text)).pack(side="left", padx=(0, 6))
        return text

    # ----- actions -----------------------------------------------------------

    def browse(self):
        folder = filedialog.askdirectory(initialdir=self.folder_var.get() or HUB_DIR,
                                         title="Folder that holds your plugin folders")
        if folder:
            self.folder_var.set(os.path.normpath(folder))
            self.rescan()

    def open_exclude(self):
        """Open exclude.txt in the default text editor (creates it first if needed)."""
        load_exclude_patterns()  # makes sure the file exists
        try:
            os.startfile(EXCLUDE_FILE)  # Windows only; fine, SE2 is Windows only
        except (AttributeError, OSError) as err:
            messagebox.showinfo("Exclude list", "Edit this file in any text editor:\n%s\n\n(%s)" % (EXCLUDE_FILE, err))

    def rescan(self):
        """Look through the folder again and rebuild the tick list."""
        self._remember_ticks()
        self._remember_priorities()
        # Steam needs full paths, so turn anything typed into an absolute path.
        folder = os.path.abspath(self.folder_var.get().strip() or HUB_DIR)
        self.folder_var.set(folder)
        if not os.path.isdir(folder):
            messagebox.showerror("Folder not found", "This folder does not exist:\n" + folder)
            return
        self.plugins, excluded = scan_plugins(folder)
        old_names = old_load_first_names()
        for p in self.plugins:
            if p.key not in self.priorities:
                self.priorities[p.key] = starting_priority(p.key, old_names)
        # The list is shown in load order too (press Rescan to re-sort after changing numbers).
        self.plugins = order_for_loading(self.plugins, self.priorities)

        # Clear the old list.
        for child in self.list_frame.winfo_children():
            child.destroy()
        self.check_vars = {}
        self.priority_vars = {}

        sp = [p for p in self.plugins if not p.multiplayer]
        mp = [p for p in self.plugins if p.multiplayer]
        self._add_section("%s plugins" % MAIN_NAME, sp, folder)
        self._add_section("%s plugins" % PLAYTEST_NAME, mp, folder)

        dupes = sum(p.other_copies for p in self.plugins)
        self.status_var.set("Found %d plugin(s) (%d %s, %d %s). "
                            "Skipped %d support DLL(s) from exclude.txt and %d duplicate copy(ies)."
                            % (len(self.plugins), len(sp), MAIN_NAME.lower(), len(mp), PLAYTEST_NAME.lower(),
                               excluded, dupes))
        self.update_lines()

    def _add_section(self, title, plugins, folder):
        """One heading + All/None buttons, then the plugins grouped by the game
        build they were made for (newest build first), a tick box per plugin."""
        head = ttk.Frame(self.list_frame)
        head.pack(fill="x", pady=(8, 2))
        ttk.Label(head, text=title, font=("Segoe UI", 10, "bold")).pack(side="left")
        if plugins:
            ttk.Button(head, text="None", width=6,
                       command=lambda: self._set_all(plugins, False)).pack(side="right")
            ttk.Button(head, text="All", width=6,
                       command=lambda: self._set_all(plugins, True)).pack(side="right", padx=4)
        else:
            ttk.Label(self.list_frame, text="    (none found)", foreground="#777").pack(anchor="w")
            return

        # Group by game build, newest first; inside a group keep the load order.
        # Small header over the number boxes so it is clear what they are.
        ttk.Label(self.list_frame, text="    Load priority (0 loads first, 256 last)",
                  foreground="#777").pack(anchor="w")
        versions = sorted({p.built_for for p in plugins}, key=version_sort_key)
        for version in versions:
            group = [p for p in plugins if p.built_for == version]
            ttk.Label(self.list_frame,
                      text="  Built for game version %s" % version if version else "  Game version unknown",
                      foreground="#335").pack(anchor="w", pady=(4, 0))
            for p in group:
                self._add_tick(p, folder)

    def _add_tick(self, p, folder):
        """One row for one plugin: its load priority number box, then its tick box."""
        # New plugins start ticked; ones seen before keep their old tick.
        var = tk.BooleanVar(value=self.ticked.get(p.key, True))
        self.check_vars[p.key] = var
        where = os.path.relpath(os.path.dirname(p.path), folder)
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(p.modified))
        label = "%s      %s   (%s, built %s)" % (p.name, where, RANK_LABELS[p.rank], when)
        if p.rank == RANK_DEBUG:
            label += "   - Debug build only"
        row = ttk.Frame(self.list_frame)
        row.pack(anchor="w", fill="x", padx=(16, 0))

        # Number box: only whole numbers 0-256 can be typed; the arrows step by 1.
        prio = tk.StringVar(value=str(self.priorities.get(p.key, DEFAULT_PRIORITY)))
        self.priority_vars[p.key] = prio
        allow = (self.root.register(self._priority_typing_ok), "%P")
        box = ttk.Spinbox(row, from_=PRIORITY_MIN, to=PRIORITY_MAX, increment=1, width=5,
                          textvariable=prio, validate="key", validatecommand=allow,
                          command=self._priority_changed)
        box.pack(side="left", padx=(0, 6))
        # Typing a number updates the launch line too; leaving an empty box puts the number back.
        box.bind("<KeyRelease>", lambda e: self._priority_changed())
        box.bind("<FocusOut>", lambda e, k=p.key: self._tidy_priority_box(k))

        ttk.Checkbutton(row, text=label, variable=var,
                        command=self.update_lines).pack(side="left", anchor="w")

    def _priority_typing_ok(self, proposed):
        """Key-by-key check for a priority box: empty (while typing) or a whole number 0-256."""
        if proposed == "":
            return True
        return proposed.isdigit() and len(proposed) <= 3 and int(proposed) <= PRIORITY_MAX

    def _tidy_priority_box(self, key):
        """When a box loses focus, show the number actually in use (fills an emptied box back in)."""
        self._remember_priorities()
        self.priority_vars[key].set(str(self.priorities.get(key, DEFAULT_PRIORITY)))

    def _priority_changed(self):
        self._remember_priorities()
        self.update_lines()

    def _set_all(self, plugins, value):
        for p in plugins:
            self.check_vars[p.key].set(value)
        self.update_lines()

    def update_lines(self):
        """Rebuild both launch lines from the ticked boxes, lowest priority number first."""
        sp, mp = [], []
        for p in order_for_loading(self.plugins, self.priorities):
            if self.check_vars[p.key].get():
                (mp if p.multiplayer else sp).append(p.path)
        self._set_text(self.sp_text, build_launch_line(sp) or "(tick at least one %s plugin)" % MAIN_NAME.lower())
        self._set_text(self.mp_text, build_launch_line(mp) or "(tick at least one %s plugin)" % PLAYTEST_NAME.lower())

        # A ';' inside a path would split it in two for the game: warn about it.
        bad = [p for p in sp + mp if ";" in p]
        if bad:
            self.status_var.set("Warning: a path contains ';' and will not work: " + bad[0])

    def _set_text(self, widget, value):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    def copy(self, widget):
        value = widget.get("1.0", "end").strip()
        if not value.startswith("-plugins:"):
            self.status_var.set("Nothing to copy: tick a plugin first.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.root.update()  # hand the text to Windows so it stays after the hub closes
        self.status_var.set("Copied. In Steam: right-click the game > Properties > Launch Options, then paste.")

    # ----- remembering state -------------------------------------------------

    def _remember_ticks(self):
        for key, var in self.check_vars.items():
            self.ticked[key] = bool(var.get())

    def _remember_priorities(self):
        for key, var in self.priority_vars.items():
            number = clamp_priority(var.get())
            if number is not None:  # an empty box keeps the last good number
                self.priorities[key] = number

    def on_close(self):
        self._remember_ticks()
        self._remember_priorities()
        save_settings({"folder": self.folder_var.get(), "ticked": self.ticked,
                       "priority": self.priorities})
        self.root.destroy()


def main():
    root = tk.Tk()
    PluginHubApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
