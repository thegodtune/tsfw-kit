# shellcheck shell=bash
# What openSUSE Leap and Tumbleweed share (their layers in lib/os/ load
# this): packages from zypper (lib/zypper.sh), SELinux on new installs.

GK_MANAGED_SNAPS=""
GK_EXTRA_CHROMIUM_POLICY_DIRS=""
# What blocks unfiltered browsers and Tor at the package manager.
GK_PIN_STEP="zypper locks"

# shellcheck disable=SC1091
. "$KIT/lib/zypper.sh"
# shellcheck disable=SC1091
. "$KIT/lib/selinux.sh"

os_ensure_browser() {
  installed MozillaFirefox || installed chromium || pkg_ensure firefox
}

# The apt pin's counterpart: package locks, which zypper and YaST obey.
# Added next to any locks of the machine's own (zypper rewrites the file).
mod_apt_pin() {
  local p have_locks
  have_locks=$(sed -n 's/^solvable_name: *//p' /etc/zypp/locks 2>/dev/null || true)
  while read -r p; do
    case $p in ''|'#'*) continue ;; esac
    grep -qxF -- "$p" <<<"$have_locks" || zypper -n -q addlock -t package "$p" >/dev/null
  done < "$KIT/system/zypper-locks.txt"
  config_add_component zypper-locks
}

# openSUSE's soft-reboot-cleanup flushes every nftables table at boot:
# egress-guard is loaded again after it (system/soft-reboot-cleanup-tsfw-kit.conf).
os_egress_guard() {
  [ -f /usr/lib/systemd/system/soft-reboot-cleanup.service ] || return 0
  put "$KIT/system/soft-reboot-cleanup-tsfw-kit.conf" /etc/systemd/system/soft-reboot-cleanup.service.d/90-tsfw-kit.conf
  systemctl daemon-reload
  config_add_component soft-reboot-cleanup
}

# The apt hook's counterpart: the self-check after every zypper transaction
# (a libzypp commit plugin, also run by YaST).
os_pkg_hook() {
  put "$KIT/autoupdate/tsfw-kit-zypp-commit" /usr/lib/zypp/plugins/commit/tsfw-kit 755
}
