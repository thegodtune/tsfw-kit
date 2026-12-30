# shellcheck shell=bash
# OS layer: Linux Mint (on Ubuntu LTS) and LMDE (on Debian). See
# lib/os/debian.sh for what a layer holds. Mint is its base plus Mint's own
# repository: the same packages and offline bundle as that Ubuntu or Debian
# release, but Firefox and Chromium are Mint's .debs (Mint blocks snapd).

GK_OS_NAME="Linux Mint"
# 21.x on Ubuntu 22.04, 22.x on 24.04, 27 on 26.04; LMDE 7 on Debian 13.
GK_OS_VERSIONS="21 21.1 21.2 21.3 22 22.1 22.2 22.3 27 7"
GK_MANAGED_SNAPS=""
GK_EXTRA_CHROMIUM_POLICY_DIRS=""

# The base release, from os-release (UBUNTU_CODENAME on Mint, DEBIAN_CODENAME
# on LMDE): its offline bundle is this machine's.
# shellcheck disable=SC1091
case "$(. /etc/os-release; echo "${UBUNTU_CODENAME:-}:${DEBIAN_CODENAME:-}")" in
  jammy:*) GK_BUNDLE_OS=ubuntu22.04 ;;
  noble:*) GK_BUNDLE_OS=ubuntu24.04 ;;
  resolute:*) GK_BUNDLE_OS=ubuntu26.04 ;;
  *:trixie) GK_BUNDLE_OS=debian13; GK_OS_NAME="LMDE" ;;
  *:forky) GK_BUNDLE_OS=debian14; GK_OS_NAME="LMDE" ;;
esac
export GK_BUNDLE_OS

os_ensure_browser() {
  installed firefox || installed firefox-esr || installed chromium || pkg_ensure firefox
}
