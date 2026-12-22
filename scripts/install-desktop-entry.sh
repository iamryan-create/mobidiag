#!/usr/bin/env bash
# Add mobidiag to the desktop's application menu, pointing at this checkout's virtualenv.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exe="$root/.venv/bin/mobidiag-gui"
if [[ ! -x "$exe" ]]; then
    echo "Not found: $exe. Install mobidiag in .venv first (see README)." >&2
    exit 1
fi

target="${XDG_DATA_HOME:-$HOME/.local/share}/applications/mobidiag.desktop"
icon="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps/mobidiag.svg"
mkdir -p "$(dirname "$target")" "$(dirname "$icon")"
cp "$root/src/mobidiag/ui/mobidiag.svg" "$icon"
cat > "$target" <<DESKTOP
[Desktop Entry]
Type=Application
Name=mobidiag
Comment=Check and manage Android and iOS devices connected over USB
Exec=$exe
Icon=mobidiag
Terminal=false
Categories=Utility;System;
DESKTOP
echo "Created $target"
