#!/usr/bin/env bash
# Compile the shaders with pyside6-qsb, from the PySide6-Addons package. Run it after changing a
# .frag file; the compiled .qsb files are kept in the repository so that users need no compiler.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../src/mobidiag/ui/shaders"
for shader in *.frag; do
    pyside6-qsb --glsl "300 es,330" --hlsl 50 --msl 12 -o "$shader.qsb" "$shader"
done
