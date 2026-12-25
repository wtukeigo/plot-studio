#!/bin/bash
# Build this app for the Python you already have and put it in ~/Applications.
#   bash macos/install.sh [path/to/python]
# Needs the Xcode Command Line Tools. Run it again after moving or updating Python.
set -euo pipefail
cd "$(dirname "$0")/.."
xcode-select -p >/dev/null 2>&1 || { echo "Install the Xcode Command Line Tools first: xcode-select --install" >&2; exit 1; }
name=$(plutil -extract CFBundleName raw macos/Info.plist)
id=$(plutil -extract CFBundleIdentifier raw macos/Info.plist)
dest="$HOME/Applications/$name.app"
python=${1:-}
if [[ -z "$python" && -x .venv/bin/python ]]; then python="$PWD/.venv/bin/python"; fi
if [[ -z "$python" ]]; then python=$(command -v python3 || true); fi
[[ -x "$python" ]] || { echo "Python not found: $python" >&2; exit 1; }
settings=$("$python" -E -s -B -c '
import sys
from pathlib import Path
import sysconfig
from importlib.util import find_spec
lost = [r for r in ["tkinter"]+sys.argv[1:] if not find_spec(r)]
if lost or sys.version_info < (3, 11):
    sys.exit("This needs Python 3.11 or later with: "+", ".join(lost or ["requirements.txt"]))
get = sysconfig.get_config_var
base = Path(sys.base_prefix)
names = [Path(get("LIBDIR") or "")/(get("LDLIBRARY") or ""), base/"lib"/f"libpython{sys.version_info[0]}.{sys.version_info[1]}.dylib", base/"Python"]
found = [p for p in names if p.is_file() and p.suffix != ".a"]
if not found:
    sys.exit("This Python has no shared library, so an app cannot be made. Start studio.py directly instead.")
print(sys.executable)
print(found[0].resolve())' $(sed -e 's/[<>=~ ].*//' -e 's/^pillow$/PIL/' requirements.txt)) || exit 1

mkdir -p "$HOME/Applications"
work=$(mktemp -d "$HOME/Applications/.studio-build.XXXXXX")
app="$work/$name.app"
trap 'if [[ ! -e "$work/previous.app" ]]; then rm -rf "$work"; fi' EXIT
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources" "$work/Studio.iconset"
cp macos/Info.plist "$app/Contents/"
for file in *.py; do
    case $file in test_*) ;; *) cp "$file" "$app/Contents/Resources/" ;; esac
done
printf '%s\n' "$settings" > "$app/Contents/Resources/python.txt"
clang -fobjc-arc -framework AppKit macos/main.m -o "$app/Contents/MacOS/$name"
swift macos/icon.swift "$work/Studio.iconset"
iconutil -c icns "$work/Studio.iconset" -o "$app/Contents/Resources/Studio.icns"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
if [[ -e "$dest" || -L "$dest" ]]; then
    if [[ -L "$dest" || $(plutil -extract CFBundleIdentifier raw "$dest/Contents/Info.plist") != "$id" ]]; then
        echo "Another app has this name: $dest" >&2
        exit 1
    fi
    if pgrep -x "$name" >/dev/null; then
        echo "Quit $name first, then run this again" >&2
        exit 1
    fi
    mv "$dest" "$work/previous.app"
fi
if ! mv "$app" "$dest"; then
    if [[ -d "$work/previous.app" ]]; then mv "$work/previous.app" "$dest"; fi
    exit 1
fi
if [[ -d "$work/previous.app" ]]; then
    mv "$work/previous.app" "$work/replaced.app"
fi
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$dest" || true
echo "$dest"
