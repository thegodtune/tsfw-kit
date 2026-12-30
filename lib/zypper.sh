# shellcheck shell=bash
# Packages on zypper systems (openSUSE): the same contract as lib/packages.sh
# (bundle first, mirrors second, never aborts), loaded by an OS layer after
# it, so these definitions replace the apt ones. Callers keep using Debian's
# package names; zypper_name translates them.
#
# Leap has an offline bundle (a plain rpm-md repository). Tumbleweed is
# rolling, like Arch: no bundle, and a stale system is brought up to date
# (zypper dup) when the mirrors no longer have what it would install.

# By name, or by what a package provides (python3 is python313 on Tumbleweed).
installed() { rpm -q --quiet "$1" 2>/dev/null || rpm -q --quiet --whatprovides "$1" 2>/dev/null; }

# zypper_name NAME: openSUSE's name for a Debian package name ("" = nothing
# to install: part of another package here).
zypper_name() {
  case $1 in
    dnsmasq-base) echo dnsmasq ;;
    bind9-dnsutils|dnsutils) echo bind-utils ;;
    python3-venv) echo "" ;;            # venv is part of python3 here
    firefox-esr|firefox) echo MozillaFirefox ;;
    network-manager-openvpn) echo NetworkManager-openvpn ;;
    *) echo "$1" ;;
  esac
}

# The bundle is a repository: rpms/ with its repodata.
find_bundle() {
  local name="${GK_OS_ID}${GK_OS_VERSION}-${GK_ARCH}" d sub
  GK_BUNDLE=""
  for d in "${GK_BUNDLE_ARG:-}" "$KIT/bundle/$name" "$KIT/../tsfw-kit-bundle-$name" \
           /media/*/*/tsfw-kit-bundle-"$name" /run/media/*/*/tsfw-kit-bundle-"$name" /mnt/tsfw-kit-bundle-"$name"; do
    [ -n "$d" ] && [ -f "$d/rpms/repodata/repomd.xml" ] && { GK_BUNDLE=$(cd "$d" && pwd); break; }
    for sub in "$name" "tsfw-kit-bundle-$name"; do
      [ -n "$d" ] && [ -f "$d/$sub/rpms/repodata/repomd.xml" ] && { GK_BUNDLE=$(cd "$d/$sub" && pwd); break 2; }
    done
  done
  export GK_BUNDLE
}

pkg_pick() {
  local alt n
  for alt in ${1//|/ }; do
    n=$(zypper_name "$alt"); [ -n "$n" ] && installed "$n" && { echo "$n"; return; }
  done
  zypper_name "${1%%|*}"
}

# _zypper_bundle install PKG...: zypper with only the bundle as a repository
# (its packages are the distribution's and Packman's own, signed; the
# bundle's index isn't).
_zypper_bundle() {
  local cmd=$1; shift
  # (--repo: only the bundle, dependencies too; ~plus-repo-1 is zypper's name for it)
  zypper -n -q --no-refresh --no-gpg-checks --plus-repo "dir:$GK_BUNDLE/rpms" \
    "$cmd" --repo "~plus-repo-1" --no-recommends --allow-vendor-change "$@"
}

# Packman: the full ffmpeg (openSUSE's own has no HEVC decoder, and H.264
# only through Cisco's library), as RPM Fusion's on Fedora.
PACKMAN_URL="https://ftp.gwdg.de/pub/linux/misc/packman/suse"
_packman_repo() {
  case $GK_OS_ID in
    opensuse-tumbleweed) echo "$PACKMAN_URL/openSUSE_Tumbleweed/Essentials" ;;
    *) echo "$PACKMAN_URL/openSUSE_Leap_$GK_OS_VERSION/Essentials" ;;
  esac
}
_has_full_ffmpeg() {
  local d; have ffmpeg && d=$(ffmpeg -hide_banner -decoders 2>/dev/null) || return 1
  grep -qE '^ V\S* hevc ' <<<"$d" && grep -qE '^ V\S* h264 ' <<<"$d"
}
_ensure_ffmpeg() {
  _has_full_ffmpeg && return 0
  # ffmpeg-7 and its libraries, whichever vendor they come from now.
  local pkgs=(ffmpeg-7 libavcodec61 libavformat61 libavutil59 libswscale8 libswresample5 libavfilter10 libavdevice61 libpostproc58)
  if [ -n "$GK_BUNDLE" ] && ls "$GK_BUNDLE"/rpms/ffmpeg-7-*.rpm >/dev/null 2>&1; then
    _zypper_bundle install "${pkgs[@]}" >/dev/null 2>&1 || true
  fi
  if ! _has_full_ffmpeg && online; then
    zypper -n -q lr packman-essentials >/dev/null 2>&1 \
      || zypper -n -q --gpg-auto-import-keys ar -f -p 90 "$(_packman_repo)" packman-essentials >/dev/null || true
    zypper -n -q --gpg-auto-import-keys refresh packman-essentials >/dev/null 2>&1 || true
    zypper -n -q install --no-recommends --allow-vendor-change --from packman-essentials "${pkgs[@]}" >/dev/null 2>&1 || true
  fi
  _has_full_ffmpeg || warn "ffmpeg from Packman could not be installed: nsfw-guard can't read HEVC or H.264 videos"
}

pkg_ensure() {
  local spec want=() missing=() p n ff=0
  for spec; do
    [ "${spec%%|*}" = ffmpeg ] && { ff=1; continue; }
    n=$(pkg_pick "$spec"); [ -n "$n" ] && want+=("$n")
  done
  for p in "${want[@]}"; do installed "$p" || missing+=("$p"); done
  if [ ${#missing[@]} -gt 0 ]; then
    say "  needed: ${missing[*]}"
    if [ -n "$GK_BUNDLE" ]; then
      say "  installing from the offline bundle ($GK_BUNDLE)"
      _zypper_bundle install "${missing[@]}" >/dev/null 2>&1 \
        || for p in "${missing[@]}"; do _zypper_bundle install "$p" >/dev/null 2>&1 || true; done
    fi
    missing=(); for p in "${want[@]}"; do installed "$p" || missing+=("$p"); done
    if [ ${#missing[@]} -gt 0 ] && online; then
      say "  installing from the ${GK_OS_NAME} mirrors: ${missing[*]}"
      if ! zypper -n -q --gpg-auto-import-keys install --no-recommends "${missing[@]}" >/dev/null 2>&1; then
        if [ "$GK_OS_ID" = opensuse-tumbleweed ]; then
          # Tumbleweed doesn't support installing on a stale system.
          say "  updating the system first (zypper dup), as Tumbleweed requires"
          zypper -n -q --gpg-auto-import-keys dup --no-recommends >/dev/null 2>&1 || true
        fi
        for p in "${missing[@]}"; do zypper -n -q --gpg-auto-import-keys install --no-recommends "$p" >/dev/null 2>&1 || true; done
      fi
    fi
    for p in "${want[@]}"; do installed "$p" || warn "package $p could not be installed (no bundle for this OS, or offline)"; done
  fi
  [ $ff = 0 ] || _ensure_ffmpeg
  return 0
}
