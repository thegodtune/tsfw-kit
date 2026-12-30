# shellcheck shell=bash
# OS layer: openSUSE Leap. See lib/os/debian.sh for what a layer holds; what
# Leap and Tumbleweed share is in lib/opensuse.sh.

GK_OS_NAME="openSUSE Leap"
GK_OS_VERSIONS="16.0 16.1"

# shellcheck disable=SC1091
. "$KIT/lib/opensuse.sh"
