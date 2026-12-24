#!/bin/sh
# Runs as root in a bare container of a distribution: does the AppImage find what it needs there, and are the
# packages that mobidiag tells people to install right? See .github/workflows/ci.yml, which gives it /app (the
# AppImage, unpacked) and an X server.
set -e
. /etc/os-release
echo "== $PRETTY_NAME, $(ldd --version 2>&1 | head -1)"
export DEBIAN_FRONTEND=noninteractive HOME=/tmp/home XDG_RUNTIME_DIR=/tmp/run
mkdir -p "$HOME"
mkdir -p -m 700 "$XDG_RUNTIME_DIR"

# What every desktop has, and a container does not.
case "$ID $ID_LIKE" in
    *debian*) apt-get -q update; apt-get -qy install libgtk-3-0 ;;
    *arch*) pacman -Syu --noconfirm gtk3 ;;
    *fedora*) dnf -qy install gtk3 ;;
    # Its mirrors sometimes stop answering in the middle.
    *suse*) timeout 180 zypper -n install libgtk-3-0 || zypper -n install libgtk-3-0 ;;
esac

/app/AppRun --version
/app/AppRun setup --check > /tmp/said || true
cat /tmp/said
# These ask in ways that a pipe cannot answer.
plain='s/sudo //g; s/zypper install/zypper -n install/g; s/dnf install/dnf -y install/g'
sed -n 's/^  sudo /sudo /p' /tmp/said | sed "$plain" | while read -r command; do
    echo "== $command"
    yes | sh -c "$command"
done
/app/AppRun setup --check > /tmp/said || true
if grep '^  sudo ' /tmp/said; then
    echo "these packages do not bring what they should"
    exit 1
fi

if ! /app/AppRun gui --version > /tmp/said 2>&1; then
    cat /tmp/said
    command=$(sed -n 's/.*does not have: sudo /sudo /p' /tmp/said | sed "$plain")
    [ -n "$command" ] || exit 1
    echo "== $command"
    yes | sh -c "$command"
    /app/AppRun gui --version
fi

code=0
timeout 25 /app/AppRun gui --demo || code=$?
[ "$code" -eq 124 ] || { echo "the window closed by itself: $code"; exit 1; }
echo "== the window stayed open"
