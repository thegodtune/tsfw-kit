# shellcheck shell=bash
# OS layer: openSUSE Tumbleweed (rolling). See lib/os/debian.sh for what a
# layer holds; what Leap and Tumbleweed share is in lib/opensuse.sh. No
# offline bundle, as on Arch: installs need a connection, the guards don't.

GK_OS_NAME="openSUSE Tumbleweed"
GK_OS_VERSIONS="rolling"

# shellcheck disable=SC1091
. "$KIT/lib/opensuse.sh"
